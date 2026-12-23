#!/usr/bin/env python3
"""Sync the shared Claude Code setup in this repo into every Claude profile.

A profile is a Claude config dir: ~/.claude (the default) and every ~/.claude-*
dir, which T3 Code launches through CLAUDE_CONFIG_DIR. Each run first writes this
machine's T3 Code aliases, then does these steps in every profile:

  t3        add the aliases ~/.config/skills/machine.json picks from profile/t3-aliases.json
            to T3 Code, and create their profile dirs; write the MCP servers in
            profile/t3-mcp.json into T3 Code's gateway; copy the workflows in
            profile/t3-workflows/ into T3 Code's workflows folder (once per machine, not per profile)
  plugins  add the marketplaces in profile/settings.json, install its enabled plugins,
            uninstall plugins and remove marketplaces the repo dropped
  mcp       add the servers in profile/mcp.json at user scope (`${VAR}` reads the env)
  settings  merge profile/settings.json into <profile>/settings.json
  skills    symlink the skills in plugins/*/skills/ and those in profile/skill-sources.txt
            into <profile>/skills, and each skill in project-skills/ into the checkout
            projects.txt names. A plugin of this repo that profile/settings.json enables
            (studio@gawean) is installed by the plugins step, so its skills are not linked
  files     symlink everything under profile/home/ into the same path in <profile>
  tiers     write the model rules scripts/model_tiers.py renders from profile/model-tiers.json
            and this machine's accounts into <profile>/rules

What a run adds is recorded in <profile>/.skills-sync.json, so removing an entry
from the repo removes it from every profile on the next run. Anything a profile
has that the repo does not (a plugin installed with /plugin, its theme) is left
alone. Sources come from the main checkout, never a linked worktree, so links
survive the worktree being deleted.

  python3 scripts/sync_profiles.py              # every profile
  python3 scripts/sync_profiles.py --current    # the profile running this (the SessionStart hook)
  python3 scripts/sync_profiles.py --only skills --dry-run
  python3 scripts/sync_profiles.py --drift      # what a profile has that the repo does not
"""
import argparse
import filecmp
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
DEFAULT_PROFILE = HOME / ".claude"
STATE_FILE = ".skills-sync.json"
STEPS = ["t3", "plugins", "mcp", "settings", "skills", "files", "tiers"]
BIN_LINK = HOME / ".local/bin/sync-claude-profiles"
# T3 Code's settings, and this machine's pick of aliases. The env vars exist for tests.
T3_SETTINGS = Path(os.environ.get("T3_SETTINGS") or HOME / ".t3/userdata/settings.json")
MACHINE_FILE = Path(os.environ.get("SKILLS_MACHINE_FILE") or HOME / ".config/skills/machine.json")
# T3 Code reads the same variable for its workflows folder.
T3_WORKFLOWS = Path(os.environ.get("T3CODE_WORKFLOWS") or T3_SETTINGS.parent.parent / "workflows")
TIER_RULES = {"model-tiers.md": "tiers", "pstack-models.md": "pstack"}
# model_tiers.py exits with this when the machine has no T3 Code or no model catalog yet.
TIERS_NOT_SET_UP = 3

args = None
warnings = 0


def say(profile, msg):
    if not args.quiet:
        print(f"{profile.name}: {msg}")


def warn(profile, msg):
    global warnings
    warnings += 1
    print(f"{profile.name if profile else 'sync'}: warning: {msg}", file=sys.stderr)


