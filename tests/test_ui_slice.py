import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

CHECK = skill("ui-slice", "references", "check_slice.py")

UNIT_2 = "| 2 | table | pass | 4 moved, 0 stray | pass | within budget | 4 tried, 0 fail | def456 |"

RECORD = """# 01. Settings

Status: reviewed
Task: staff change their notification settings
Pace: unit
Branch: s01
PR:

## Brief

Make it calmer.

## Units

| Unit | Part | Check | Pictures | Sweep | Drift | Faults | Commit |
|---|---|---|---|---|---|---|---|
| 1 | header | pass | 3 moved, 0 stray | pass | within budget | 6 tried, 0 fail | abc123 |
{unit_2}

## Review

Reviewer: codex
Range: aaa..bbb
Findings: {findings}

| Finding | Severity | State |
|---|---|---|
| Crash on empty list | high | fixed def456 |

## Decisions

- owner chose one column over two

## Open

- none
"""


def index(target):
    return f"# Plan\n\n| id | page | status | record |\n|---|---|---|---|\n| 1 | Settings | building | [{target}]({target}) |\n"


class CheckSliceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.record = self.dir / "01.md"
        self.plan = self.dir / "plan.md"

    def check(self, unit_2=UNIT_2, findings="1 high, 0 medium, 2 low", linked=None):
        self.record.write_text(RECORD.format(unit_2=unit_2, findings=findings))
        if linked is None:
            return run(CHECK, self.record)
        self.plan.write_text(index(linked))
        return run(CHECK, self.record, "--index", self.plan)

    def test_a_complete_record_and_its_index_pass(self):
        r = self.check(linked="01.md")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_unit_row_with_the_wrong_cell_count_fails(self):
        r = self.check(unit_2="| 2 | table `a|b` | | | | | | def456 |")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("9 cells, want 8", r.stdout)

    def test_an_escaped_pipe_stays_inside_its_cell(self):
        r = self.check(unit_2=r"| 2 | table `a\|b` | pass | 4 moved, 0 stray | pass | within budget | 4 tried, 0 fail | def456 |")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_index_linking_a_longer_name_does_not_link_the_record(self):
        r = self.check(linked="101.md")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("index does not link 01.md", r.stdout)

    def test_a_stated_high_count_below_the_listed_one_fails(self):
        r = self.check(findings="0 high, 0 medium, 2 low")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("0 high counted, 1 listed", r.stdout)


if __name__ == "__main__":
    unittest.main()
