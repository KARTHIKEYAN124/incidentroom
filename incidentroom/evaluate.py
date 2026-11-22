"""Replay the LogHub HDFS_v1 benchmark using only a local archive."""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from incidentroom.baseline import ALERT_SEVERITIES, BLOCK, HEADER


SEED = "incidentroom-2026-11-22"


def read_sample(archive):
    labels_path = next(name for name in archive.namelist() if name.split("/")[-1] == "anomaly_label.csv")
    with archive.open(labels_path) as source:
        rows = list(csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig")))
    selected = {}
    for label in ("Normal", "Anomaly"):
        blocks = [row["BlockId"] for row in rows if row["Label"] == label]
        blocks.sort(key=lambda block: hashlib.sha256((SEED + block).encode()).digest())
        if len(blocks) < 40:
            raise ValueError(f"Expected at least 40 {label} blocks")
        for rank, block in enumerate(blocks[:40]):
            selected[block] = (label == "Anomaly", "development" if rank < 20 else "held-out")
    return selected


def collect(archive, selected):
    traces = {block: [] for block in selected}
    log_path = next(name for name in archive.namelist() if name.split("/")[-1] == "HDFS.log")
    with archive.open(log_path) as source:
        for number, raw in enumerate(source, 1):
            line = raw.decode("utf-8", errors="replace")
            blocks = set(BLOCK.findall(line)).intersection(selected)
            if not blocks:
                continue
            parsed = HEADER.match(line)
            if parsed:
                severity, message = parsed.groups()
                template = re.sub(r"\d+", "#", message)
                for block in blocks:
                    traces[block].append((number, severity, template))
    if any(not events for events in traces.values()):
        raise ValueError("One or more sampled blocks had no parsed events")
    return traces


def metrics(results):
    counts = Counter((actual, predicted) for actual, predicted in results)
    tp, fp, fn, tn = (counts[key] for key in [(True, True), (False, True), (True, False), (False, False)])
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


def transitions(events):
    templates = ["<start>", *(event[2] for event in events), "<end>"]
    return set(zip(templates, templates[1:]))


def evaluate(archive_path, manifest):
    checksum = hashlib.sha256()
    with archive_path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(chunk)
    with ZipFile(archive_path) as archive:
        selected = read_sample(archive)
        traces = collect(archive, selected)
    normal_transitions = set().union(*(
        transitions(traces[block]) for block, (actual, split) in selected.items()
        if split == "development" and not actual
    ))
    cases = []
    for block, (actual, split) in selected.items():
        events = traces[block]
        baseline = any(event[1] in ALERT_SEVERITIES for event in events)
        sequence = baseline or bool(transitions(events) - normal_transitions)
        cases.append({
            "block": block, "split": split, "actual": actual, "baseline": baseline,
            "sequence": sequence, "source_lines": [event[0] for event in events],
        })
    held_out = [case for case in cases if case["split"] == "held-out"]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return {
        "archive_sha256": checksum.hexdigest(),
        "seed": SEED,
        "held_out_sequences": len(held_out),
        **{model: metrics((case["actual"], case[model]) for case in held_out)
           for model in ("baseline", "sequence")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--manifest", type=Path, default=Path("data/hdfs-manifest.json"))
    args = parser.parse_args()
    print(json.dumps(evaluate(args.archive, args.manifest), indent=2))


if __name__ == "__main__":
    main()
