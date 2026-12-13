import csv
import unittest
from importlib.util import find_spec

from incidentroom.investigate import parse, retrieve, review
from incidentroom.report_evaluation import SCENARIOS, fixture, specialized


class EvidenceTests(unittest.TestCase):
    def test_trace_and_timing(self):
        token = " trace_id=" + "a" * 32
        lines = ["api INFO healthy", "api ERROR timeout", "db INFO recovered",
                 "api INFO rollback completed", "api INFO not recovered",
                 "api INFO restored", "api INFO healthy"]
        raw = "\n".join(f"2026-01-01T10:00:0{i}Z {line}{token if i != 6 else token.replace('aaa', 'bbb')}"
                        for i, line in enumerate(lines))
        events, invalid = parse(raw.encode())
        anchor = events[1]
        evidence = retrieve(events, anchor, "service")
        self.assertEqual({e["id"] for e in evidence}, {1, 2, 3, 4, 5})
        result = review(anchor, evidence, "service", invalid)
        self.assertFalse(result["recovery_ids"])
        self.assertIn("rollback", result["simulated_next_checks"][-1])
        self.assertEqual(retrieve(events, anchor, "recovery"), [events[5]])
        self.assertFalse(review(anchor, [events[6]], "neighbor")["recovery_ids"])

    def test_authored_cases(self):
        with SCENARIOS.open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 15)
        for row in rows:
            with self.subTest(case=row["id"]):
                result = specialized(*parse(fixture(row)))
                self.assertEqual(sorted(result["references"]), list(map(int, row["expected"].split())))
                if row["id"] == "missing-timestamp":
                    self.assertEqual(result["invalid_lines"], [2])

    @unittest.skipUnless(find_spec("numpy"), "optional neural experiment")
    def test_neural_replay(self):
        from incidentroom.neural import predict
        train = [{"a": 3}, {"b": 3}]
        scores = predict(train, [False, True], train)
        self.assertEqual(scores, predict(train, [False, True], train))
        self.assertLess(scores[0], 0.5)
        self.assertGreater(scores[1], 0.5)

    def test_scoring_requires_complete_packet(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from incidentroom.score_reviews import packet, read, compare
        cases = dict(packet())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            header = "case,report,relevant,unsupported,decision,seconds,reason\n"
            path.write_text(header)
            with self.assertRaises(ValueError):
                read(path, cases)
            path.write_text(header + "".join(f"{a},{b},1,1,revise,10,test\n" for a, b in cases))
            rubric = read(path, cases)
            analyst = dict(rubric)
            analyst["disk-retry", "A"] = ({1}, 1, "reject", 20)
            scores = dict(compare(cases, rubric, analyst))
            self.assertAlmostEqual(scores["A"]["decision_accuracy"], 14 / 15)
            self.assertEqual(scores["B"]["reports"], 15)
