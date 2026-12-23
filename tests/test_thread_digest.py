import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, run

SCRIPT = ROOT / "scripts/thread_digest.py"
SINCE, UNTIL = "2026-12-16T00:00:00+07:00", "2026-12-23T00:00:00+07:00"
DAY = "2026-12-18T10:00:00.000Z"


def user(content, at=DAY, **fields):
    return {"type": "user", "timestamp": at, "isSidechain": False, "message": {"role": "user", "content": content}, **fields}


def assistant(message_id, *blocks, at=DAY, model="claude-fable-5-2"):
    return {"type": "assistant", "timestamp": at, "message": {"id": message_id, "model": model, "content": list(blocks)}}


def text(value):
    return {"type": "text", "text": value}


def tool(tool_id, name, **values):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": values}


def command(name, args="", builtin=False):
    tags = [f"<command-message>{name}</command-message>", f"<command-name>/{name}</command-name>"]
    return "\n".join((tags[::-1] if builtin else tags) + [f"<command-args>{args}</command-args>"])


class DigestTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(os.path.realpath(tmp.name))
        self.out = self.home / "out/digest.json"
        self.bin = self.home / "bin"
        self.bin.mkdir()
        (self.home / ".claude-work/projects").mkdir(parents=True)

    def session(self, session_id, *records, cwd="/work/shop", slug="-work-shop", profile=".claude-work", entrypoint="cli"):
        path = self.home / profile / "projects" / slug / f"{session_id}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps({"cwd": cwd, "entrypoint": entrypoint, **r}) + "\n" for r in records))
        return path

    def run_digest(self, *extra, since=SINCE, until=UNTIL):
        env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}"}
        return run(SCRIPT, "--since", since, "--until", until, "--out", self.out, *extra, env=env)

    def digest(self, *extra, **window):
        result = self.run_digest(*extra, **window)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.out.read_text())

    def prompts(self, *extra, **window):
        return [p["text"] for s in self.digest(*extra, **window)["sessions"] for p in s["prompts"]]

    def fake_gh(self, script):
        (self.bin / "gh").write_text(f"#!/bin/sh\n{script}\n")
        (self.bin / "gh").chmod(0o755)

    def install(self, plugin, profile=".claude-work", **fields):
        path = self.home / profile / "plugins/installed_plugins.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"scope": "user", "installedAt": "2026-11-03T06:53:01.490Z", "gitCommitSha": "a" * 40, **fields}
        path.write_text(json.dumps({"version": 2, "plugins": {plugin: [entry]}}))

    def test_keeps_what_the_owner_typed(self):
        self.session(
            "s1",
            user("fix the header"),
            user([text("and the footer"), {"type": "image", "source": {}}]),
            user(command("pstack:poteto-mode", "rebuild <the> form")),
            user([text("Base directory for this skill: /x\n\n# Poteto mode")], isMeta=True),
            user(command("compact", builtin=True)),
            {"type": "attachment", "timestamp": DAY,
             "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": "sent while you worked"}},
            user('use this [Image: a.png]\n\n<t3_context version="1">\nname: a.png\n</t3_context>\n\n[Attached image "a.png" is saved at: /x/a.png]'),
            user("<system-reminder>\nThe date changed.\n</system-reminder>\nship it"),
            user("Context handoff (full_thread_summary):\n[Historical user; x]\nold words\n\nUser message:\ngo ahead"),
        )
        self.assertEqual(self.prompts(), [
            "fix the header", "and the footer", "/pstack:poteto-mode rebuild <the> form", "/compact", "sent while you worked",
            "use this [Image: a.png]", "ship it", "go ahead",
        ])

    def test_drops_what_a_program_wrote(self):
        self.session(
            "s1",
            user("the only prompt"),
            user([{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}], toolUseResult={"stdout": "ok"}),
            user("<system-reminder>\nOnly a reminder.\n</system-reminder>"),
            user("<task-notification>\n<task-id>b1</task-id>\n</task-notification>", origin={"kind": "task-notification"}),
            {"type": "attachment", "timestamp": DAY,
             "attachment": {"type": "queued_command", "commandMode": "task-notification", "prompt": "<task-notification>"}},
            {"type": "attachment", "timestamp": DAY, "attachment": {"type": "hook_additional_context", "content": ["hook words"]}},
            user("<local-command-stdout>Compacted </local-command-stdout>"),
            user("This session is being continued from a previous conversation.", isCompactSummary=True),
            user('[T3 Code: the agent in T3 thread "9f7a" sent this message, not the user.]\n\nDo the task.'),
            user("Delegated task node:delegated-task:x (Spike) in child thread y [completed]:\nDone."),
            user("Update on pull request #35 (https://github.com/o/r/pull/35), which T3 Code is watching for you:\n- passed"),
            user("Pull request #35 (https://github.com/o/r/pull/35) was merged into main by o, so T3 Code stopped watching it."),
            user("a subagent's prompt", isSidechain=True),
        )
        self.assertEqual(self.prompts(), ["the only prompt"])

    def test_the_window_includes_since_and_excludes_until(self):
        self.session(
            "s1",
            user("before", at="2026-12-15T16:59:59.999Z"),
            user("first", at="2026-12-15T17:00:00.000Z"),
            assistant("m1", text("inside"), at="2026-12-22T16:59:59.998Z"),
            user("last", at="2026-12-22T16:59:59.999Z"),
            user("after", at="2026-12-22T17:00:00.000Z"),
            assistant("m2", text("outside"), at="2026-12-22T17:00:01.000Z"),
        )
        self.session("s2", user("another week", at="2026-12-24T00:00:00.000Z"))
        digest = self.digest()
        (session,) = digest["sessions"]
        self.assertEqual([p["text"] for p in session["prompts"]], ["first", "last"])
        self.assertEqual((session["startedAt"], session["endedAt"]), ("2026-12-15T17:00:00.000Z", "2026-12-22T16:59:59.999Z"))
        self.assertEqual(session["lastReplyTail"], "inside")
        self.assertEqual((digest["since"], digest["until"]), (SINCE, UNTIL))

    def test_a_file_untouched_since_the_window_opened_is_left_out(self):
        old = self.session("s1", user("restored from a backup"))
        os.utime(old, (0, 0))
        self.assertEqual(self.prompts(), [])

    def test_skips_noise_sessions(self):
        self.session("real", user("a real prompt"))
        self.session("title", user("write a title"), slug="-work-t3code-claude-title-x")
        self.session("scratch", user("trigger case"), slug="-work-scratchpad-trigger-cwd")
        self.session("temp", user("trigger case"), slug="-private-var-folders-9s-x-T-tmp1oz24vof")
        self.session("headless", user("trigger case"), {"type": "ai-title", "aiTitle": "Case"}, entrypoint="t3-code")
        self.session("machine", user('[T3 Code: scheduled task "x" sent this prompt, not the user typing in this chat.]'), assistant("m1"))
        self.session("agent-1", user("subagent prompt"), slug="-work-shop/real/subagents")
        self.assertEqual([s["sessionId"] for s in self.digest()["sessions"]], ["real"])

    def test_a_titled_terminal_session_is_kept(self):
        self.session("s1", user("typed in a terminal"), {"type": "ai-title", "aiTitle": "Terminal"}, entrypoint="cli")
        self.assertEqual(self.prompts(), ["typed in a terminal"])

    def test_a_fork_counts_only_what_came_after_it(self):
        self.session("source", user("asked once"))
        self.session(
            "fork", user("asked once", forkedFrom={"sessionId": "source"}), user("asked later"),
            user("its source is gone", forkedFrom={"sessionId": "deleted"}),
        )
        self.assertEqual(sorted(self.prompts()), ["asked later", "asked once", "its source is gone"])

    def test_long_prompts_are_cut_with_a_marker(self):
        self.session("s1", user("x" * 25), user("y" * 20))
        self.assertEqual(self.prompts("--max-prompt-chars", "20"), ["x" * 20 + " [cut, 5 more characters]", "y" * 20])

    def test_counters_skills_and_totals(self):
        self.session(
            "s1",
            user(command("mattpocock-skills:retro", "this thread")),
            assistant("m1", text("Looking.")),
            assistant("m1", tool("t1", "Bash", command="ls")),
            assistant("m2", tool("t2", "Skill", skill="deslop"), tool("t3", "Agent", prompt="go"), model="claude-opus-5-5"),
            assistant("m3", tool("t4", "Skill", skill="deslop")),
            user([text("[Request interrupted by user]")]),
            {"type": "system", "subtype": "compact_boundary", "timestamp": DAY},
            user(command("compact", builtin=True)),
            assistant("m4", text("z" * 10 + "e" * 400)),
            assistant("m5", tool("t5", "Read", file_path="/x")),
        )
        self.session("s2", user("hello", at="2026-12-19T10:00:00.000Z"), cwd="/work/blog", slug="-work-blog", profile=".claude")
        digest = self.digest()
        first, second = digest["sessions"]
        self.assertEqual(first["counters"], {
            "ownerPrompts": 2, "assistantTurns": 5, "toolCalls": 5, "subagents": 1, "compactions": 1, "interrupts": 1,
        })
        self.assertEqual(first["models"], ["claude-fable-5-2", "claude-opus-5-5"])
        self.assertEqual(first["skills"], ["mattpocock-skills:retro", "deslop"])
        self.assertEqual(first["lastReplyTail"], "e" * 400)
        self.assertEqual((first["profile"], first["project"]), ("claude-work", "/work/shop"))
        self.assertEqual((second["profile"], second["project"]), ("claude", "/work/blog"))
        self.assertEqual(digest["totals"], {
            "sessions": 2, "ownerPrompts": 3, "byProject": {"/work/shop": 2, "/work/blog": 1},
            "skills": {"deslop": 2, "mattpocock-skills:retro": 1},
        })
        self.assertNotIn("plugins", digest)

    def test_a_t3_worktree_names_its_repository_while_it_exists(self):
        worktree = self.home / ".t3/worktrees/shop/t3-1"
        worktree.mkdir(parents=True)
        (worktree / ".git").write_text("gitdir: /work/shop/.git/worktrees/t3-1\n")
        gone = self.home / ".t3/worktrees/shop/t3-2"
        self.session("s1", user("one"), cwd=f"{worktree}/apps/web", slug="-t3-1")
        self.session("s2", user("two"), cwd=str(gone), slug="-t3-2")
        first, second = self.digest()["sessions"]
        self.assertEqual((first["project"], first["repository"]), (str(worktree), "/work/shop"))
        self.assertEqual(second["project"], str(gone))
        self.assertNotIn("repository", second)

    def test_stdout_is_one_summary_line_without_prompts(self):
        self.session("s1", user("client secret"))
        result = self.run_digest()
        (line,) = result.stdout.splitlines()
        self.assertEqual(json.loads(line), {
            "out": str(self.out), "since": SINCE, "until": UNTIL, "sessions": 1, "prompts": 1, "bytes": self.out.stat().st_size,
        })
        self.assertNotIn("client secret", result.stdout + result.stderr)

    def test_two_runs_are_byte_identical(self):
        for n in range(5):
            self.session(f"s{n}", user(f"prompt {n}"), assistant(f"m{n}", tool("t", "Skill", skill=f"skill-{n}")))
        self.digest()
        first = self.out.read_bytes()
        self.digest()
        self.assertEqual(self.out.read_bytes(), first)
        self.assertEqual(os.listdir(self.out.parent), ["digest.json"])

    def test_a_failing_gh_leaves_an_error_on_the_entry(self):
        self.session("s1", user("hello"))
        self.install("mattpocock-skills@mattpocock")
        self.fake_gh("echo 'gh: command broken' >&2; exit 1")
        digest = self.digest("--plugins")
        (entry,) = digest["plugins"]
        self.assertEqual((entry["plugin"], entry["installedSha"]), ("mattpocock-skills@mattpocock", "a" * 40))
        self.assertIn("gh: command broken", entry["error"])
        self.assertIsNone(entry["behind"])
        self.assertEqual(len(digest["sessions"]), 1)

    def test_plugins_report_upstream_changes(self):
        files = [".github/ci.yml", *(f"docs/{n:02}.md" for n in range(60)), "skills/tdd/SKILL.md"]
        answer = {"ahead_by": 2, "commits": [{"sha": "b"}, {"sha": "c"}], "files": [{"filename": f} for f in files]}
        (self.home / "answer.json").write_text(json.dumps(answer))
        self.fake_gh(f'echo "$@" >> "{self.home}/asked"; cat "{self.home}/answer.json"')
        self.install("mattpocock-skills@mattpocock", lastUpdated="2026-12-01T00:00:00.000Z")
        self.install("mattpocock-skills@mattpocock", profile=".claude", lastUpdated="2026-12-02T00:00:00.000Z")
        (entry,) = self.digest("--plugins")["plugins"]
        self.assertEqual((self.home / "asked").read_text().split(), ["api", f"repos/mattpocock/skills/compare/{'a' * 40}...HEAD"])
        self.assertEqual((entry["upstreamSha"], entry["behind"], entry["profiles"]), ("c", True, ["claude", "claude-work"]))
        self.assertEqual(entry["installedAt"], "2026-12-01T00:00:00.000Z")
        self.assertEqual(entry["changedPaths"][0], "skills/tdd/SKILL.md")
        self.assertEqual((len(entry["changedPaths"]), entry["changedPathsCut"]), (50, True))

    def test_a_current_plugin_is_not_behind(self):
        self.fake_gh("""echo '{"ahead_by": 0, "commits": [], "files": [], "merge_base_commit": {"sha": "a"}}'""")
        self.install("mattpocock-skills@mattpocock")
        (entry,) = self.digest("--plugins")["plugins"]
        self.assertEqual((entry["upstreamSha"], entry["behind"], entry["changedPaths"]), ("a", False, []))

    def test_a_profile_without_sessions_folder_is_refused(self):
        result = self.run_digest("--profile", self.home / "typo")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
