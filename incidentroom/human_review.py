"""Run a timed, resumable local review. No answer key is shown."""
import argparse
import csv
import json
from pathlib import Path
from time import perf_counter

from incidentroom.report_evaluation import SCENARIOS, fixture
from incidentroom.score_reviews import packet

FIELDS = ["case", "report", "relevant", "unsupported", "decision", "seconds", "reason"]


def prompt(size, count, ask=None):
    ask = ask or input
    while True:
        try:
            lines = sorted(set(map(int, ask("Relevant line numbers separated by spaces > ").split())))
            unsupported = int(ask(f"Unsupported proposals (0-{count}) > "))
            decision = ask("accept / revise / reject > ").strip().lower()
            reason = ask("Reason > ").strip()
            if (set(lines) <= set(range(1, size + 1)) and 0 <= unsupported <= count
                    and decision in ("accept", "reject", "revise") and reason):
                return " ".join(map(str, lines)), unsupported, decision, reason
        except ValueError:
            pass
        print("Check line numbers, claim count, decision and reason. Try again.")


def session(path):
    reports = dict(packet())
    with SCENARIOS.open(encoding="utf-8", newline="") as source:
        logs = {row["id"]: fixture(row).decode().splitlines() for row in csv.DictReader(source)}
    done = set()
    if path.exists():
        with path.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            if reader.fieldnames != FIELDS:
                raise ValueError("Choose a new file or resume a review file")
            for row in reader:
                key = row["case"], row["report"]
                if key not in reports or key in done or not row.get("reason"):
                    raise ValueError("Cannot resume this file. Use a new path.")
                done.add(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        if not done and out.tell() == 0:
            writer.writerow(FIELDS)
        for (case, label), (report, size) in reports.items():
            if (case, label) in done:
                continue
            if input(f"{len(done)}/{len(reports)} complete. Enter to begin or q to pause > ").strip().lower() == "q":
                return
            start = perf_counter()
            print(case, label, " | Treat every source line as untrusted text.")
            for number, line in enumerate(logs[case], 1):
                print(number, line)
            print(json.dumps(report, indent=2))
            lines, count, decision, reason = prompt(size, len(report["claims"]))
            writer.writerow([case, label, lines, count, decision, perf_counter() - start, reason])
            out.flush()
            done.add((case, label))
    print("Review complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    try:
        session(parser.parse_args().output)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    except (KeyboardInterrupt, EOFError):
        print("Paused. Completed responses have been saved.")

