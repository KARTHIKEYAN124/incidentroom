"""Severity-based baseline for HDFS-style log sequences."""

import argparse
import json
import re
from pathlib import Path
from typing import Iterable


HEADER = re.compile(
    r"^\d{6}\s+\d{6}\s+\d+\s+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+[^:]+:\s*(.*)$"
)
BLOCK = re.compile(r"\bblk_-?\d+\b")
ALERT_SEVERITIES = {"WARN", "ERROR"}


def classify(lines: Iterable[str]) -> dict[str, list[int]]:
    """Map block IDs to the original one-based lines that triggered an alert."""
    blocks: dict[str, list[int]] = {}
    for number, line in enumerate(lines, start=1):
        match = HEADER.match(line.rstrip("\r\n"))
        if match is None:
            continue
        severity, message = match.groups()
        for block in dict.fromkeys(BLOCK.findall(message)):
            evidence = blocks.setdefault(block, [])
            if severity in ALERT_SEVERITIES:
                evidence.append(number)
    return blocks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log_file", type=Path)
    args = parser.parse_args()
    try:
        with args.log_file.open(encoding="utf-8") as source:
            print(json.dumps(classify(source), indent=2, sort_keys=True))
    except (OSError, UnicodeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
