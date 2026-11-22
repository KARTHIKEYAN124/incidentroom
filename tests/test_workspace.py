import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "incident.log"


class WorkspaceJourneys(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "test.sqlite3"

    def cli(self, *args, succeeds=True):
        process = subprocess.run(
            [sys.executable, "-m", "incidentroom.workspace", "--db", str(self.db), *map(str, args)],
            capture_output=True, text=True,
        )
        if succeeds:
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout)
        self.assertNotEqual(process.returncode, 0)
        return process.stderr

    def import_fixture(self):
        return self.cli("import", FIXTURE, "--end", "2026-11-22T10:10:00+01:00")

    def test_import_and_triage(self):
        result = self.import_fixture()
        self.assertEqual(result["timeline"], [2])
        self.assertEqual(result["invalid_lines"], [6])
        state = self.cli("show", result["id"])
        self.assertEqual(state["events"][1]["timestamp"], "2026-11-22T10:00:01+01:00")

    def test_investigate_misleading_events(self):
        case = self.import_fixture()["id"]
        revision = self.cli("investigate", case, 2)
        self.assertEqual(revision["evidence_ids"], [2, 1, 5])
        self.assertTrue(all(item["status"] == "unresolved" for item in revision["hypotheses"]))

    def test_reject_and_revise(self):
        case = self.import_fixture()["id"]
        self.cli("investigate", case, 2)
        revision = self.cli("review", case, "reject", "Check recovery", "--evidence", 2)
        self.assertEqual(revision["criterion"], "recovery")
        self.assertEqual(revision["recovery_ids"], [7])
        report = self.cli("export", case)
        self.assertEqual(report["revisions"][0]["decision"]["action"], "reject")
        self.assertEqual(report["evidence"]["line:7"]["message"], "write recovered")
        followup = self.cli("review", case, "revise", "Look at neighboring services")
        self.assertEqual(followup["criterion"], "neighbor")
        self.assertEqual(followup["evidence_ids"], [2, 4])

    def test_review_and_export(self):
        case = self.import_fixture()["id"]
        self.cli("investigate", case, 2)
        self.cli("review", case, "accept", "Accept for follow-up", "--evidence", 2)
        report = self.cli("export", case)
        self.assertEqual(report["status"], "reviewed")
        self.assertIn("write timed out", report["evidence"]["line:2"]["line"])
        self.assertTrue(report["revisions"][0]["simulated_next_checks"])

    def test_failed_import_and_recovery(self):
        oversized = self.db.parent / "too-large.log"
        with oversized.open("wb") as source:
            source.truncate(10 * 1024 * 1024 + 1)
        self.assertIn("10 MiB", self.cli("import", oversized, succeeds=False))
        self.assertEqual(self.cli("dashboard")["case_volume"], 0)
        self.assertEqual(self.import_fixture()["timeline"], [2])

    def test_restart_and_audit(self):
        case = self.import_fixture()["id"]
        self.cli("note", case, "Follow up tomorrow")
        self.cli("investigate", case, 2)
        self.cli("review", case, "false-alert", "Known maintenance")
        dashboard = self.cli("dashboard")
        self.assertEqual(dashboard["false_alerts"], 1)
        self.assertEqual(dashboard["cases"][0]["history"][1]["note"], "Follow up tomorrow")
