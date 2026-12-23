#!/usr/bin/env python3
"""Digest a window of Claude Code sessions into one JSON file small enough for an agent to read.

  python3 scripts/thread_digest.py --since 2026-12-16T00:00:00+07:00 \\
      --until 2026-12-23T00:00:00+07:00 --out ~/digest.json --plugins

Reads <profile>/projects/<slug>/*.jsonl in ~/.claude and every ~/.claude-*, and keeps per session
what the owner typed, the skills loaded, a few counters and the end of the last reply. The window
includes --since and excludes --until; a time without an offset is local, and --until defaults to now.
Every figure covers the window only, so startedAt is the first activity in it.

  assistantTurns   assistant messages, however many records each was split into
  subagents        Agent tool calls
  totals.byProject owner prompts per project
  totals.skills    loads per skill, by the agent or as a slash command; a session lists each name once

The digest quotes private work, so it goes only to --out (mode 0600). Stdout gets one summary line.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
SETTINGS = Path(__file__).resolve().parent.parent / "profile/settings.json"
REPLY_TAIL = 400
MAX_PATHS = 50

NOISE_SLUG = re.compile(r"t3code-claude-title|scratchpad|^-(private-)?(tmp|var-folders)-")
# User records that a program wrote: Claude Code's own, then T3's for other agents, scheduled tasks and watched pull requests.
MACHINE_TEXT = re.compile(
    r"<task-notification|<local-command-|<bash-|\[Request interrupted by user"
    r"|\[T3 Code: |Delegated task node:|\[User attached one or more files without additional text"
    r"|(Update on pull|Pull) request #\d+ .*T3 Code (is watching|stopped watching)|Continue where you left off\. Your last turn was cut short"
)
ADDED = re.compile(
    r"<system-reminder>.*?</system-reminder>|<t3_context\b.*?</t3_context>|<assistant_citations>.*?</assistant_citations>"
    r'|^\[Attached (?:image|file) ".*?" is saved at: .*?\]$',
    re.S | re.M,
)
COMMAND = re.compile(r"<command-name>(.*?)</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*)</command-args>", re.S)


def parse_time(text):
    time = datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", text))
    return time if time.tzinfo else time.astimezone()


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


def user_text(record):
    if record.get("isMeta") or record.get("isCompactSummary"):
        return None
    if record["type"] == "attachment":
        # A message sent while the agent was working has no user record, only this.
        queued = record["attachment"]
        return text_of(queued["prompt"]) if queued.get("type") == "queued_command" and queued.get("commandMode") == "prompt" else None
    if record["type"] != "user" or (record.get("origin") or {}).get("kind") == "task-notification":
        return None
    content = record["message"]["content"]
    if not isinstance(content, str) and any(b.get("type") == "tool_result" for b in content):
        return None
    return text_of(content)


def owner_prompt(text):
    text = text.strip()
    if text.startswith("Context handoff ("):
        text = text.rpartition("\nUser message:\n")[2]
    skill = None
    command = COMMAND.search(text) if text.startswith("<command-") else None
    if command:
        args = COMMAND_ARGS.search(text)
        # Claude Code writes the message tag first for a skill, and the name tag first for a built-in such as /compact.
        if text.startswith("<command-message>"):
            skill = command.group(1).lstrip("/")
        text = f"{command.group(1)} {args.group(1) if args else ''}"
    text = ADDED.sub("", text).strip()
    return ("" if MACHINE_TEXT.match(text) else text), skill


def cut(text, limit):
    return text if len(text) <= limit else f"{text[:limit]} [cut, {len(text) - limit} more characters]"


def place(cwd):
    try:
        name, thread = Path(cwd).relative_to(HOME / ".t3/worktrees").parts[:2]
    except ValueError:
        return {"project": cwd}
    worktree = HOME / ".t3/worktrees" / name / thread
    try:
        link = re.match(r"gitdir: (.+)/\.git/worktrees/", (worktree / ".git").read_text())
    except OSError:
        link = None
    return {"project": str(worktree), **({"repository": link.group(1)} if link else {})}


def records(path):
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                yield json.loads(line)
            except ValueError:
                continue  # A live session's last line can be half written.


def read_session(path, since, until, max_chars, known):
    cwd, entrypoint, times, models, prompts, loads, reply = None, None, [], set(), [], [], ""
    turns, tool_calls, count = set(), {}, collections.Counter()
    for record in records(path):
        cwd = cwd or record.get("cwd")
        entrypoint = entrypoint or record.get("entrypoint")
        # T3 names its own threads, so a generated title there means an agent ran `claude -p`: a trigger test in a real checkout.
        if entrypoint == "t3-code" and record["type"] == "ai-title":
            return None
        # A forked session starts with a copy of its source, which is counted there.
        if not record.get("timestamp") or record.get("isSidechain") or (record.get("forkedFrom") or {}).get("sessionId") in known:
            continue
        time = parse_time(record["timestamp"])
        if not since <= time < until:
            continue
        times.append((time, record["timestamp"]))
        if record["type"] == "assistant":
            message = record["message"]
            if message["model"] != "<synthetic>":
                models.add(message["model"])
                turns.add(message["id"])
            tool_calls.update((b["id"], b) for b in message["content"] if b.get("type") == "tool_use")
            loads += [b["input"]["skill"] for b in message["content"] if b.get("name") == "Skill" and b["input"].get("skill")]
            reply = text_of(message["content"]).strip() or reply
        elif record["type"] == "system":
            count["compactions"] += record.get("subtype") == "compact_boundary"
        elif record["type"] in ("user", "attachment"):
            text = user_text(record)
            if text is None:
                continue
            count["interrupts"] += text.startswith("[Request interrupted by user")
            prompt, skill = owner_prompt(text)
            if prompt:
                prompts.append({"at": record["timestamp"], "text": cut(prompt, max_chars)})
            if skill:
                loads.append(skill)
    if not prompts:
        return None
    return {
        "profile": path.parents[2].name.lstrip("."),
        **place(cwd),
        "sessionId": path.stem,
        "startedAt": min(times)[1],
        "endedAt": max(times)[1],
        "models": sorted(models),
        "prompts": prompts,
        "skills": list(dict.fromkeys(loads)),
        "counters": {
            "ownerPrompts": len(prompts),
            "assistantTurns": len(turns),
            "toolCalls": len(tool_calls),
            "subagents": sum(b["name"] in ("Agent", "Task") for b in tool_calls.values()),
            "compactions": count["compactions"],
            "interrupts": count["interrupts"],
        },
        "lastReplyTail": reply[-REPLY_TAIL:],
    }, loads


def ranked(counter):
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))


def digest_sessions(profiles, since, until, max_chars):
    paths = [p for profile in profiles for p in sorted(profile.glob("projects/*/*.jsonl")) if not NOISE_SLUG.search(p.parent.name)]
    known = {p.stem for p in paths}
    found = [
        read_session(p, since, until, max_chars, known - {p.stem}) for p in paths if p.stat().st_mtime >= since.timestamp()
    ]
    found = sorted(filter(None, found), key=lambda pair: (pair[0]["startedAt"], pair[0]["sessionId"]))
    sessions = [session for session, _ in found]
    projects, skills = collections.Counter(), collections.Counter()
    for session, loads in found:
        projects[session["project"]] += len(session["prompts"])
        skills.update(loads)
    totals = {
        "sessions": len(sessions),
        "ownerPrompts": sum(projects.values()),
        "byProject": ranked(projects),
        "skills": ranked(skills),
    }
    return sessions, totals


def github_repos():
    repos = {}
    for name, marketplace in json.loads(SETTINGS.read_text())["extraKnownMarketplaces"].items():
        source = marketplace["source"]
        url = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?/?$", source.get("url", ""))
        if source.get("repo") or url:
            repos[name] = source.get("repo") or url.group(1)
    return repos


def compare(repo, sha):
    if not sha:
        return None, "no installed commit recorded"
    try:
        out = subprocess.run(["gh", "api", f"repos/{repo}/compare/{sha}...HEAD"], capture_output=True, text=True, timeout=60)
        if out.returncode:
            return None, (out.stderr.strip() or f"gh exited {out.returncode}")[:300]
        return json.loads(out.stdout), None
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        return None, f"gh failed: {error}"[:300]


def installed_plugins(profiles):
    entries = {}
    for profile in profiles:
        path = profile / "plugins/installed_plugins.json"
        if not path.is_file():
            continue
        for plugin, installs in json.loads(path.read_text())["plugins"].items():
            for install in installs:
                sha = install.get("gitCommitSha")
                # An update keeps the first installedAt, so lastUpdated dates the installed commit.
                date = install.get("lastUpdated") or install["installedAt"]
                folder = (install.get("entryDeclarations") or {}).get("relativeSource") or "./"
                new = {"plugin": plugin, "profiles": [], "installedSha": sha, "installedAt": date, "folder": folder}
                entry = entries.setdefault((plugin, sha or ""), new)
                entry["installedAt"] = min(entry["installedAt"], date)
                if profile.name.lstrip(".") not in entry["profiles"]:
                    entry["profiles"].append(profile.name.lstrip("."))
    return [entries[key] for key in sorted(entries)]


def digest_plugins(profiles):
    repos = github_repos()
    entries = installed_plugins(profiles)

    def add_upstream(entry):
        folder = entry.pop("folder")[2:]
        entry.update(upstreamSha=None, behind=None, changedPaths=[])
        repo = repos.get(entry["plugin"].rpartition("@")[2])
        if not repo:
            return
        result, error = compare(repo, entry["installedSha"])
        if error:
            entry["error"] = error
            return
        commits, files = result["commits"], [f["filename"] for f in result.get("files", [])]
        name = entry["plugin"].partition("@")[0]
        files.sort(key=lambda f: (name not in f.split("/") and not (folder and f.startswith(folder + "/")), not f.endswith("/SKILL.md"), f))
        entry["upstreamSha"] = commits[-1]["sha"] if commits else result["merge_base_commit"]["sha"]
        entry["behind"] = result["ahead_by"] > 0
        entry["changedPaths"] = files[:MAX_PATHS]
        if len(files) > MAX_PATHS:
            entry["changedPathsCut"] = True

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(add_upstream, entries))
    return entries


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since", required=True, type=parse_time, metavar="ISO")
    parser.add_argument("--until", type=parse_time, metavar="ISO", default=datetime.now(timezone.utc))
    parser.add_argument("--out", required=True, type=Path, metavar="FILE")
    parser.add_argument("--profile", action="append", type=Path, metavar="DIR", help="a Claude config dir; repeat for more")
    parser.add_argument("--max-prompt-chars", type=int, default=600, metavar="N")
    parser.add_argument("--plugins", action="store_true", help="compare each installed plugin with its repository, through gh")
    args = parser.parse_args()
    profiles = [p.expanduser().resolve() for p in args.profile or [HOME / ".claude", *sorted(HOME.glob(".claude-*"))]]
    for profile in args.profile or []:
        if not (profile.expanduser() / "projects").is_dir():
            parser.error(f"{profile} has no projects folder")
    if args.since >= args.until:
        parser.error("--since must be before --until")

    window = {"since": args.since.isoformat(), "until": args.until.isoformat()}
    sessions, totals = digest_sessions(profiles, args.since, args.until, args.max_prompt_chars)
    digest = {**window, "sessions": sessions, "totals": totals}
    if args.plugins:
        digest["plugins"] = digest_plugins(profiles)
    data = (json.dumps(digest, ensure_ascii=False, indent=1) + "\n").encode("utf-8", "replace")
    out = args.out.expanduser().absolute()
    write_atomic(out, data)
    print(json.dumps({"out": str(out), **window, "sessions": len(sessions), "prompts": totals["ownerPrompts"], "bytes": len(data)}))


if __name__ == "__main__":
    sys.exit(main())
