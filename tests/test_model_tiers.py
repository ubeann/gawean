import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, run

SCRIPT = ROOT / "scripts/model_tiers.py"
EMAIL = "owner@example.com"
CLAUDE_EFFORTS = ["low", "medium", "high", "xhigh", "max", "ultrathink"]


def model(model_id, option="effort", values=("low", "medium", "high", "xhigh", "max")):
    return {"id": model_id, "options": {option: list(values)}}


def weekly(window, left):
    return {"id": window, "kind": "weekly", "remainingPercent": left}


class ModelTiersTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.catalog_file = self.tmp / "model-catalog.json"
        self.env = {
            **os.environ,
            "T3_SETTINGS": str(self.tmp / "settings.json"),
            "SKILLS_MACHINE_FILE": str(self.tmp / "machine.json"),
            "MODEL_TIERS_POLICY": str(self.tmp / "policy.json"),
            "T3_BIN": str(self.tmp / "t3"),
        }
        self.drivers = {"claude_a": "claudeAgent", "claude_b": "claudeAgent", "codex": "codex", "agy": "antigravity"}
        self.accounts(*self.drivers)
        self.catalog(
            claude_a=[model("claude-opus-5-6"), model("claude-fable-5-2")],
            claude_b=[model("claude-opus-5-6"), model("claude-fable-5-2")],
            codex=[model("gpt-6.2-sol", "reasoningEffort")],
            agy=[model("gemini-4-neon", "thought_level", ["low", "medium", "high"]),
                 model("claude-opus-5-5", "thought_level", ["low", "medium", "high"])],
        )
        self.limits()

    def write(self, name, data):
        (self.tmp / name).write_text(json.dumps(data))

    def accounts(self, *enabled):
        self.write("settings.json", {"providerInstances": {
            iid: {"driver": driver, "displayName": EMAIL, "enabled": iid in enabled} for iid, driver in self.drivers.items()}})

    def catalog(self, **models):
        self.write("model-catalog.json", {"capturedAt": "2026-12-01T10:00:00Z", "instances": {
            iid: {"driver": self.drivers[iid], "models": found} for iid, found in models.items()}})

    def limits(self, **windows):
        self.write("limits.json", {"accounts": [
            {"id": f"env-1:{iid}", "email": EMAIL, "limits": {"windows": windows.get(iid, [weekly("seven_day", 50)])}}
            for iid in self.drivers]})
        self.t3(f'cat "{self.tmp}/limits.json"')

    def t3(self, body):
        (self.tmp / "t3").write_text(f"#!/bin/sh\n{body}\n")
        (self.tmp / "t3").chmod(0o755)

    def policy(self, pstack=None, **roles):
        self.write("policy.json", {
            "minRemainingPercent": 10,
            "roles": {role: {"use": f"work for {role}", "prefer": prefer} for role, prefer in roles.items()},
            "pstack": pstack or {}, "context": [{"driver": "codex", "note": "Codex note."}]})

    def cli(self, *args, code=0, **kwargs):
        r = run(SCRIPT, *args, env=self.env, **kwargs)
        self.assertEqual(r.returncode, code, r.stderr)
        return r

    def show(self):
        return json.loads(self.cli("show", "--json").stdout)

    def picked(self, role="work"):
        found = self.show()["roles"][role]
        return found["instanceId"], found["model"]


