import argparse
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, load

sync = load(ROOT / "scripts/sync_profiles.py")


class LinkTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.repo = self.tmp / "repo"
        self.src = self.repo / "learn"
        self.src.mkdir(parents=True)
        self.dst = self.tmp / "project/.claude/skills/learn"
        self.dst.parent.mkdir(parents=True)
        sync.args = argparse.Namespace(dry_run=False, quiet=True)

    def link(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            ok = sync.link(self.tmp / "project", self.repo, self.src, self.dst, "project skill learn")
        return ok, err.getvalue()

    def test_creates_a_missing_link(self):
        ok, _ = self.link()
        self.assertTrue(ok)
        self.assertEqual(os.readlink(self.dst), str(self.src))

    def test_leaves_a_link_into_another_checkout(self):
        other = self.tmp / "other-clone/learn"
        other.mkdir(parents=True)
        self.dst.symlink_to(other)
        ok, err = self.link()
        self.assertFalse(ok)
        self.assertEqual(os.readlink(self.dst), str(other))
        self.assertIn("left alone", err)

    def test_repoints_a_link_into_this_repo(self):
        old = self.repo / "old/learn"
        old.mkdir(parents=True)
        self.dst.symlink_to(old)
        ok, _ = self.link()
        self.assertTrue(ok)
        self.assertEqual(os.readlink(self.dst), str(self.src))

    def test_repoints_a_dead_link(self):
        self.dst.symlink_to(self.tmp / "deleted-clone/learn")
        ok, _ = self.link()
        self.assertTrue(ok)
        self.assertEqual(os.readlink(self.dst), str(self.src))

    def test_leaves_a_different_folder(self):
        self.dst.mkdir()
        (self.dst / "SKILL.md").write_text("mine")
        ok, _ = self.link()
        self.assertFalse(ok)
        self.assertFalse(self.dst.is_symlink())


if __name__ == "__main__":
    unittest.main()
