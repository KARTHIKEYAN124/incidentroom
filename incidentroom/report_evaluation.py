"""Compare one-pass reports with the local investigation modules."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from incidentroom.investigate import parse, retrieve, review, triage


SCENARIOS = Path(__file__).resolve().parents[1] / "examples" / "evidence-scenarios.csv"


def fixture(row):
    anchor = f"2026-11-22T10:00:01+01:00 {row['service']} ERROR {row['symptom']}"
    if not row["context_service"] and not row["context"] and not row["recovery"]:
        return anchor.encode()
    if not row["context_service"]:
        context = f"{row['service']} INFO {row['context']}"
    elif row["context_service"] == "duplicate":
        context = anchor
    else:
        context = f"2026-11-22T10:00:02+01:00 {row['context_service']} INFO {row['context']}"
    recovery = f"2026-11-22T10:00:03+01:00 {row['service']} INFO {row['recovery']}"
    return "\n".join([anchor, context, recovery if row["recovery"] else ""]).encode()


def single_pass(events):
    """Draft a provisional symptom explanation from the first contiguous context."""
    anchor = triage(events)[0]
    candidates = events[:3]
    return {
        "references": [event["id"] for event in candidates],
        "claims": [
            {"text": "Local component failure may explain the symptom", "support": [anchor["id"]]},
        ],
    }


def specialized(events, invalid=()):
    anchor = triage(events)[0]
    symptoms = retrieve(events, anchor, "service")
    recovery = retrieve(events, anchor, "recovery")
    result = review(anchor, [*symptoms, *recovery], "combined", invalid)
    return {"references": result["evidence_ids"], "claims": result["hypotheses"],
            "checks": result["simulated_next_checks"], "invalid_lines": invalid}


def score(report, expected):
    submitted = set(report["references"])
    # The rubric labels relevance only. It establishes no physical root cause.
    return {
        "correct_references": len(submitted & expected),
        "submitted_references": len(submitted),
        "missing_references": sorted(expected - submitted),
        "extra_references": sorted(submitted - expected),
        "unsupported_cause_claims": len(report["claims"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-pack", action="store_true",
                        help="Show fixtures and reports without the authored evidence keys")
    args = parser.parse_args()
    rows = []
    with SCENARIOS.open(encoding="utf-8", newline="") as evidence:
        for row in csv.DictReader(evidence):
            raw = fixture(row)
            events, invalid = parse(raw)
            expected = {int(line) for line in row["expected"].split()}
            case = {"id": row["id"]}
            if args.review_pack:
                case["source_lines"] = dict(enumerate(raw.decode().splitlines(), 1))
            for label, method in (("A", single_pass), ("B", specialized)):
                started = perf_counter()
                report = method(events, invalid) if label == "B" else method(events)
                elapsed = 1000 * (perf_counter() - started)
                if args.review_pack:
                    case[label] = report
                else:
                    case[method.__name__] = {**score(report, expected), "triage_ms": elapsed}
            rows.append(case)
    if args.review_pack:
        print(json.dumps({"cases": rows}, indent=2))
        return
    totals = {}
    for name in ("single_pass", "specialized"):
        scores = [row[name] for row in rows]
        totals[name] = {
            "evidence_precision": sum(row["correct_references"] for row in scores) /
            sum(row["submitted_references"] for row in scores),
            "unsupported_cause_claims": sum(row["unsupported_cause_claims"] for row in scores),
            "median_local_ms": median(row["triage_ms"] for row in scores),
            "api_cost_usd": 0,
        }
    print(json.dumps({"cases": rows, "totals": totals}, indent=2))


if __name__ == "__main__":
    main()
