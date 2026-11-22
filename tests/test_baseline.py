import unittest
from pathlib import Path

from incidentroom.baseline import classify


class BaselineTests(unittest.TestCase):
    def test_demo_flags_only_warning_block_with_exact_source_lines(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "demo.log"
        with path.open(encoding="utf-8") as lines:
            self.assertEqual(classify(lines), {"blk_1": [2, 3], "blk_2": []})

    def test_duplicate_records_keep_line_numbers_and_missing_header_is_skipped(self):
        record = "081109 203615 12 WARN demo.DataNode: blk_-1 blk_-1 blk_2\n"
        lines = ["ERROR no timestamp blk_3\n", record, record]
        self.assertEqual(classify(lines), {"blk_-1": [2, 3], "blk_2": [2, 3]})

    def test_severity_in_message_does_not_trigger_alert(self):
        lines = ["081109 203615 12 INFO demo.DataNode: ERROR mentioned for blk_1\n"]
        self.assertEqual(classify(lines), {"blk_1": []})
