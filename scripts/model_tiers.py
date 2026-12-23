#!/usr/bin/env python3
"""Say which model runs which role, from one policy file and what this machine can run today.

profile/model-tiers.json holds the policy: per role, an ordered list of (driver, model glob,
effort). A role takes the first preference that an enabled T3 Code account can run, on the
newest model the glob matches. A role nothing can fill is reported as unfilled.

  python3 scripts/model_tiers.py show [--json]       # the table now, with the quota left
  python3 scripts/model_tiers.py snapshot [--dry-run] [--json] < answer.json
  python3 scripts/model_tiers.py render tiers        # the rule every Claude session loads
  python3 scripts/model_tiers.py render pstack       # the model file pstack reads

`snapshot` reads the answer of T3 Code's `orchestrator_capabilities` tool, which only an agent
in a T3 Code thread can call, and saves the models as model-catalog.json beside the machine
file when they changed. `show` also asks `t3 usage limits` for the quota. `render` never does, so its output
changes only with the policy, the enabled accounts or the catalog.

Exit 3 means this machine has no T3 Code settings or no catalog yet; exit 2 is a mistake to fix.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

HOME = Path.home()
SCRIPT = Path(__file__).resolve()
T3_SETTINGS = Path(os.environ.get("T3_SETTINGS") or HOME / ".t3/userdata/settings.json")
MACHINE_FILE = Path(os.environ.get("SKILLS_MACHINE_FILE") or HOME / ".config/skills/machine.json")
POLICY = Path(os.environ.get("MODEL_TIERS_POLICY") or SCRIPT.parent.parent / "profile/model-tiers.json")
T3_BIN = Path(os.environ.get("T3_BIN") or HOME / ".t3/bin/t3")
CATALOG = MACHINE_FILE.parent / "model-catalog.json"

EFFORTS = ["low", "medium", "high", "xhigh", "max"]
EFFORT_OPTIONS = ["effort", "reasoningEffort", "thought_level"]


class Choice(NamedTuple):
    account: str
    driver: str
    model: str
    option: Optional[Tuple[str, str]]
    remaining: Optional[float] = None


MISTAKE, NOT_SET_UP = 2, 3


def fail(msg, code=MISTAKE):
    print(f"model_tiers: {msg}", file=sys.stderr)
    sys.exit(code)


def read_json(path, missing, code=MISTAKE):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        fail(missing, code)
    except ValueError as e:
        fail(f"{path} is not valid JSON: {e}")


def read_policy():
    policy = read_json(POLICY, f"no policy at {POLICY}")
    try:
        for role, spec in policy["roles"].items():
            for pref in spec["prefer"]:
                if len(pref) != 3 or pref[2] not in EFFORTS:
                    fail(f"{POLICY}: role {role!r}: {pref} is not [driver, model glob, effort], "
                         f"with effort one of {', '.join(EFFORTS)}")
        for line, roles in policy["pstack"].items():
            for role in roles:
                if role not in policy["roles"]:
                    fail(f"{POLICY}: pstack line {line!r} names {role!r}, which is not a role")
        float(policy["minRemainingPercent"])
        [(note["driver"], note["note"]) for note in policy["context"]]
    except (LookupError, TypeError, AttributeError, ValueError) as e:
        fail(f"{POLICY} does not have the shape of a policy ({type(e).__name__}: {e})")
    return policy


def enabled_instances():
    settings = read_json(T3_SETTINGS, f"no T3 Code settings at {T3_SETTINGS}", NOT_SET_UP)
    return {iid: inst for iid, inst in settings.get("providerInstances", {}).items() if inst.get("enabled")}


def read_accounts():
    return {iid: inst["driver"] for iid, inst in enabled_instances().items()}


def claude_dirs():
    """Which Claude config dir is which account. An alias need not be named after its dir."""
    homes = {iid: (inst.get("config") or {}).get("homePath") for iid, inst in enabled_instances().items() if inst["driver"] == "claudeAgent"}
    return "; ".join(f"`{home}` is `{iid}`" if home else f"unset is `{iid}`" for iid, home in sorted(homes.items()))


def read_catalog():
    return read_json(CATALOG, f"no model catalog at {CATALOG}. In a T3 Code thread, call the orchestrator_capabilities "
                              f"tool and pipe its JSON answer into: python3 {SCRIPT} snapshot", NOT_SET_UP)


def read_limits():
    """The reason printed is the error's type only, since T3's answer holds account emails."""
    try:
        out = subprocess.run([str(T3_BIN), "usage", "limits"], capture_output=True, text=True, timeout=30, check=True)
        return {
            account["id"].split(":", 1)[1]: {
                w["id"]: float(w["remainingPercent"])
                for w in (account.get("limits") or {}).get("windows", []) if w["kind"] == "weekly"
            }
            for account in json.loads(out.stdout)["accounts"]
        }
    except (OSError, subprocess.SubprocessError, ValueError, LookupError, TypeError) as e:
        print(f"model_tiers: no quota from `t3 usage limits` ({type(e).__name__}); resolved without it", file=sys.stderr)
        return {}


def version(model_id):
    """The version number in a model id. A release date after it (-20261101) is not part of it."""
    found = re.search(r"\d+(?:[.-]\d{1,3}(?!\d))*", model_id)
    return [int(n) for n in re.findall(r"\d+", found.group())] if found else []


def effort_option(options, wanted):
    for name in EFFORT_OPTIONS:
        offered = [e for e in EFFORTS if e in options.get(name, [])]
        if offered:
            within = [e for e in offered if EFFORTS.index(e) <= EFFORTS.index(wanted)]
            return name, within[-1] if within else offered[0]
    return None


def runnable(pref, accounts, catalog):
    driver, glob, effort = pref
    choices, skipped = [], []
    ids = sorted(iid for iid, d in accounts.items() if d == driver)
    if not ids:
        skipped.append(f"{driver}: no enabled account")
    for iid in ids:
        if iid not in catalog["instances"]:
            skipped.append(f"{iid}: not in the catalog, take a new snapshot")
            continue
        matches = [m for m in catalog["instances"][iid]["models"] if fnmatch.fnmatchcase(m["id"], glob)]
        if not matches:
            skipped.append(f"{iid}: no model matches {glob}")
            continue
        model = max(matches, key=lambda m: version(m["id"]))
        choices.append(Choice(iid, driver, model["id"], effort_option(model["options"], effort)))
    return choices, skipped


def governs(window, model_id):
    if window.startswith("seven_day_"):
        return window[len("seven_day_"):] in model_id
    if window.startswith("gemini-"):
        return model_id.startswith("gemini-")
    if window.startswith("3p-"):
        return not model_id.startswith("gemini-")
    return True


def resolve(prefs, accounts, catalog, limits, floor):
    skipped = []
    for pref in prefs:
        choices, missed = runnable(pref, accounts, catalog)
        skipped += missed
        usable = []
        for choice in choices:
            left = min((p for w, p in limits.get(choice.account, {}).items() if governs(w, choice.model)), default=None)
            if left is not None and left < floor:
                skipped.append(f"{choice.account}: {choice.model} has {left:g}% left")
            else:
                usable.append(choice._replace(remaining=left))
        if usable:
            return max(usable, key=lambda c: (version(c.model), -1 if c.remaining is None else c.remaining)), skipped
    return None, skipped


def show(as_json):
    policy, accounts, catalog = read_policy(), read_accounts(), read_catalog()
    limits, floor = read_limits(), policy["minRemainingPercent"]
    resolved = {role: resolve(spec["prefer"], accounts, catalog, limits, floor) for role, spec in policy["roles"].items()}
    if as_json:
        print(json.dumps({
            "roles": {role: {
                "instanceId": c.account, "driver": c.driver, "model": c.model,
                "options": [{"id": c.option[0], "value": c.option[1]}] if c.option else [],
                "remainingPercent": c.remaining,
            } for role, (c, _) in resolved.items() if c},
            "unfilled": [role for role, (c, _) in resolved.items() if not c],
        }, indent=2))
        return
    rows = [("role", "account", "model", "effort", "left", "skipped")]
    for role, (c, skipped) in resolved.items():
        if c:
            left = "?" if c.remaining is None else f"{c.remaining:g}%"
            cells = (c.account, c.model, c.option[1] if c.option else "-", left)
        else:
            cells = ("UNFILLED", "-", "-", "-")
        rows.append((role, *cells, "; ".join(skipped)))
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        print("  ".join([*(cell.ljust(width) for cell, width in zip(row, widths)), row[5]]).rstrip())
    print(f"\nModels as of {catalog['capturedAt'][:10]}. An account under {floor}% of its week is skipped.")


def models_in(instances):
    return {f"{iid}/{m['id']}": m["options"] for iid, inst in instances.items() for m in inst["models"]}


def choices(options):
    """Options with named levels. An on/off option is no choice a policy makes, and agents copy those unevenly."""
    named = {o["id"]: o.get("values", []) for o in options}
    return {name: values for name, values in named.items() if values and all(isinstance(v, str) for v in values)}


def snapshot(dry_run, as_json):
    try:
        instances = {
            p["providerInstanceId"]: {
                "driver": p["driverKind"],
                "models": [{"id": m["id"], "options": choices(m.get("options", []))} for m in p["models"]],
            }
            for p in json.load(sys.stdin)["providers"] if p["canRunChildTask"]
        }
    except (ValueError, LookupError, TypeError) as e:
        fail(f"stdin is not an orchestrator_capabilities answer ({type(e).__name__}: {e}); the catalog is unchanged")
    if not instances:
        fail("no instance in that answer can run a task; the catalog is unchanged")

    before = models_in(read_json(CATALOG, "")["instances"]) if CATALOG.exists() else {}
    after = models_in(instances)
    diff = {
        "added": sorted(after.keys() - before.keys()),
        "removed": sorted(before.keys() - after.keys()),
        "new options": sorted(m for m in after.keys() & before.keys() if after[m] != before[m]),
    }
    changed = before != after
    written = changed and not dry_run
    if written:
        captured = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        CATALOG.parent.mkdir(parents=True, exist_ok=True)
        tmp = CATALOG.with_name(f".{CATALOG.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"capturedAt": captured, "instances": instances}, indent=2) + "\n")
        os.replace(tmp, CATALOG)

    if as_json:
        print(json.dumps({"added": diff["added"], "removed": diff["removed"], "options": diff["new options"],
                          "changed": changed, "written": written}))
        return
    for word, models in diff.items():
        for model in models:
            print(f"{word}: {model}")
    if written:
        print(f"wrote {CATALOG}")
    else:
        print(f"{'dry run' if changed else 'no change'}, {CATALOG} not written")


TIERS = """\
# Model tiers

