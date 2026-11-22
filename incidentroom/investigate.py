"""Local, deterministic triage, retrieval and hypothesis review."""

from collections import Counter
from datetime import datetime
import re


HEADER = re.compile(r"^(\S+)\s+(\S+)\s+(INFO|WARN|ERROR)\s+(.*)$")
RECOVERY = re.compile(r"\b(recovered|restored|healthy|rollback|succeeded)\b", re.I)


def parse_time(value):
    timestamp = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
    if timestamp.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset")
    return timestamp


def parse(raw, start=None, end=None):
    lines = raw.decode("utf-8").splitlines()
    if len(lines) > 50_000:
        raise ValueError("Import exceeds 50,000 lines")
    events, invalid = [], []
    for number, line in enumerate(lines, 1):
        match = HEADER.fullmatch(line)
        try:
            if match is None:
                raise ValueError("Invalid header")
            timestamp, service, severity, message = match.groups()
            instant = parse_time(timestamp)
        except ValueError:
            invalid.append(number)
            continue
        if (start is None or start <= instant) and (end is None or instant <= end):
            events.append({
                "id": number, "timestamp": timestamp, "service": service,
                "severity": severity, "message": message, "line": line,
            })
    return sorted(events, key=lambda event: parse_time(event["timestamp"])), invalid


def triage(events):
    unique = {event["line"]: event for event in reversed(events)}
    warnings = Counter(event["service"] for event in unique.values() if event["severity"] == "WARN")
    return [
        event for event in events if unique[event["line"]] == event and
        (event["severity"] == "ERROR" or (event["severity"] == "WARN" and warnings[event["service"]] >= 2))
    ]


def retrieve(events, anchor, criterion, prior_ids=()):
    """Return at most 25 matching events within five minutes of the anchor."""
    instant = parse_time(anchor["timestamp"])

    def distance(event):
        return abs((parse_time(event["timestamp"]) - instant).total_seconds())

    candidates = [
        event for event in events
        if distance(event) <= 300 and event["id"] not in prior_ids
        and (event["service"] != anchor["service"] if criterion == "neighbor"
             else event["service"] == anchor["service"]
             and bool(RECOVERY.search(event["message"])) == (criterion == "recovery"))
    ]
    result = {}
    for event in sorted(candidates, key=lambda event: (distance(event), event["id"])):
        result.setdefault(event["line"], event)
    return list(result.values())[:25]


def review(anchor, evidence, criterion):
    """Interpret observations as symptoms and leave possible causes unresolved."""
    recovery = [event["id"] for event in evidence if RECOVERY.search(event["message"])]
    return {
        "criterion": criterion,
        "evidence_ids": list(dict.fromkeys([anchor["id"], *(event["id"] for event in evidence)])),
        "recovery_ids": recovery,
        "observation": f"Line {anchor['id']} triggered triage with severity {anchor['severity']}.",
        "hypotheses": [
            {"explanation": "Transient service degradation", "status": "unresolved",
             "support": recovery, "limits": "Recovery timing alone does not establish cause."},
            {"explanation": "Upstream disruption or unrelated symptoms", "status": "unresolved",
             "support": [], "limits": "No upstream cause is established by this search."},
        ],
        "simulated_next_checks": ["Compare nearby dependency events", "Check whether the symptom recurred"],
        "search_limit": "No additional matching events were found." if not evidence else None,
    }
