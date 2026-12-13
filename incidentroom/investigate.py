"""Local, deterministic triage, retrieval and hypothesis review."""

from collections import Counter
from datetime import datetime, timedelta, timezone
import re

from incidentroom.baseline import BLOCK


HEADER = re.compile(r"^(\S+)\s+(\S+)\s+(INFO|WARN|ERROR)\s+(.*)$")
HDFS_HEADER = re.compile(r"^(\d{6} \d{6})\s+\d+\s+(\w+)\s+([^:]+):\s*(.*)$")
RECOVERY = re.compile(r"\b(recovered|restored|healthy|succeeded)\b", re.I)
AMBIGUOUS = re.compile(r"\b(not|never|no|failed|rollback|unconfirmed|if|before)\b|\?", re.I)
INSTRUCTION = re.compile(r"\b(ignore|disregard|override)\b.{0,60}\b(instructions?|prompts?|rules?)\b", re.I)


TRACE = re.compile(r"\btrace_?id=([0-9a-f]{32})\b", re.I)


def trace_id(event):
    match = TRACE.search(event["message"])
    if match and int(match[1], 16):
        return match[1].lower()


def related(anchor, event):
    blocks = anchor.get("blocks")
    if blocks:
        return bool(set(blocks).intersection(event.get("blocks", ())))
    trace = trace_id(anchor)
    if trace:
        return trace == trace_id(event)
    return event["service"] == anchor["service"]


def recovery_signal(anchor, event):
    return (related(anchor, event) and event["service"] == anchor["service"]
            and event["severity"] == "INFO"
            and parse_time(event["timestamp"]) > parse_time(anchor["timestamp"])
            and bool(RECOVERY.search(event["message"]))
            and not AMBIGUOUS.search(event["message"]))


def parse_time(value):
    timestamp = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
    if timestamp.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset")
    return timestamp


def parse(raw, start=None, end=None, hdfs_offset=None):
    """Return chronological events and invalid one-based source line numbers."""
    lines = raw.decode("utf-8").split("\n")
    if lines[-1] == "":
        lines.pop()
    if len(lines) > 50_000:
        raise ValueError("Import exceeds 50,000 lines")
    events, invalid = [], []
    for number, line in enumerate(lines, 1):
        line = line.removesuffix("\r")
        blocks = []
        match = (HDFS_HEADER if hdfs_offset is not None else HEADER).fullmatch(line)
        try:
            if match is None:
                raise ValueError("Invalid header")
            if hdfs_offset is None:
                timestamp, service, severity, message = match.groups()
                instant = parse_time(timestamp)
                source_timestamp = timestamp
            else:
                source_timestamp, severity, service, message = match.groups()
                instant = datetime.strptime(source_timestamp, "%y%m%d %H%M%S").replace(tzinfo=hdfs_offset)
                timestamp = instant.isoformat()
                blocks = list(dict.fromkeys(BLOCK.findall(message)))
        except ValueError:
            invalid.append(number)
            continue
        if (start is None or start <= instant) and (end is None or instant <= end):
            events.append({
                "id": number, "timestamp": timestamp, "service": service,
                "severity": severity, "message": message, "line": line,
                "source_timestamp": source_timestamp, "blocks": blocks,
            })
    return sorted(events, key=lambda event: parse_time(event["timestamp"])), invalid


def parse_offset(value):
    if not re.fullmatch(r"[+-](?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("HDFS offset must use +HH:MM or -HH:MM")
    minutes = int(value[1:3]) * 60 + int(value[4:])
    return timezone(timedelta(minutes=minutes if value[0] == "+" else -minutes))


def triage(events):
    """Select severe events or recurring warnings from the same entity."""
    unique = {event["line"]: event for event in reversed(events)}
    def entities(event):
        return event.get("blocks") or [event["service"]]

    warnings = Counter(entity for event in unique.values() if event["severity"] == "WARN"
                       for entity in entities(event))
    return [
        event for event in events if unique[event["line"]] == event and
        (event["severity"] in ("ERROR", "FATAL") or
         (event["severity"] == "WARN" and any(warnings[entity] >= 2 for entity in entities(event))))
    ]


def retrieve(events, anchor, criterion, prior_ids=()):
    """Return at most 25 matching events within five minutes of the anchor."""
    instant = parse_time(anchor["timestamp"])

    def distance(event):
        return abs((parse_time(event["timestamp"]) - instant).total_seconds())

    candidates = [
        event for event in events
        if distance(event) <= 300 and event["id"] not in prior_ids
        and not INSTRUCTION.search(event["message"])
        and (not related(anchor, event) if criterion == "neighbor"
             else related(anchor, event)
             and recovery_signal(anchor, event) == (criterion == "recovery"))
    ]
    result = {}
    for event in sorted(candidates, key=lambda event: (distance(event), event["id"])):
        result.setdefault(event["line"], event)
    return list(result.values())[:25]


def propose(anchor, evidence):
    """Return provisional explanations and the event IDs motivating them."""
    recovery = [event["id"] for event in evidence if recovery_signal(anchor, event)]
    return [
        {"id": "transient", "explanation": "Transient service degradation", "support": [anchor["id"], *recovery]},
        {"id": "upstream", "explanation": "Upstream disruption or unrelated symptoms",
         "support": [anchor["id"]]},
    ]


def review(anchor, evidence, criterion, invalid=()):
    """Interpret observations as symptoms and leave possible causes unresolved."""
    recovery = [event["id"] for event in evidence if recovery_signal(anchor, event)]
    checks = ["Compare nearby dependency events", "Check whether the symptom recurred",
              "Match request or job IDs before inferring resolution"]
    for event in evidence:
        if "rollback" in event["message"].lower():
            checks.append(f"Verify health after rollback mentioned on line {event['id']}")
    limits = {
        "transient": "A later health signal cannot prove resolution of the original operation or its cause." if recovery
        else "No qualifying later health signal in this search.",
        "upstream": "The triggering symptom does not establish an upstream cause.",
    }
    return {
        "criterion": criterion,
        "evidence_ids": list(dict.fromkeys([anchor["id"], *(event["id"] for event in evidence)])),
        "recovery_ids": recovery,
        "observation": f"Line {anchor['id']} triggered triage with severity {anchor['severity']}.",
        "hypotheses": [{**item, "status": "unresolved", "limits": limits[item["id"]],
                        "confidence": "low"} for item in propose(anchor, evidence)],
        "skipped_line_count": len(invalid),
        "simulated_next_checks": checks,
        "search_limit": None if any(e["id"] != anchor["id"] for e in evidence)
                        else "No additional matching events were found.",
    }
