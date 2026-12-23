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


class WorkflowsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.repo = self.tmp / "repo"
        (self.repo / "profile/t3-workflows").mkdir(parents=True)
        self.folder = self.tmp / "t3/workflows"
        self.addCleanup(setattr, sync, "T3_WORKFLOWS", sync.T3_WORKFLOWS)
        sync.T3_WORKFLOWS = self.folder
        sync.args = argparse.Namespace(dry_run=False, quiet=True)
        self.state = {}

    def source(self, name, text):
        (self.repo / "profile/t3-workflows" / name).write_text(text)

    def sync(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            sync.sync_t3_workflows(self.repo, self.state)
        return err.getvalue()

    def test_a_workflow_is_copied_and_follows_an_edit(self):
        self.source("retro.ts", "v1")
        self.sync()
        self.assertEqual((self.folder / "retro.ts").read_text(), "v1")
        self.assertFalse((self.folder / "retro.ts").is_symlink())
        self.source("retro.ts", "v2")
        self.sync()
        self.assertEqual((self.folder / "retro.ts").read_text(), "v2")

    def test_a_workflow_the_repo_drops_is_removed(self):
        self.source("retro.ts", "v1")
        self.sync()
        (self.repo / "profile/t3-workflows/retro.ts").unlink()
        self.sync()
        self.assertFalse((self.folder / "retro.ts").exists())

    def test_a_workflow_written_by_hand_is_left_alone(self):
        self.folder.mkdir(parents=True)
        (self.folder / "mine.ts").write_text("mine")
        (self.folder / "retro.ts").write_text("mine too")
        self.source("retro.ts", "v1")
        err = self.sync()
        self.assertEqual((self.folder / "mine.ts").read_text(), "mine")
        self.assertEqual((self.folder / "retro.ts").read_text(), "mine too")
        self.assertIn("left alone", err)

    def test_a_copy_edited_in_place_is_not_overwritten_or_removed(self):
        self.source("retro.ts", "v1")
        self.sync()
        (self.folder / "retro.ts").write_text("edited in T3 Code")
        self.source("retro.ts", "v2")
        self.assertIn("left alone", self.sync())
        (self.repo / "profile/t3-workflows/retro.ts").unlink()
        self.sync()
        self.assertEqual((self.folder / "retro.ts").read_text(), "edited in T3 Code")

    def test_a_stale_temporary_file_is_never_written_through(self):
        self.folder.mkdir(parents=True)
        elsewhere = self.tmp / "elsewhere.txt"
        elsewhere.write_text("not ours")
        (self.folder / ".retro.ts.tmp").symlink_to(elsewhere)
        self.source("retro.ts", "v1")
        self.sync()
        self.assertEqual((self.folder / "retro.ts").read_text(), "v1")
        self.assertEqual(elsewhere.read_text(), "not ours")

    def test_a_dry_run_writes_nothing(self):
        self.source("retro.ts", "v1")
        sync.args = argparse.Namespace(dry_run=True, quiet=True)
        self.sync()
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.state.get("workflows"), {})


class TiersTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.repo = self.tmp / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "profile").mkdir()
        self.profile = self.tmp / "profile-dir"
        self.profile.mkdir()
        sync.args = argparse.Namespace(dry_run=False, quiet=True)
        self.state = {}
        self.settings = self.tmp / "t3-settings.json"
        self.settings.write_text("{}")
        self.addCleanup(setattr, sync, "T3_SETTINGS", sync.T3_SETTINGS)
        sync.T3_SETTINGS = self.settings

    def renderer(self, body):
        (self.repo / "profile/model-tiers.json").write_text("{}")
        (self.repo / "scripts/model_tiers.py").write_text(f"import sys\nkind = sys.argv[2]\n{body}\n")
        sync._tier_rules.clear()

    def sync(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            sync.sync_tiers(self.profile, self.repo, self.state)
        return out.getvalue() + err.getvalue()

    def rule(self, name):
        return self.profile / "rules" / name

    def test_both_rules_are_written_and_follow_a_change(self):
        self.renderer("print('rule', kind, 1)")
        self.sync()
        self.assertEqual(self.rule("model-tiers.md").read_text(), "rule tiers 1\n")
        self.assertEqual(self.rule("pstack-models.md").read_text(), "rule pstack 1\n")
        self.renderer("print('rule', kind, 2)")
        self.sync()
        self.assertEqual(self.rule("model-tiers.md").read_text(), "rule tiers 2\n")

    def test_no_catalog_leaves_the_rules_as_they_are(self):
        self.renderer("print('rule', kind)")
        self.sync()
        self.renderer("sys.stderr.write('no model catalog\\n'); sys.exit(3)")
        sync.args = argparse.Namespace(dry_run=False, quiet=False)
        warnings = sync.warnings
        said = self.sync()
        self.assertEqual(self.rule("model-tiers.md").read_text(), "rule tiers\n")
        self.assertIn("no model catalog", said)
        self.assertEqual(sync.warnings, warnings, "a machine with no catalog is not a failed sync")

    def test_a_machine_without_t3_code_gets_no_rules_and_no_message(self):
        self.renderer("print('rule', kind)")
        self.settings.unlink()
        sync.args = argparse.Namespace(dry_run=False, quiet=False)
        self.assertEqual(self.sync(), "")
        self.assertFalse(self.rule("model-tiers.md").exists())

    def test_a_mistake_in_the_policy_is_a_warning_and_leaves_the_rules(self):
        self.renderer("print('rule', kind)")
        self.sync()
        self.renderer("sys.stderr.write('hihg is not an effort\\n'); sys.exit(2)")
        warnings = sync.warnings
        self.assertIn("hihg", self.sync())
        self.assertEqual(self.rule("model-tiers.md").read_text(), "rule tiers\n")
        self.assertEqual(sync.warnings, warnings + 1)

    def test_a_rule_the_owner_wrote_is_left_alone(self):
        self.rule("pstack-models.md").parent.mkdir()
        self.rule("pstack-models.md").write_text("written by setup-pstack")
        self.renderer("print('rule', kind)")
        self.assertIn("left alone", self.sync())
        self.assertEqual(self.rule("pstack-models.md").read_text(), "written by setup-pstack")
        self.assertEqual(self.rule("model-tiers.md").read_text(), "rule tiers\n")

    def test_dropping_the_policy_removes_the_rules(self):
        self.renderer("print('rule', kind)")
        self.sync()
        (self.repo / "profile/model-tiers.json").unlink()
        sync._tier_rules.clear()
        self.sync()
        self.assertFalse(self.rule("model-tiers.md").exists())
        self.assertFalse(self.rule("pstack-models.md").exists())


if __name__ == "__main__":
    unittest.main()
