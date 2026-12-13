import csv
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from incidentroom.human_review import session
from incidentroom.score_reviews import packet, read


class HumanReviewTests(unittest.TestCase):
    @patch("builtins.print")
    def test_pause_resume_and_score_input(self, _):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            response = ["", "1", "1", "revise", "test fixture"]
            with patch("builtins.input", side_effect=response + ["q"]):
                session(path)
            with path.open(newline="") as source:
                self.assertEqual(len(list(csv.DictReader(source))), 1)
            with patch("builtins.input", side_effect=response * 29):
                session(path)
            self.assertEqual(len(read(path, dict(packet()))), 30)


@unittest.skipUnless(find_spec("torch"), "optional PyTorch environment")
class DeepTests(unittest.TestCase):
    def setUp(self):
        import torch
        torch.set_num_threads(1)

    def test_benchmark(self):
        from incidentroom.deep import benchmark, encode
        keys = list(range(10))
        selected = {i: (bool(i % 2), "development" if i < 8 else "held-out") for i in keys}
        traces = {i: [(10, "INFO", "start"), (20, "INFO", str(i % 2))] for i in keys}
        traces[9].append((30, "ERROR", "unseen"))
        x, _ = encode(traces, keys, 8)
        self.assertEqual(x[9, 2].item(), 1)
        self.assertEqual(x[8, 2].item(), 0)
        results = benchmark(selected, traces, epochs=2)
        for name in ("logbert", "lstm", "transformer", "contrastive"):
            self.assertEqual(set(results[name]["cases"]), {8, 9})
        self.assertEqual({a["line"] for a in results["transformer"]["cases"][9]["attribution"]},
                         {10, 20, 30})
        self.assertTrue(all(i < 8 for i in results["contrastive"]["cases"][9]["neighbors"]))
        selected[9] = (False, "held-out")
        replay = benchmark(selected, traces, epochs=2)
        for name in results:
            self.assertEqual(results[name]["cases"][9]["score"], replay[name]["cases"][9]["score"])

    def test_graph(self):
        from incidentroom.graph import fit, analyze
        model = fit()
        state = {"id": "test", "timeline": [3],
                 "events": [{"service": s, "id": i} for i, s in enumerate("abcd", 1)]}
        result = analyze(model, state, {"a": ["b"], "b": ["c"]})
        scores = result["simulated_exposure_scores"]
        self.assertGreater(scores["a"], scores["d"])
        self.assertGreater(scores["b"], scores["d"])
        self.assertEqual(result["alert_lines"]["c"], [3])
        with self.assertRaises(ValueError):
            analyze(model, state, {"a": ["unknown"]})