class ShowTest(ModelTiersTest):
    def test_the_first_preference_that_can_run_wins(self):
        self.policy(work=[["codex", "gpt-*-sol", "medium"], ["claudeAgent", "claude-opus-*", "high"]])
        self.assertEqual(self.show(), {"unfilled": [], "roles": {"work": {
            "instanceId": "codex", "driver": "codex", "model": "gpt-6.2-sol",
            "options": [{"id": "reasoningEffort", "value": "medium"}], "remainingPercent": 50}}})

    def test_the_newest_version_a_glob_matches_wins(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]], other=[["codex", "gpt-*-sol", "high"]])
        self.accounts("claude_a", "codex")
        self.catalog(
            claude_a=[model("claude-opus-5-20261101"), model("claude-opus-5-6"), model("claude-sonnet-7"), model("claude-opus-5-5")],
            codex=[model("gpt-6.9-sol"), model("gpt-6.10-sol")])
        self.assertEqual(self.picked(), ("claude_a", "claude-opus-5-6"))
        self.assertEqual(self.picked("other"), ("codex", "gpt-6.10-sol"))

    def test_the_account_with_the_most_left_runs_the_role(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]])
        self.limits(claude_a=[weekly("seven_day", 40)], claude_b=[weekly("seven_day", 96)])
        self.assertEqual(self.picked()[0], "claude_b")
        self.limits(claude_a=[weekly("seven_day", 96)], claude_b=[weekly("seven_day", 40)])
        self.assertEqual(self.picked()[0], "claude_a")

    def test_an_account_under_the_floor_is_skipped_for_the_other_one(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"], ["codex", "gpt-*-sol", "high"]])
        self.limits(claude_a=[weekly("seven_day", 9)], claude_b=[weekly("seven_day", 10)])
        self.assertEqual(self.picked(), ("claude_b", "claude-opus-5-6"))
        row = self.cli("show").stdout.splitlines()[1]
        self.assertRegex(row, r"^work +claude_b +claude-opus-5-6 +high +10% +claude_a: claude-opus-5-6 has 9% left$")

    def test_a_role_moves_to_its_fallback_when_every_account_is_under_the_floor(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"], ["codex", "gpt-*-sol", "high"]])
        self.limits(claude_a=[weekly("seven_day", 1)], claude_b=[weekly("seven_day", 2)])
        self.assertEqual(self.picked()[0], "codex")

    def test_one_account_without_limits_does_not_hide_the_others(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"], ["codex", "gpt-*-sol", "medium"]])
        self.limits(claude_a=[weekly("seven_day", 1)], claude_b=[weekly("seven_day", 2)])
        usage = json.loads((self.tmp / "limits.json").read_text())
        usage["accounts"][-1]["limits"] = None
        self.write("limits.json", usage)
        self.assertEqual(self.picked(), ("codex", "gpt-6.2-sol"))

    def test_the_newest_model_wins_over_the_account_with_more_left(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]])
        self.catalog(claude_a=[model("claude-opus-5-5")], claude_b=[model("claude-opus-5-6")])
        self.assertEqual(self.picked(), ("claude_b", "claude-opus-5-6"))
        self.limits(claude_a=[weekly("seven_day", 90)], claude_b=[weekly("seven_day", 40)])
        self.assertEqual(self.picked(), ("claude_b", "claude-opus-5-6"))
        self.assertLess(*map(self.cli("render", "tiers").stdout.find, ("claude-opus-5-6", "claude-opus-5-5")))

    def test_only_the_week_that_governs_the_model_counts(self):
        self.policy(opus=[["claudeAgent", "claude-opus-*", "high"]], fable=[["claudeAgent", "claude-fable-*", "high"]])
        self.accounts("claude_a")
        session = {"id": "five_hour", "kind": "session", "remainingPercent": 3}
        self.limits(claude_a=[session, weekly("seven_day", 60), weekly("seven_day_fable", 2)])
        shown = self.show()
        self.assertEqual(shown["roles"]["opus"]["remainingPercent"], 60)
        self.assertEqual(shown["unfilled"], ["fable"])

    def test_antigravity_counts_gemini_and_other_models_apart(self):
        self.policy(gemini=[["antigravity", "gemini-*-neon", "high"]], other=[["antigravity", "claude-opus-*", "high"]])
        self.limits(agy=[weekly("gemini-weekly", 2), weekly("3p-weekly", 80)])
        shown = self.show()
        self.assertEqual(shown["unfilled"], ["gemini"])
        self.assertEqual(shown["roles"]["other"]["remainingPercent"], 80)
        self.limits(agy=[weekly("gemini-weekly", 80), weekly("3p-weekly", 2)])
        shown = self.show()
        self.assertEqual(shown["unfilled"], ["other"])
        self.assertEqual(shown["roles"]["gemini"]["remainingPercent"], 80)

    def test_a_lapsed_provider_empties_its_only_seat_and_a_fallback_fills_the_other(self):
        self.policy(seat=[["codex", "gpt-*-sol", "high"]],
                    work=[["codex", "gpt-*-sol", "high"], ["antigravity", "gemini-*-neon", "high"]])
        self.accounts("claude_a", "agy")
        shown = self.show()
        self.assertEqual(shown["unfilled"], ["seat"])
        self.assertNotIn("seat", shown["roles"])
        self.assertEqual(shown["roles"]["work"]["instanceId"], "agy")
        self.assertRegex(self.cli("show").stdout, r"(?m)^seat +UNFILLED .*codex: no enabled account$")

    def test_an_effort_the_model_lacks_is_lowered_to_its_highest(self):
        self.policy(work=[["antigravity", "gemini-*-neon", "xhigh"]])
        self.assertEqual(self.show()["roles"]["work"]["options"], [{"id": "thought_level", "value": "high"}])

    def test_without_quota_the_roles_still_resolve(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]])
        self.t3(f"echo {EMAIL} >&2; exit 1")
        r = self.cli("show", "--json")
        self.assertIsNone(json.loads(r.stdout)["roles"]["work"]["remainingPercent"])
        self.assertIn("without it", r.stderr)
        self.assertNotIn(EMAIL, r.stderr)

    def test_a_missing_catalog_stops_with_how_to_make_one(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]])
        self.catalog_file.unlink()
        for args in (["show"], ["show", "--json"], ["render", "tiers"], ["render", "pstack"]):
            err = self.cli(*args, code=3).stderr
            self.assertIn("orchestrator_capabilities", err)
            self.assertIn("snapshot", err)

    def test_a_mistake_in_the_policy_stops_the_run(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "hihg"]])
        self.assertIn("hihg", self.cli("show", code=2).stderr)
        self.policy(pstack={"bug-fix": ["wrok"]}, work=[["claudeAgent", "claude-opus-*", "high"]])
        self.assertIn("wrok", self.cli("render", "pstack", code=2).stderr)
        self.write("policy.json", {"minRemainingPercent": 10, "roles": {"work": {"use": "x", "prefer": None}}, "pstack": {}, "context": []})
        self.assertIn("shape", self.cli("show", code=2).stderr)


