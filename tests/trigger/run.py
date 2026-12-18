#!/usr/bin/env python3
"""Which skill does a first message load? One headless Claude Code session per case, with the two
plugins of this repo and nothing else of the user's, the Skill tool only, and one turn.

  python3 tests/trigger/run.py [--runs 1] [--jobs 4] [--out results.jsonl]

cases.json holds two kinds of case per skill: `fire` (the skill should load) and `miss` (a
neighbouring request, named in `neighbour`, that it should leave alone). The run costs money
(56 sessions were about 4 USD in December 2026), so it is not part of `mise run check`: run it
after changing a description.

What it does not show: a skill firing in the middle of a task, and how a skill fares beside the
other skills a user has installed.
"""
import argparse
import collections
import concurrent.futures
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PLUGINS = [arg for plugin in sorted((ROOT / "plugins").iterdir()) for arg in ("--plugin-dir", str(plugin))]


def first_skill(prompt, cwd):
    """The bare name of the first skill the session loads, None if it loads none, and its cost."""
    cmd = ["claude", "-p", prompt, "--strict-mcp-config", "--settings", '{"disableAllHooks":true}',
           "--setting-sources", "project", *PLUGINS, "--tools", "Skill", "--max-turns", "1",
           "--output-format", "stream-json", "--verbose"]
    out = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300).stdout
    fired, cost, started = None, 0.0, False
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            started = True
        elif event.get("type") == "assistant" and fired is None:
            calls = [c for c in event["message"]["content"] if c["type"] == "tool_use" and c["name"] == "Skill"]
            if calls:
                fired = calls[0]["input"].get("skill", "").split(":")[-1]
        elif event.get("type") == "result":
            cost = event.get("total_cost_usd") or 0.0
    if not started:
        raise RuntimeError(f"no session started for {prompt[:40]!r}")
    return fired, cost


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", help="also write one JSON line per session")
    a = ap.parse_args()
    cases = json.loads((Path(__file__).parent / "cases.json").read_text())
    with tempfile.TemporaryDirectory() as cwd, concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = [(i, pool.submit(first_skill, c["prompt"], cwd)) for i, c in enumerate(cases) for _ in range(a.runs)]
        results = [(i, *job.result()) for i, job in jobs]
    if a.out:
        Path(a.out).write_text("".join(json.dumps({**cases[i], "fired": fired, "cost": cost}) + "\n"
                                       for i, fired, cost in results))
    passed = collections.Counter()
    total = collections.Counter()
    for i, fired, _ in results:
        case = cases[i]
        ok = (fired == case["skill"]) if case["kind"] == "fire" else (fired != case["skill"])
        total[case["kind"]] += 1
        passed[case["kind"]] += ok
        if not ok:
            print(f"FAIL {case['skill']} {case['kind']}: loaded {fired or 'no skill'} | {case['prompt'][:90]}")
    print(f"should fire: {passed['fire']}/{total['fire']}   near miss held: {passed['miss']}/{total['miss']}   "
          f"cost: {sum(cost for _, _, cost in results):.2f} USD")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