The model for each role on this machine, as of {date}. Generated by `model_tiers.py`. To change a role, edit `{policy}`.

Before you start a subagent or a thread, find its role and run the first choice. Each choice gives the account id, the model and \
the option to set.

{table}

## Running a choice

- When the choice lists your own account, use the native subagent tool. Set `model` to the family word in the model id (such as \
`opus`) and `effort` to the option's value. `$CLAUDE_CONFIG_DIR` tells you your account: {dirs}.
- When it lists only other accounts, call `delegate_task` with \
`target: {{"providerInstanceId": "<account id>", "model": "<model>", "options": {{"<option>": "<value>"}}}}`.
- pstack panel seats are roles in this table: {panels}. A seat written `inherit-parent` in `pstack-models.md` is on another \
provider, so start it with `delegate_task`.
- Before a long run or more than three agents, run `python3 {script} show` and follow its table over this one. It knows the quota \
left on each account.
- Fable runs only when the operator names it.
- If a delegate fails to start, say so and take the role's next choice.{unfilled}

## Context windows

{notes}
"""


def choice_cells(prefs, accounts, catalog):
    cells = []
    for pref in prefs:
        shared = {}
        for c in runnable(pref, accounts, catalog)[0]:
            shared.setdefault((c.model, c.option), []).append(f"`{c.account}`")
        for (model, option), ids in sorted(shared.items(), key=lambda item: version(item[0][0]), reverse=True):
            cells.append(f"{' or '.join(ids)}, `{model}`" + (f", `{option[0]}={option[1]}`" if option else ""))
    return cells


def render_tiers(policy, accounts, catalog):
    unfilled = ""
    table = ["| Role | Use it for | First choice | Fallbacks, in order |", "| --- | --- | --- | --- |"]
    for role, spec in policy["roles"].items():
        cells = choice_cells(spec["prefer"], accounts, catalog)
        if not cells:
            unfilled = "\n- No account here can run a role marked unfilled. Say so and leave it empty."
        first, *rest = cells or ["unfilled"]
        table.append(f"| {role} | {spec['use']} | {first} | {'; then '.join(rest) or 'none'} |")
    return TIERS.format(
        date=catalog["capturedAt"][:10], script=SCRIPT, dirs=claude_dirs(), policy=POLICY, table="\n".join(table), unfilled=unfilled,
        panels="; ".join(f"`{line}` is {', '.join(roles)}" for line, roles in policy["pstack"].items() if len(roles) > 1),
        notes="\n".join(f"- {c['note']}" for c in policy["context"] if c["driver"] in accounts.values()),
    )


def pstack_value(choice):
    """`<alias> <effort>` for a Claude account. pstack's subagent tool cannot start any other."""
    alias = re.search("opus|sonnet|haiku|fable", choice.model) if choice.driver == "claudeAgent" else None
    return f"{alias.group()} {choice.option[1]}" if alias and choice.option else "inherit-parent"


