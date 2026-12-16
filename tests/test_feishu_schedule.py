import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "plugins/feishu-group-meeting/skills/feishu-sync-group-meeting/scripts/update_schedule.py"
)


class ScheduleRotationTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.schedule = Path(directory.name) / "schedule.md"
        config = self.schedule.with_name("config.json")
        config.write_text("{}", encoding="utf-8")
        self.env = dict(os.environ, FEISHU_GROUP_MEETING_CONFIG=str(config))

    def rotate(self, *args):
        return subprocess.check_output(
            [sys.executable, str(SCRIPT), "--schedule-file", str(self.schedule), *args],
            env=self.env, text=True,
        )

    def test_team_updates_do_not_require_a_presenter_column(self):
        original = """|姓名|Work Report|News|
|---|---|---|
|甲|😀本周同学|😀本周同学|
|乙||😀本周同学|
|丙|||
|丁|||

⌛️暂定本周组会时间：[周五]2026-12-18 10:00–12:00
"""
        self.schedule.write_text(original, encoding="utf-8")
        preview = self.rotate("--dry-run")
        self.assertEqual(self.schedule.read_text(encoding="utf-8"), original)
        summary = self.rotate()
        updated = self.schedule.read_text(encoding="utf-8")
        self.assertEqual(updated, """|姓名|Work Report|News|
|---|---|---|
|甲|||
|乙|😀本周同学||
|丙||😀本周同学|
|丁||😀本周同学|

⌛️暂定本周组会时间：[周五]2026-12-25 10:00–12:00
""")
        self.assertIn(updated, preview)
        self.assertLess(summary.index("合生鸿"), summary.index("FM Agent"))

    def test_preserve_team_order_and_retired_columns(self):
        for header, extra in (
            ("合生鸿|FM Agent", ["小林|小王", "小陈|", "小张|小赵"]),
            ("姓名|Showcase Session", ["小林|😀本周同学", "小陈|🚫跳过1次", "|"]),
        ):
            with self.subTest(header=header):
                original = f"""|姓名|Work Report|News|{header}|
|---|---|---|---|---|
|甲|😀本周同学|😀本周同学|{extra[0]}|
||||{extra[1]}|
|乙|🚫跳过1次|😀本周同学|{extra[2]}|
"""
                self.schedule.write_text(original, encoding="utf-8")
                summary = self.rotate()
                expected = original.replace("甲|😀本周同学", "甲|😀已讲").replace(
                    "乙|🚫跳过1次", "乙|🚫跳过0次(😀本周同学)"
                )
                self.assertEqual(self.schedule.read_text(encoding="utf-8"), expected)
                self.assertNotIn("Showcase", summary)
                self.assertNotIn("小林", summary)
                self.assertNotIn("小陈", summary)
