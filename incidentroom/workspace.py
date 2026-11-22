"""Local incident workspace. Run with --help for commands."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid

from incidentroom.investigate import parse, parse_time, retrieve, review, triage


MAX_BYTES = 10 * 1024 * 1024


def open_workspace(path):
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE IF NOT EXISTS cases (
        id TEXT PRIMARY KEY, source BLOB NOT NULL, state TEXT NOT NULL)""")
    connection.execute("""CREATE TRIGGER IF NOT EXISTS immutable_source
        BEFORE UPDATE OF source ON cases
        BEGIN SELECT RAISE(ABORT, 'Source is immutable'); END""")
    return connection


def audit(state, action, **details):
    state["history"].append({"at": datetime.now(timezone.utc).isoformat(), "action": action, **details})


def import_case(connection, path, lower=None, upper=None):
    start = parse_time(lower) if lower else None
    end = parse_time(upper) if upper else None
    if start is not None and end is not None and start > end:
        raise ValueError("Start must be at or before end")
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Import exceeds 10 MiB")
    events, invalid = parse(raw, start, end)
    if not events:
        raise ValueError("No valid events in the requested window. Check format and time bounds.")
    case_id = uuid.uuid4().hex
    state = {
        "id": case_id, "status": "open", "source_sha256": hashlib.sha256(raw).hexdigest(),
        "invalid_lines": invalid, "start": lower, "end": upper, "history": [],
        "events": events, "timeline": [event["id"] for event in triage(events)], "revisions": [],
    }
    audit(state, "imported")
    with connection:
        connection.execute("INSERT INTO cases VALUES (?, ?, ?)", (case_id, raw, json.dumps(state)))
    return {"id": case_id, "timeline": state["timeline"], "invalid_lines": invalid}


def load(connection, case_id):
    result = connection.execute("SELECT state FROM cases WHERE id = ?", (case_id,)).fetchone()
    if result is None:
        raise ValueError("Unknown case ID")
    return json.loads(result[0])


def investigate(state, line_id, criterion="service", prior=()):
    anchor = next((event for event in state["events"] if event["id"] == line_id), None)
    if anchor is None or line_id not in state["timeline"]:
        raise ValueError("Select a line ID from the anomaly timeline")
    evidence = retrieve(state["events"], anchor, criterion, prior)
    revision = review(anchor, evidence, criterion)
    revision["anchor"] = line_id
    state["revisions"].append(revision)
    audit(state, "investigated", line=line_id, criterion=criterion)
    return revision


def decide(state, action, note, evidence):
    if not state["revisions"]:
        raise ValueError("Investigate a timeline event before reviewing it")
    revision = state["revisions"][-1]
    if "decision" in revision:
        raise ValueError("This revision already has a decision")
    if set(evidence) - {event["id"] for event in state["events"]}:
        raise ValueError("Decision evidence must reference case lines")
    revision["decision"] = {"action": action, "note": note, "evidence_ids": evidence}
    audit(state, action, note=note, evidence_ids=evidence)
    state["status"] = {"accept": "reviewed", "reject": "open", "revise": "open",
                       "false-alert": "false-alert"}[action]
    if action in ("reject", "revise"):
        prior = {line for item in state["revisions"] if item["anchor"] == revision["anchor"]
                 for line in item["evidence_ids"]}
        criterion = "neighbor" if revision["criterion"] == "recovery" else "recovery"
        return investigate(state, revision["anchor"], criterion, prior)
    return revision


def export_report(state):
    ids = set(state["timeline"])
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
        return import_case(connection, args.path, args.start, args.end)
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
            result = decide(state, args.action, args.note, args.evidence)
        else:
            audit(state, "note", note=args.note)
            result = state["history"][-1]
        connection.execute("UPDATE cases SET state = ? WHERE id = ?", (json.dumps(state), args.case))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("incidentroom.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Import timestamped service logs")
    importer.add_argument("path", type=Path)
    importer.add_argument("--start")
    importer.add_argument("--end")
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
        if name == "note":
            command.add_argument("note")
    args = parser.parse_args()
    try:
        connection = open_workspace(args.db)
        try:
            print(json.dumps(run(connection, args), indent=2))
        finally:
            connection.close()
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
