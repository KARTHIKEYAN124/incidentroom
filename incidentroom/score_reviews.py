"""Compare adjudicated and analyst CSV decisions on the current review packet."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

from incidentroom.report_evaluation import SCENARIOS, fixture, single_pass, specialized
from incidentroom.investigate import parse


def packet():
    with SCENARIOS.open(encoding="utf-8", newline="") as source:
        for case in csv.DictReader(source):
            raw = fixture(case)
            events, invalid = parse(raw)
            for label, report in (("A", single_pass(events)), ("B", specialized(events, invalid))):
                yield (case["id"], label), (report, len(raw.splitlines()))


def read(path, cases):
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            key = row["case"], row["report"]
            if key not in cases or key in result:
                raise ValueError(f"Unknown or duplicate report {key}")
            report, size = cases[key]
            lines = set(map(int, row["relevant"].split()))
            seconds = float(row["seconds"])
            unsupported = int(row["unsupported"])
            if (not lines <= set(range(1, size + 1)) or not math.isfinite(seconds)
                    or seconds <= 0 or not 0 <= unsupported <= len(report["claims"])
                    or row["decision"] not in ("accept", "reject", "revise")
                    or not row["reason"].strip()):
                raise ValueError(f"Invalid review for {key}")
            result[key] = (lines, unsupported, row["decision"], seconds)
    if result.keys() != cases.keys():
        raise ValueError(f"Missing reports {sorted(cases.keys() - result.keys())}")
    return result


def compare(cases, rubric, analyst):
    for label in ("A", "B"):
        keys = [k for k in cases if k[1] == label]
        submitted = {k: set(cases[k][0]["references"]) for k in keys}
        correct = sum(len(submitted[k] & rubric[k][0]) for k in keys)
        errors = [k[0] for k in keys if rubric[k][2] != analyst[k][2]]
        yield label, {
            "reports": len(keys), "decision_accuracy": 1 - len(errors) / len(keys),
            "decision_disagreements": errors,
            "evidence_disagreements": [k[0] for k in keys if rubric[k][0] != analyst[k][0]],
            "precision": correct / sum(map(len, submitted.values())),
            "unsupported": sum(rubric[k][1] for k in keys),
            "median_review_seconds": median(analyst[k][3] for k in keys),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rubric", type=Path)
    parser.add_argument("analyst", type=Path)
    args = parser.parse_args()
    cases = dict(packet())
    try:
        if args.rubric.resolve() == args.analyst.resolve():
            raise ValueError("Provide separate adjudicated and analyst files")
        print(json.dumps(dict(compare(cases, read(args.rubric, cases), read(args.analyst, cases))), indent=2))
    except (OSError, ValueError, KeyError, AttributeError, TypeError, csv.Error) as error:
        parser.error(str(error))
