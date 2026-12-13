"""Local incident workspace. Run with --help for commands."""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid

from incidentroom.investigate import parse, parse_offset, parse_time, retrieve, review, triage


MAX_BYTES = 10 * 1024 * 1024
MAX_SEARCHES = 12


def open_workspace(path):
    descriptor = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
    os.close(descriptor)
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE IF NOT EXISTS cases (
        id TEXT PRIMARY KEY, source BLOB NOT NULL, state TEXT NOT NULL)""")
    connection.execute("""CREATE TRIGGER IF NOT EXISTS immutable_source
        BEFORE UPDATE OF source ON cases
        BEGIN SELECT RAISE(ABORT, 'Source is immutable'); END""")
    return connection


def audit(state, action, **details):
    state["history"].append({"at": datetime.now(timezone.utc).isoformat(), "action": action, **details})


def import_case(connection, path, lower=None, upper=None, hdfs_offset=None, ai=False, dependencies=None):
    start = parse_time(lower) if lower else None
    end = parse_time(upper) if upper else None
    if start is not None and end is not None and start > end:
        raise ValueError("Start must be at or before end")
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Import exceeds 10 MiB")
    offset = parse_offset(hdfs_offset) if hdfs_offset is not None else None
    events, invalid = parse(raw, start, end, offset)
    if not events:
        raise ValueError("No valid events in the requested window. Check format and time bounds.")
    case_id = uuid.uuid4().hex
    state = {
        "id": case_id, "status": "open", "source_sha256": hashlib.sha256(raw).hexdigest(),
        "invalid_lines": invalid, "start": lower, "end": upper, "history": [],
        "events": events, "timeline": [event["id"] for event in triage(events)], "revisions": [],
        "hdfs_offset": hdfs_offset, "search_budget": MAX_SEARCHES,
    }
    audit(state, "imported")
    if ai:
        state["ai"] = True
        if (offset is not None and Path("data/models.pt").exists()) or dependencies:
            from incidentroom.models import enrich
            enrich(state, dependencies)
            audit(state, "model_triage", blocks=len(state.get("blocks", {})), graph="graph" in state)
    with connection:
        connection.execute("INSERT INTO cases VALUES (?, ?, ?)", (case_id, raw, json.dumps(state)))
    return {"id": case_id, "timeline": state["timeline"], "invalid_lines": invalid}


def load(connection, case_id):
    result = connection.execute("SELECT state FROM cases WHERE id = ?", (case_id,)).fetchone()
    if result is None:
        raise ValueError("Unknown case ID")
    return json.loads(result[0])


def investigate(state, line_id, criterion="service", prior=()):
    if len(state["revisions"]) >= state.get("search_budget", MAX_SEARCHES):
        raise ValueError("Case search budget exhausted. You can still review or export the case.")
    anchor = next((event for event in state["events"] if event["id"] == line_id), None)
    if anchor is None or line_id not in state["timeline"]:
        raise ValueError("Select a line ID from the anomaly timeline")
    evidence = retrieve(state["events"], anchor, criterion, prior)
    revision = review(anchor, evidence, criterion, state["invalid_lines"])
    revision["anchor"] = line_id
    alerts = [key for key, block in state.get("blocks", {}).items()
              if block.get("scores", {}).get("contrastive", {}).get("alert")
              and block["source_ids"][0] == line_id]
    if alerts:
        revision["observation"] = (f"Line {line_id} marks the start of a flagged block sequence "
                                   f"({', '.join(alerts)}). The contrastive vote applies to the sequence.")
    if state.get("ai"):
        from incidentroom.rag import augment
        augment(state, revision)
    state["revisions"].append(revision)
    audit(state, "investigated", line=line_id, criterion=criterion)
    return revision


def decide(state, action, note, evidence, hypothesis=None):
    if not state["revisions"]:
        raise ValueError("Investigate a timeline event before reviewing it")
    revision = state["revisions"][-1]
    if "decision" in revision:
        raise ValueError("This revision already has a decision")
    if set(evidence) - {event["id"] for event in state["events"]}:
        raise ValueError("Decision evidence must reference case lines")
    if hypothesis is not None:
        target = next((item for item in revision["hypotheses"]
                       if item.get("id") == hypothesis), None)
        if target is None:
            raise ValueError("Hypothesis ID must come from the latest investigation")
        if action == "false-alert":
            raise ValueError("A false alert is a case-level decision")
    revision["decision"] = {"action": action, "note": note, "evidence_ids": evidence,
                            "hypothesis": hypothesis}
    audit(state, action, note=note, evidence_ids=evidence, hypothesis=hypothesis)
    state["status"] = {"accept": "reviewed", "reject": "open", "revise": "open",
                       "false-alert": "false-alert"}[action]
    if action in ("reject", "revise"):
        if len(state["revisions"]) >= state.get("search_budget", MAX_SEARCHES):
            audit(state, "search_budget_exhausted")
            return {**revision, "search_limit": "Case search budget exhausted."}
        prior = {line for item in state["revisions"] if item["anchor"] == revision["anchor"]
                 for line in item["evidence_ids"]}
        criterion = "neighbor" if revision["criterion"] == "recovery" else "recovery"
        if state.get("ai"):
            from incidentroom.rag import plan_search
            criterion = plan_search(revision, note)
        return investigate(state, revision["anchor"], criterion, prior)
    return revision


def export_report(state):
    ids = set(state["timeline"])
    for block in state.get("blocks", {}).values():
        ids.update(block.get("source_ids", []))
    for revision in state["revisions"]:
        ids.update(revision["evidence_ids"])
        ids.update(revision.get("decision", {}).get("evidence_ids", []))
    return {
        **{key: value for key, value in state.items() if key != "events"},
        "evidence": {f"line:{event['id']}": event for event in state["events"] if event["id"] in ids},
    }


def dashboard(connection):
    states = [json.loads(row[0]) for row in connection.execute("SELECT state FROM cases")]
    return {
        "case_volume": len(states),
        "false_alerts": sum(state["status"] == "false-alert" for state in states),
        "cases": [{"id": state["id"], "status": state["status"], "history": state["history"]}
                  for state in states],
    }


def run(connection, args):
    if args.command == "import":
        return import_case(connection, args.path, args.start, args.end, args.hdfs_offset, args.ai)
    if args.command == "dashboard":
        return dashboard(connection)
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        state = load(connection, args.case)
        if args.command == "show":
            return state
        if args.command == "export":
            return export_report(state)
        if args.command == "investigate":
            state["status"] = "open"
            result = investigate(state, args.line)
        elif args.command == "review":
            result = decide(state, args.action, args.note, args.evidence, args.hypothesis)
        else:
            audit(state, "note", note=args.note)
            result = state["history"][-1]
        connection.execute("UPDATE cases SET state = ? WHERE id = ?", (json.dumps(state), args.case))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, help="Override the database location")
    parser.add_argument("--config", type=Path, help="Optional JSON containing a workspace database path")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Import timestamped service logs")
    importer.add_argument("path", type=Path)
    importer.add_argument("--ai", action="store_true", help="Enable local model triage and cited generation")
    importer.add_argument("--start")
    importer.add_argument("--end")
    importer.add_argument("--hdfs-offset", help="Import HDFS text using this explicit UTC offset")
    commands.add_parser("dashboard", help="List case statuses and audit history")
    for name in ("show", "investigate", "review", "note", "export"):
        command = commands.add_parser(name)
        command.add_argument("case")
        if name == "investigate":
            command.add_argument("line", type=int)
        if name == "review":
            command.add_argument("action", choices=["accept", "reject", "revise", "false-alert"])
            command.add_argument("note")
            command.add_argument("--evidence", type=int, nargs="*", default=[])
            command.add_argument("--hypothesis", help="ID of the hypothesis to review")
        if name == "note":
            command.add_argument("note")
    args = parser.parse_args()
    try:
        database = args.db
        if database is None and args.config is not None:
            settings = json.loads(args.config.read_text(encoding="utf-8"))
            if not isinstance(settings, dict) or not isinstance(settings.get("database"), str):
                raise ValueError("Configuration needs a database path string")
            database = args.config.parent / settings["database"]
        connection = open_workspace(database or Path("incidentroom.sqlite3"))
        try:
            print(json.dumps(run(connection, args), indent=2))
        finally:
            connection.close()
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