def main_checkout():
    """The main checkout of the repo this script is in, or None outside git.

    None matters: a copy of the repo outside git must never be mistaken for the
    main checkout, or it would point the machine-wide links at itself.
    """
    here = Path(os.path.realpath(__file__)).parent
    try:
        out = subprocess.run(
            ["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return Path(out).parent.resolve()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def discover_profiles():
    if os.environ.get("CLAUDE_PROFILES"):
        return [Path(p).expanduser() for p in os.environ["CLAUDE_PROFILES"].split(":") if p]
    found = [DEFAULT_PROFILE] if DEFAULT_PROFILE.is_dir() else []
    found += sorted(p for p in HOME.glob(".claude-*") if p.is_dir())
    return found


def current_profile():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or DEFAULT_PROFILE).expanduser()


def is_default(profile):
    return profile.resolve() == DEFAULT_PROFILE.resolve()


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def write_json(path, data):
    tmp = path.with_name(f".{path.name}.sync-tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)


def claude(profile, *cli):
    """Run the claude CLI against one profile. Returns True on success."""
    if args.dry_run:
        say(profile, "would run: claude " + " ".join(cli))
        return False
    env = dict(os.environ)
    if is_default(profile):
        env.pop("CLAUDE_CONFIG_DIR", None)
    else:
        env["CLAUDE_CONFIG_DIR"] = str(profile)
    binary = shutil.which("claude") or str(HOME / ".local/bin/claude")
    res = subprocess.run([binary, *cli], env=env, capture_output=True, text=True)
    if res.returncode != 0:
        warn(profile, f"claude {' '.join(cli)} failed: {(res.stderr or res.stdout).strip()[-300:]}")
        return False
    return True


# ---- plugins ---------------------------------------------------------------

def marketplace_arg(source):
    kind = source.get("source")
    return {"github": source.get("repo"), "git": source.get("url"),
            "url": source.get("url"), "directory": source.get("path")}.get(kind)


def sync_plugins(profile, repo, state):
    shared = read_json(repo / "profile/settings.json", {})
    plugins = shared.get("enabledPlugins", {})
    marketplaces = shared.get("extraKnownMarketplaces", {})
    installed = read_json(profile / "plugins/installed_plugins.json", {}).get("plugins", {})
    known = read_json(profile / "plugins/known_marketplaces.json", {})

    # Dropped from the repo: uninstall (a plugin set to false stays, disabled).
    for plugin in state.get("plugins", []):
        if plugin not in plugins and plugin in installed:
            if claude(profile, "plugin", "uninstall", plugin, "--scope", "user"):
                say(profile, f"uninstalled plugin {plugin}")
                installed.pop(plugin)
    for name in state.get("marketplaces", []):
        if name in marketplaces or name not in known:
            continue
        users = [p for p in installed if p.endswith("@" + name)]
        if users:
            warn(profile, f"marketplace {name}: kept, still used by {', '.join(users)}")
        elif claude(profile, "plugin", "marketplace", "remove", name):
            say(profile, f"removed marketplace {name}")
    state["plugins"] = sorted(plugins)
    state["marketplaces"] = sorted(marketplaces)

    for name, spec in marketplaces.items():
        if name in known:
            continue
        source = marketplace_arg(spec.get("source", {}))
        if not source:
            warn(profile, f"marketplace {name}: unsupported source {spec.get('source')}")
            continue
        if claude(profile, "plugin", "marketplace", "add", source):
            say(profile, f"added marketplace {name}")
    for plugin, enabled in plugins.items():
        if not enabled or any(e.get("scope") == "user" for e in installed.get(plugin, [])):
            continue
        if claude(profile, "plugin", "install", plugin, "--scope", "user"):
            say(profile, f"installed plugin {plugin}")


# ---- mcp -------------------------------------------------------------------

def expand_env(value, missing):
    if isinstance(value, str):
        def sub(m):
            if m.group(1) not in os.environ:
                missing.append(m.group(1))
                return m.group(0)
            return os.environ[m.group(1)]
        return re.sub(r"\$\{(\w+)\}", sub, value)
    if isinstance(value, dict):
        return {k: expand_env(v, missing) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_env(v, missing) for v in value]
    return value


def sync_mcp(profile, repo, state):
    wanted = read_json(repo / "profile/mcp.json", {}).get("mcpServers", {})
    config = HOME / ".claude.json" if is_default(profile) else profile / ".claude.json"
    current = read_json(config, {}).get("mcpServers", {})
    for name in state.get("mcp", []):
        if name not in wanted and name in current:
            if claude(profile, "mcp", "remove", "--scope", "user", name):
                say(profile, f"removed MCP server {name}")
    applied = []
    for name, spec in wanted.items():
        missing = []
        spec = expand_env(spec, missing)
        if missing:
            warn(profile, f"MCP server {name}: skipped, env not set: {', '.join(missing)}")
            if name in state.get("mcp", []):
                applied.append(name)  # keep managing it; don't prune for a missing env var
            continue
        applied.append(name)
        if current.get(name) == spec:
            continue
        if name in current:
            claude(profile, "mcp", "remove", "--scope", "user", name)
        if claude(profile, "mcp", "add-json", "--scope", "user", name, json.dumps(spec)):
            say(profile, f"{'updated' if name in current else 'added'} MCP server {name}")
    state["mcp"] = applied


# ---- settings --------------------------------------------------------------
# The shared file is flattened into entries: ("set", path, value) for a scalar,
# ("item", path, item) for each element of a list (so hook groups and permission
# rules are unioned with the profile's own). Entries applied last time but gone
# from the repo now are removed.

def flatten(node, path=()):
    for key, value in node.items():
        p = path + (key,)
        if isinstance(value, dict) and value:
            yield from flatten(value, p)
        elif isinstance(value, list):
            for item in value:
                yield ["item", list(p), item]
        else:
            yield ["set", list(p), value]


def entry_id(entry):
    kind, path, value = entry
    return json.dumps([kind, path] + ([value] if kind == "item" else []), sort_keys=True)


def walk(root, path, create):
    node = root
    for key in path:
        if key not in node:
            if not create:
                return None
            node[key] = {}
        node = node[key]
    return node


def prune_empty(root, path):
    for depth in range(len(path), 0, -1):
        parent = walk(root, path[: depth - 1], False)
        key = path[depth - 1]
        if parent is not None and parent.get(key) in ({}, []):
            del parent[key]


def sync_settings(profile, repo, state):
    entries = list(flatten(read_json(repo / "profile/settings.json", {})))
    path = profile / "settings.json"
    settings = read_json(path, {})
    before = json.dumps(settings, sort_keys=True)
    wanted_ids = {entry_id(e) for e in entries}
    for old in state.get("settings", []):
        if entry_id(old) in wanted_ids:
            continue
        kind, keys, value = old
        parent = walk(settings, keys[:-1], False)
        if parent is None:
            continue
        if kind == "set" and parent.get(keys[-1]) == value:
            del parent[keys[-1]]
        elif kind == "item" and isinstance(parent.get(keys[-1]), list) and value in parent[keys[-1]]:
            parent[keys[-1]].remove(value)
        prune_empty(settings, keys)
    for kind, keys, value in entries:
        parent = walk(settings, keys[:-1], True)
        if kind == "set":
            parent[keys[-1]] = value
        else:
            items = parent.setdefault(keys[-1], [])
            if value not in items:
                items.append(value)
    state["settings"] = entries
    if json.dumps(settings, sort_keys=True) != before:
        if not args.dry_run:
            write_json(path, settings)
        say(profile, f"{'would merge' if args.dry_run else 'merged'} shared settings.json")


# ---- symlinks --------------------------------------------------------------

def link(profile, repo, src, dst, label):
    """Point dst at src. Replaces a link of this repo's, a dead link or an identical copy.

    A link that works and leads outside repo belongs to another checkout or to the
    user, and a different file is the user's: both are left alone with a warning.
    """
    if dst.is_symlink():
        if os.readlink(dst) == str(src):
            return True
        target = os.path.realpath(dst)
        if os.path.exists(target) and not Path(target).is_relative_to(os.path.realpath(repo)):
            warn(profile, f"{dst} links to {os.readlink(dst)}, outside {repo}; left alone. "
                          f"Remove it to link {src}")
            return False
    elif dst.exists():
        if dst.is_dir() and src.is_dir():
            same = same_tree(dst, src)
        else:
            same = dst.is_file() and src.is_file() and dst.read_bytes() == src.read_bytes()
        if not same:
            warn(profile, f"{dst} exists and differs from {src}; left alone")
            return False
    if args.dry_run:
        say(profile, f"would link {label}")
        return True
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_dir() and not dst.is_symlink():
        shutil.rmtree(dst)  # an identical copy, checked above
    elif dst.is_symlink() or dst.exists():
        dst.unlink()
    dst.symlink_to(src)
    say(profile, f"linked {label}")
    return True


def same_tree(a, b):
    cmp = filecmp.dircmp(a, b, ignore=[".DS_Store"])
    if cmp.left_only or cmp.right_only or cmp.common_funny:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, cmp.common_files, shallow=False)
    return not mismatch and not errors and all(same_tree(a / d, b / d) for d in cmp.common_dirs)


def unlink_if_ours(profile, dst, repo, label):
    if dst.is_symlink() and os.readlink(dst).startswith(str(repo) + os.sep):
        if not args.dry_run:
            dst.unlink()
        say(profile, f"{'would remove' if args.dry_run else 'removed'} stale link {label}")


def skill_project(skill_md):
    m = re.match(r"---\n(.*?)\n---\n", skill_md.read_text(), re.S)
    found = re.search(r"^project:\s*(\S+)", m.group(1), re.M) if m else None
    return found.group(1) if found else None


def outside_skills(repo):
    """Skills from profile/skill-sources.txt: name -> folder, plus the excluded names.

    Each line is a glob for a folder of skills or a single skill folder; `!name`
    excludes a skill (one a plugin already provides). The first source wins.
    """
    found, excluded = {}, set()
    sources = repo / "profile/skill-sources.txt"
    lines = sources.read_text().splitlines() if sources.exists() else []
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if line.startswith("!"):
            excluded.add(line[1:])
            continue
        for match in sorted(glob.glob(os.path.expanduser(line))):
            folder = Path(match)
            skills = [folder] if (folder / "SKILL.md").is_file() else (
                sorted(c for c in folder.iterdir() if (c / "SKILL.md").is_file()) if folder.is_dir() else [])
            for skill in skills:
                found.setdefault(skill.name, skill.resolve())
    return found, excluded


def installed_plugins(repo):
    """This repo's plugins that profile/settings.json enables, as folder names under plugins/.

    Claude Code installs those from the marketplace, under <plugin>:<skill> names. Linking
    their skills as well would list every one of them twice.
    """
    market = read_json(repo / ".claude-plugin/marketplace.json", {}).get("name")
    enabled = read_json(repo / "profile/settings.json", {}).get("enabledPlugins", {})
    return {key.rsplit("@", 1)[0] for key, on in enabled.items() if on and key.endswith(f"@{market}")}


def wanted_skills(repo):
    """Skill name -> source folder for every skill to link, plus the excluded names."""
    installed = installed_plugins(repo)
    wanted = {p.parent.name: p.parent for p in repo.glob("plugins/*/skills/*/SKILL.md")
              if p.parents[2].name not in installed}
    outside, excluded = outside_skills(repo)
    for name, src in outside.items():
        if name not in excluded and src.parent != repo:
            wanted.setdefault(name, src)
    return wanted, excluded


def sync_skills(profile, repo, state):
    wanted, excluded = wanted_skills(repo)
    skills_dir = profile / "skills"
    managed = []
    for name, src in sorted(wanted.items()):
        dst = skills_dir / name
        if not dst.is_symlink() and dst.resolve() == src:
            continue  # the source lives in this profile; nothing to link
        if link(profile, repo, src, dst, f"skill {name}"):
            managed.append(name)
    if skills_dir.is_dir():
        for entry in skills_dir.iterdir():
            if entry.name in wanted:
                continue
            if entry.is_symlink() and (entry.name in excluded or entry.name in state.get("skills", [])):
                if not args.dry_run:
                    entry.unlink()
                say(profile, f"{'would remove' if args.dry_run else 'removed'} skill link {entry.name}")
            else:
                unlink_if_ours(profile, entry, repo, f"skill {entry.name}")
    state["skills"] = managed


def sync_project_skills(repo):
    projects = {}
    for line in (repo / "projects.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, checkout = line.split(None, 1)
            projects[name] = Path(checkout.strip()).expanduser()
    for skill_md in sorted(repo.glob("project-skills/*/SKILL.md")):
        project = skill_project(skill_md)
        checkout = projects.get(project)
        if not checkout or not checkout.is_dir():
            warn(None, f"{skill_md.parent.name}: project {project!r} has no checkout in projects.txt")
            continue
        name = skill_md.parent.name
        link(checkout, repo, skill_md.parent, checkout / ".claude/skills" / name, f"project skill {name}")


def sync_files(profile, repo, state):
    home = repo / "profile/home"
    wanted = sorted(str(p.relative_to(home)) for p in home.rglob("*") if p.is_file() and p.name != ".DS_Store")
    for rel in state.get("files", []):
        if rel not in wanted:
            unlink_if_ours(profile, profile / rel, repo, rel)
    state["files"] = [rel for rel in wanted if link(profile, repo, home / rel, profile / rel, rel)]


def text_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def write_owned(profile, dst, text, owned, key, label):
    current = dst.read_text() if dst.is_file() else None
    if current is not None and current != text and text_hash(current) != owned.get(key):
        warn(profile, f"{dst} was not written by this script, or was edited since; left alone. "
                      f"Remove it to get {label}")
        return False
    if current != text:
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=dst.parent, prefix=f".{dst.name}.")
            with os.fdopen(fd, "w") as out:
                out.write(text)
            os.replace(tmp, dst)
        tell(profile, f"{'would write' if args.dry_run else 'wrote'} {label}")
    if not args.dry_run:
        owned[key] = text_hash(text)
    return True


def remove_owned(profile, dst, owned, key, label):
    if dst.is_file() and text_hash(dst.read_text()) == owned.get(key):
        if not args.dry_run:
            dst.unlink()
        tell(profile, f"{'would remove' if args.dry_run else 'removed'} {label}")
    if not args.dry_run:
        owned.pop(key, None)


def tell(profile, msg):
    if profile:
        say(profile, msg)
    else:
        note(msg)


_tier_rules = {}


def tier_rules(repo):
    if repo not in _tier_rules:
        _tier_rules[repo] = render_tier_rules(repo)
    return _tier_rules[repo]


def has_tier_policy(repo):
    return (repo / "scripts/model_tiers.py").is_file() and (repo / "profile/model-tiers.json").is_file()


def render_tier_rules(repo):
    script = repo / "scripts/model_tiers.py"
    rules = {}
    for name, kind in TIER_RULES.items():
        try:
            res = subprocess.run([sys.executable, str(script), "render", kind], capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            warn(None, f"model_tiers.py render {kind} timed out; model rules left alone")
            return None
        if res.returncode == TIERS_NOT_SET_UP:
            note(f"model rules left alone: {res.stderr.strip().splitlines()[-1] if res.stderr.strip() else 'no model catalog'}")
            return None
        if res.returncode:
            warn(None, f"model_tiers.py render {kind} failed: {res.stderr.strip()[-200:]}")
            return None
        rules[name] = res.stdout
    return rules


def sync_tiers(profile, repo, state):
    owned = state.setdefault("generated", {})
    if not has_tier_policy(repo):
        for name in TIER_RULES:
            remove_owned(profile, profile / f"rules/{name}", owned, f"rules/{name}", f"rules/{name}")
        return
    rules = tier_rules(repo) if T3_SETTINGS.is_file() else None
    if rules is None:
        return
    for name, text in rules.items():
        write_owned(profile, profile / f"rules/{name}", text, owned, f"rules/{name}", f"rules/{name}")


# ---- t3 aliases ------------------------------------------------------------
# An alias is a T3 Code provider instance: one Claude profile dir, one account.
# profile/t3-aliases.json lists them all; the machine file says which this machine
# has, true for on and false for present but off, since accounts differ per
# machine. Only the fields the catalog names are written, so what T3 Code adds
# itself stays. An alias the machine drops is turned off, never deleted: threads
# keep its id. What the step wrote is recorded next to the machine file.

def merge_owned(node, wanted, before):
    """Set wanted's keys in node; delete keys set last time (before) that are gone now."""
    for key, value in wanted.items():
        if isinstance(value, dict):
            if not isinstance(node.get(key), dict):
                node[key] = {}
            merge_owned(node[key], value, before.get(key) if isinstance(before.get(key), dict) else {})
        else:
            node[key] = value
    for key, value in before.items():
        if key not in wanted and node.get(key) == value:
            del node[key]


def note(msg):
    if not args.quiet:
        print(f"t3: {msg}")


def sync_t3(repo):
    """Write this machine's aliases and the gateway's MCP servers into T3 Code.

    Returns the profile dirs it created.
    """
    if not T3_SETTINGS.is_file():
        return []  # T3 Code is not installed here
    state_path = MACHINE_FILE.parent / "t3-sync.json"
    state = read_json(state_path, {})
    settings = read_json(T3_SETTINGS, {})
    before = json.dumps(settings, sort_keys=True)
    created = sync_t3_aliases(repo, settings, state)
    sync_t3_mcp(repo, settings, state)
    sync_t3_workflows(repo, state)
    if json.dumps(settings, sort_keys=True) != before:
        if not args.dry_run:
            write_json(T3_SETTINGS, settings)  # T3 Code reloads it live
        note(f"{'would update' if args.dry_run else 'updated'} {T3_SETTINGS}")
    if not args.dry_run:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(state_path, state)
    return created


def sync_t3_aliases(repo, settings, state):
    machine = read_json(MACHINE_FILE, None)
    if machine is None:
        note(f"no {MACHINE_FILE}; aliases left alone (copy profile/t3-machine.example.json)")
        return []
    catalog = read_json(repo / "profile/t3-aliases.json", {}).get("aliases", {})
    owned = state.get("instances", {})
    instances = settings.setdefault("providerInstances", {})
    applied, created = {}, []

    for alias, on in machine.get("aliases", {}).items():
        spec = catalog.get(alias)
        if not spec:
            warn(None, f"t3: alias {alias!r} in {MACHINE_FILE} is not in profile/t3-aliases.json")
            continue
        iid = spec["id"]
        fields = {k: v for k, v in spec.items() if k not in ("id", "config")}
        fields["enabled"] = bool(on)
        if "config" in spec:
            fields["config"] = spec["config"]
        if iid not in instances:
            note(f"{'would add' if args.dry_run else 'added'} alias {fields.get('displayName', alias)}")
        merge_owned(instances.setdefault(iid, {}), fields, owned.get(iid, {}))
        applied[iid] = fields

        home = spec.get("config", {}).get("homePath")
        if home and not Path(home).expanduser().exists():
            folder = Path(home).expanduser()
            if not args.dry_run:
                folder.mkdir(parents=True)
                created.append(folder)
            note(f"{'would create' if args.dry_run else 'created'} {home}; sign in once with "
                 f"`CLAUDE_CONFIG_DIR={home} claude`, then /login")

    for iid in owned:
        if iid not in applied and instances.get(iid, {}).get("enabled"):
            instances[iid]["enabled"] = False
            note(f"{'would turn' if args.dry_run else 'turned'} off alias {instances[iid].get('displayName', iid)}")

    state["instances"] = applied
    return created


# The gateway's servers are the same on every machine, so they sync without the
# machine file. A server is written in T3 Code's own shape. A server the repo
# drops is removed only if it is still exactly what the last run wrote; one
# changed in T3 Code since is left alone. Sign-ins live outside settings.json.

def sync_t3_mcp(repo, settings, state):
    wanted = read_json(repo / "profile/t3-mcp.json", {}).get("mcpServers", {})
    owned = state.get("mcpServers", {})
    servers = settings.setdefault("mcpServers", {})
    for name, spec in wanted.items():
        if name not in servers:
            note(f"{'would add' if args.dry_run else 'added'} MCP server {name}")
        merge_owned(servers.setdefault(name, {}), spec, owned.get(name, {}))
    for name, spec in owned.items():
        if name not in wanted and servers.get(name) == spec:
            del servers[name]
            note(f"{'would remove' if args.dry_run else 'removed'} MCP server {name}")
    state["mcpServers"] = wanted


# A workflow is copied, not linked: T3 Code reloads a file when the file in its
# folder changes, and a pull that moves a link's target does not change the link.

def sync_t3_workflows(repo, state):
    src = repo / "profile/t3-workflows"
    wanted = {p.name: p.read_text() for p in sorted(src.glob("*.ts"))} if src.is_dir() else {}
    owned = state.setdefault("workflows", {})
    for name, text in wanted.items():
        write_owned(None, T3_WORKFLOWS / name, text, owned, name, f"workflow {name}")
    for name in [n for n in owned if n not in wanted]:
        remove_owned(None, T3_WORKFLOWS / name, owned, name, f"workflow {name}")


def report_t3_drift(repo):
    if not T3_SETTINGS.is_file():
        return
    ids = {spec["id"] for spec in read_json(repo / "profile/t3-aliases.json", {}).get("aliases", {}).values()}
    settings = read_json(T3_SETTINGS, {})
    for iid, inst in settings.get("providerInstances", {}).items():
        if inst.get("driver") == "claudeAgent" and iid not in ids:
            print(f"t3: only here: alias {inst.get('displayName', iid)} ({iid})")
    servers = read_json(repo / "profile/t3-mcp.json", {}).get("mcpServers", {})
    for name in settings.get("mcpServers", {}):
        if name not in servers:
            print(f"t3: only here: MCP server {name}")
    if T3_WORKFLOWS.is_dir():
        for path in sorted(T3_WORKFLOWS.glob("*.ts")):
            if not (repo / "profile/t3-workflows" / path.name).is_file():
                print(f"t3: only here: workflow {path.name}")


# ---- main ------------------------------------------------------------------

# ---- drift and pull --------------------------------------------------------

def report_drift(profile, repo):
    """Print what this profile has that the repo does not, so it can be promoted or removed."""
    shared = read_json(repo / "profile/settings.json", {})
    settings = read_json(profile / "settings.json", {})
    only = [f"plugin {p}" for p, on in settings.get("enabledPlugins", {}).items()
            if on and p not in shared.get("enabledPlugins", {})]
    config = HOME / ".claude.json" if is_default(profile) else profile / ".claude.json"
    servers = read_json(repo / "profile/mcp.json", {}).get("mcpServers", {})
    only += [f"MCP server {m}" for m in read_json(config, {}).get("mcpServers", {}) if m not in servers]
    wanted, _ = wanted_skills(repo)
    skills_dir = profile / "skills"
    if skills_dir.is_dir():
        only += [f"skill {e.name}" for e in sorted(skills_dir.iterdir())
                 if e.name not in wanted and (e / "SKILL.md").is_file()]
    only += [f"settings key {k}" for k in settings
             if k not in shared and k not in ("enabledPlugins", "extraKnownMarketplaces")]
    for item in only:
        print(f"{profile.name}: only here: {item}")


def pull(repo):
    """Fast-forward the main checkout so a merged PR reaches the profiles. Returns True if HEAD moved."""
    def git(*cli):
        return subprocess.run(["git", "-C", str(repo), *cli], capture_output=True, text=True, timeout=30)
    try:
        if git("branch", "--show-current").stdout.strip() != "main":
            return False
        if git("status", "--porcelain").stdout.strip():
            warn(None, f"{repo} has local changes; not pulling")
            return False
        before = git("rev-parse", "HEAD").stdout
        res = git("pull", "--ff-only", "-q")
        if res.returncode:
            warn(None, f"git pull failed: {res.stderr.strip()[-200:]}")
            return False
        return git("rev-parse", "HEAD").stdout != before
    except subprocess.TimeoutExpired:
        warn(None, "git pull timed out")
        return False


def main():
    global args
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--current", action="store_true", help="only the profile in CLAUDE_CONFIG_DIR (or ~/.claude)")
    parser.add_argument("--profile", action="append", type=Path, help="sync this profile dir (repeatable)")
    parser.add_argument("--only", action="append", choices=STEPS, help="run only this step (repeatable)")
    parser.add_argument("--repo", type=Path, help="source checkout (default: the main checkout)")
    parser.add_argument("--dry-run", action="store_true", help="print what would change")
    parser.add_argument("-q", "--quiet", action="store_true", help="print warnings only")
    parser.add_argument("--pull", action="store_true", help="fast-forward the main checkout first (clean, on main)")
    parser.add_argument("--drift", action="store_true", help="only report what profiles have that the repo does not")
    args = parser.parse_args()

    main_repo = main_checkout()
    if not (args.repo or main_repo):
        parser.error("this script is not in a git checkout; pass --repo")
    repo = (args.repo or main_repo).resolve()
    is_main = main_repo is not None and repo == main_repo
    steps = args.only or STEPS

    if args.pull and not args.dry_run and is_main and pull(repo):
        # The script itself may have changed: rerun the new one, without --pull.
        argv = [a for a in sys.argv[1:] if a != "--pull"]
        os.execv(sys.executable, [sys.executable, str(repo / "scripts/sync_profiles.py"), *argv])

    if args.drift:
        report_t3_drift(repo)
        for profile in args.profile or ([current_profile()] if args.current else discover_profiles()):
            report_drift(profile.expanduser(), repo)
        return 0

    # Aliases first: a profile dir they create is synced in this same run, so its
    # first session already has the shared hooks.
    created = sync_t3(repo) if "t3" in steps and not args.profile else []
    profiles = args.profile or ([current_profile(), *created] if args.current else discover_profiles())

    for profile in profiles:
        profile = profile.expanduser()
        if not profile.is_dir():
            warn(profile, "not a directory; skipped")
            continue
        state_path = profile / STATE_FILE
        state = read_json(state_path, {})
        for step in steps:
            if step != "t3":
                globals()[f"sync_{step}"](profile, repo, state)
        if not args.dry_run:
            write_json(state_path, state)

    # Project checkouts and the PATH entry are machine-wide, so only the main
    # checkout may point them at itself.
    if is_main:
        if "skills" in steps:
            sync_project_skills(repo)
        if not args.dry_run:
            link(Path("bin"), repo, repo / "scripts/sync_profiles.py", BIN_LINK, str(BIN_LINK))
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
