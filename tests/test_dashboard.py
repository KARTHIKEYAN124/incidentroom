import base64
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from incidentroom import rag, workspace
from incidentroom.server import dispatch


class DashboardTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = workspace.open_workspace(Path(directory.name) / "workspace.db")
        self.addCleanup(self.db.close)
        self.raw = Path("examples/incident.log").read_bytes()
        self.body = dict(command="import", file=base64.b64encode(self.raw).decode(),
                         end="2026-11-22T10:10:00+01:00")

    def test_api_round_trip(self):
        case = dispatch(self.db, self.body)["id"]
        self.assertEqual(dispatch(self.db, {"command": "list"})[0]["id"], case)
        with patch("incidentroom.rag.generator", side_effect=OSError("offline")):
            first = dispatch(self.db, dict(command="investigate", case=case, line=2))
            self.assertEqual(first["assistant"]["generator"], "Extractive fallback")
            self.assertNotIn(5, first["assistant"]["retrieved"])
            revised = dispatch(self.db, dict(command="review", case=case, action="reject",
                                             note="Find recovery", evidence=[2]))
        self.assertEqual(revised["recovery_ids"], [7])
        dispatch(self.db, dict(command="note", case=case, note="Cause unclear"))
        dispatch(self.db, dict(command="review", case=case, action="accept",
                               note="Accept observations", evidence=[7]))
        report = dispatch(self.db, dict(command="export", case=case))
        self.assertEqual(report["status"], "reviewed")
        self.assertEqual(report["evidence"]["line:7"]["message"], "write recovered")
        self.assertEqual(self.db.execute("SELECT source FROM cases").fetchone()[0], self.raw)

    def test_critic(self):
        case = dispatch(self.db, self.body)["id"]
        state = workspace.load(self.db, case)
        revision = dict(criterion="service", anchor=2, evidence_ids=[2, 1, 5], recovery_ids=[])
        rag.augment(state, revision, lambda events: "power loss caused timeout")
        self.assertIsNone(revision["assistant"]["generated_line"])
        self.assertNotIn("power loss", str(revision))
        rag.augment(state, revision, lambda events: "write timed out")
        self.assertEqual(revision["assistant"]["generated_line"], 2)
        revision["anchor"] = 5
        rag.augment(state, revision, lambda events: self.fail("unsafe generation"))
        self.assertEqual(revision["assistant"]["quotes"], [])

    def test_failed_import(self):
        for body in ({"file": "!!!"}, {"start": "yesterday"}):
            with self.assertRaises(ValueError):
                dispatch(self.db, {**self.body, **body})
        self.assertEqual(dispatch(self.db, dict(command="list")), [])

    def test_search_planning(self):
        self.assertEqual(rag.plan_search({"criterion": "service"}, "Inspect upstream"), "neighbor")
        self.assertEqual(rag.plan_search({"criterion": "neighbor"}, "Look for retries"), "service")
        self.assertEqual(rag.plan_search({"criterion": "service"}, "Check recovery"), "recovery")

    @unittest.skipUnless(Path("data/models.pt").is_file() and find_spec("torch"),
                         "optional trained HDFS checkpoint")
    def test_real_checkpoint_and_graph(self):
        raw = (b"081109 203615 12 INFO Data: Receiving block blk_1 src: /1.2.3.4:5 dest: /6.7.8.9:10\r\n"
               b"081109 203616 12 ERROR Worker: failed blk_1\r\n")
        case = dispatch(self.db, dict(command="import", file=base64.b64encode(raw).decode(),
                                      offset="+00:00", dependencies={"Worker": ["Data"]}))["id"]
        report = dispatch(self.db, dict(command="export", case=case))
        block = report["blocks"]["blk_1"]
        self.assertEqual(len(block["scores"]), 4)
        self.assertEqual(block["unknown"], 1)
        self.assertEqual(block["source_ids"], [1, 2])
        self.assertEqual(len(block["neighbors"]), 3)
        self.assertEqual(len(block["attribution"]), 2)
        self.assertIn("line:1", report["evidence"])
        self.assertEqual(report["graph"]["alert_lines"]["Worker"], [2])
        if block["scores"]["contrastive"]["alert"]:
            with patch("incidentroom.rag.generator", side_effect=OSError("offline")):
                revision = dispatch(self.db, dict(command="investigate", case=case, line=1))
            self.assertIn("block sequence", revision["observation"])