class SnapshotTest(ModelTiersTest):
    def answer(self, efforts=CLAUDE_EFFORTS, **models):
        return json.dumps({"providers": [
            {"providerInstanceId": iid, "driverKind": self.drivers[iid], "canRunChildTask": iid != "claude_b",
             "models": [{"id": m, "options": [{"id": "effort", "values": efforts, "default": "medium"}]} for m in ids]}
            for iid, ids in models.items()]})

    def test_it_reports_the_changes_and_keeps_only_what_can_run(self):
        self.catalog_file.unlink()
        self.cli("snapshot", input=self.answer(claude_a=["claude-opus-5-5", "claude-haiku-5-5"], claude_b=["claude-opus-5-5"]))
        r = self.cli("snapshot", input=self.answer(claude_a=["claude-opus-5-6", "claude-haiku-5-5"], claude_b=["claude-opus-5-6"]))
        self.assertEqual(r.stdout.splitlines()[:-1],
                         ["added: claude_a/claude-opus-5-6", "removed: claude_a/claude-opus-5-5"])
        saved = json.loads(self.catalog_file.read_text())
        self.assertRegex(saved["capturedAt"], r"^\d{4}-\d\d-\d\dT")
        self.assertEqual(saved["instances"], {"claude_a": {"driver": "claudeAgent", "models": [
            {"id": "claude-opus-5-6", "options": {"effort": CLAUDE_EFFORTS}},
            {"id": "claude-haiku-5-5", "options": {"effort": CLAUDE_EFFORTS}}]}})

    def test_show_runs_on_what_snapshot_saved(self):
        self.policy(work=[["claudeAgent", "claude-opus-*", "high"]])
        self.limits(claude_b=[weekly("seven_day", 100)])
        self.cli("snapshot", input=self.answer(claude_a=["claude-opus-6"], claude_b=["claude-opus-6"]))
        self.assertEqual(self.picked(), ("claude_a", "claude-opus-6"))

    def test_a_dry_run_reports_and_writes_nothing(self):
        before = self.catalog_file.read_text()
        r = self.cli("snapshot", "--dry-run", input=self.answer(claude_a=["claude-opus-6"]))
        self.assertIn("added: claude_a/claude-opus-6", r.stdout)
        self.assertEqual(self.catalog_file.read_text(), before)

    def test_json_says_what_changed_and_whether_the_catalog_was_written(self):
        def snap(answer, *flags):
            before = self.catalog_file.read_text()
            result = json.loads(self.cli("snapshot", "--json", *flags, input=answer).stdout)
            self.assertEqual(result["written"], self.catalog_file.read_text() != before)
            return result

        self.catalog(claude_a=[model("claude-opus-5-5")])
        new = self.answer(claude_a=["claude-opus-5-6"])
        diff = {"added": ["claude_a/claude-opus-5-6"], "removed": ["claude_a/claude-opus-5-5"], "changed": True}
        diff["options"] = []
        same = {"added": [], "removed": [], "options": []}
        self.assertEqual(snap(new, "--dry-run"), {**diff, "written": False})
        self.assertEqual(snap(new), {**diff, "written": True})
        self.assertEqual(snap(new), {**same, "changed": False, "written": False})
        fewer = self.answer(efforts=["low", "medium"], claude_a=["claude-opus-5-6"])
        fewer_levels = {**same, "options": ["claude_a/claude-opus-5-6"], "changed": True}
        self.assertEqual(snap(fewer, "--dry-run"), {**fewer_levels, "written": False})
        self.assertEqual(snap(fewer), {**fewer_levels, "written": True})

    def test_an_on_off_option_is_not_a_change(self):
        answer = json.loads(self.answer(claude_a=["claude-opus-5-6"]))
        self.cli("snapshot", input=json.dumps(answer))
        answer["providers"][0]["models"][0]["options"].append({"id": "fastMode", "values": [False, True]})
        result = json.loads(self.cli("snapshot", "--json", input=json.dumps(answer)).stdout)
        self.assertFalse(result["changed"])
        self.assertNotIn("fastMode", self.catalog_file.read_text())

    def test_an_answer_it_cannot_use_leaves_the_catalog_alone(self):
        before = self.catalog_file.read_text()
        for bad in ("", "[]", '{"providers": [{"models": []}]}', self.answer(claude_b=["claude-opus-6"])):
            self.cli("snapshot", input=bad, code=2)
            self.assertEqual(self.catalog_file.read_text(), before)