def render_pstack(policy, accounts, catalog):
    lines = ["# Generated by scripts/model_tiers.py from profile/model-tiers.json.", "# defaults: 3", "# budget: large (xhigh)"]
    for line, roles in policy["pstack"].items():
        seats = [resolve(policy["roles"][role]["prefer"], accounts, catalog, {}, 0)[0] for role in roles]
        # A line left out would fall back to pstack's own default models, which the policy did not list.
        lines.append(f"{line}: {', '.join(pstack_value(c) for c in seats if c) or 'inherit-parent'}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("show", help="the role table now, with the quota left")
    p.add_argument("--json", action="store_true", help="print JSON")
    p = commands.add_parser("snapshot", help="save the models in an orchestrator_capabilities answer read from stdin")
    p.add_argument("--dry-run", action="store_true", help="print what would change")
    p.add_argument("--json", action="store_true", help="print JSON")
    p = commands.add_parser("render", help="print a rule file")
    p.add_argument("file", choices=["tiers", "pstack"])
    args = parser.parse_args()

    if args.command == "show":
        show(args.json)
    elif args.command == "snapshot":
        snapshot(args.dry_run, args.json)
    else:
        render = {"tiers": render_tiers, "pstack": render_pstack}[args.file]
        print(render(read_policy(), read_accounts(), read_catalog()), end="")


if __name__ == "__main__":
    main()
