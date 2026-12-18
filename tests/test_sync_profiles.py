import argparse
import contextlib
import io
import json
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


class WantedSkillsTest(unittest.TestCase):
    """Which skills the skills step links, given what profile/settings.json enables."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(os.path.realpath(tmp.name))
        for plugin, name in (("studio", "moodboard"), ("studio", "brand-art"), ("report", "report-web")):
            folder = self.repo / "plugins" / plugin / "skills" / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: x\n---\n")
        (self.repo / ".claude-plugin").mkdir()
        (self.repo / ".claude-plugin/marketplace.json").write_text(json.dumps({"name": "gawean"}))
        (self.repo / "profile").mkdir()

    def enable(self, plugins):
        (self.repo / "profile/settings.json").write_text(json.dumps({"enabledPlugins": plugins}))

    def linked(self):
        wanted, _ = sync.wanted_skills(self.repo)
        return sorted(wanted)

    def test_every_plugin_skill_is_linked_while_no_plugin_of_this_repo_is_enabled(self):
        self.enable({"impeccable@impeccable": True, "studio@elsewhere": True})
        self.assertEqual(self.linked(), ["brand-art", "moodboard", "report-web"])

    def test_an_enabled_plugin_of_this_repo_is_installed_not_linked(self):
        self.enable({"studio@gawean": True})
        self.assertEqual(self.linked(), ["report-web"])

    def test_a_plugin_set_to_false_is_still_linked(self):
        self.enable({"studio@gawean": False, "report@gawean": True})
        self.assertEqual(self.linked(), ["brand-art", "moodboard"])

    def test_a_link_to_a_skill_now_installed_as_a_plugin_is_removed(self):
        profile = self.repo / "profile-dir"
        (profile / "skills").mkdir(parents=True)
        sync.args = argparse.Namespace(dry_run=False, quiet=True)
        state = {}
        self.enable({})
        sync.sync_skills(profile, self.repo, state)
        self.assertTrue((profile / "skills/moodboard").is_symlink())
        self.enable({"studio@gawean": True})
        sync.sync_skills(profile, self.repo, state)
        self.assertEqual(sorted(p.name for p in (profile / "skills").iterdir()), ["report-web"])


if __name__ == "__main__":
    unittest.main()