class RenderTest(ModelTiersTest):
    def setUp(self):
        super().setUp()
        self.policy(
            pstack={"feature, refactoring": ["work"], "arena runners": ["work", "seat"], "arena cross-judge pool": ["seat"]},
            work=[["claudeAgent", "claude-opus-*", "xhigh"], ["codex", "gpt-*-sol", "medium"]],
            seat=[["codex", "gpt-*-sol", "high"]])

    def test_output_repeats_and_ignores_quota_and_holds_no_email(self):
        for name in ("tiers", "pstack"):
            self.limits()
            first = self.cli("render", name).stdout
            self.limits(**{iid: [weekly("seven_day", 0)] for iid in self.drivers})
            self.assertEqual(self.cli("render", name).stdout, first)
            self.assertNotIn(EMAIL, first)

    def test_pstack_file(self):
        head = "# Generated by scripts/model_tiers.py from profile/model-tiers.json.\n# defaults: 3\n# budget: large (xhigh)\n"
        self.assertEqual(self.cli("render", "pstack").stdout, head + (
            "feature, refactoring: opus xhigh\narena runners: opus xhigh, inherit-parent\narena cross-judge pool: inherit-parent\n"))

    def test_pstack_drops_a_seat_nothing_can_fill(self):
        self.accounts("claude_a")
        lines = self.cli("render", "pstack").stdout.splitlines()
        self.assertIn("arena runners: opus xhigh", lines)
        self.assertIn("arena cross-judge pool: inherit-parent", lines)

    def test_tiers_lists_each_choice_with_its_accounts_in_order(self):
        out = self.cli("render", "tiers").stdout
        self.assertIn("| work | work for work | `claude_a` or `claude_b`, `claude-opus-5-6`, `effort=xhigh` "
                      "| `codex`, `gpt-6.2-sol`, `reasoningEffort=medium` |", out)
        self.assertIn(f"python3 {SCRIPT} show", out)
        self.assertIn("2026-12-01", out)
        self.assertIn("Codex note.", out)

    def test_tiers_names_each_claude_account_by_its_config_dir(self):
        settings = json.loads((self.tmp / "settings.json").read_text())
        settings["providerInstances"]["claude_b"]["config"] = {"homePath": "~/.claude-sharing"}
        self.write("settings.json", settings)
        self.assertIn("unset is `claude_a`; `~/.claude-sharing` is `claude_b`.", self.cli("render", "tiers").stdout)

    def test_tiers_marks_a_role_nothing_can_run(self):
        self.accounts("claude_a")
        out = self.cli("render", "tiers").stdout
        self.assertIn("| seat | work for seat | unfilled | none |", out)
        self.assertNotIn("Codex note.", out)


class ShippedPolicyTest(ModelTiersTest):
    def setUp(self):
        super().setUp()
        self.env["MODEL_TIERS_POLICY"] = str(ROOT / "profile/model-tiers.json")
        claude = [model("claude-opus-5-6"), model("claude-sonnet-5-6"), model("claude-fable-5-2")]
        self.catalog(claude_a=claude, claude_b=claude,
                     codex=[model(m, "reasoningEffort") for m in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-luna")],
                     agy=[model(m, "thought_level") for m in ("gemini-4-neon", "gemini-4-carbon", "gemini-helium")])

    def test_every_role_is_filled_and_none_by_fable(self):
        shown = self.show()
        self.assertEqual(shown["unfilled"], [])
        self.assertNotIn("fable", json.dumps(shown))
        self.assertEqual({shown["roles"][f"review seat {n}"]["driver"] for n in (1, 2, 3)},
                         {"claudeAgent", "codex", "antigravity"})

    def test_the_tiers_rule_stays_short(self):
        self.assertLess(len(self.cli("render", "tiers").stdout.splitlines()), 60)


if __name__ == "__main__":
    unittest.main()
