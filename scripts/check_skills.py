#!/usr/bin/env python3
"""Validate every skill: plugins/<plugin>/skills/<name>/ and project-skills/<name>/.

The frontmatter name matches the folder and no two skills share one, the description
is present, every references/ path mentioned exists, and no file names an install path
such as ~/.claude/skills/. A plugin skill has no `project:` key; a project skill has one
that projects.txt lists. Every folder in plugins/ has a plugin.json named after it and
an entry in .claude-plugin/marketplace.json. Also checks that the shared profile/*.json
files parse."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = {".md", ".py", ".sh", ".mjs", ".js", ".yml", ".html", ".css", ".json"}
errors = []
projects = {
    line.split()[0]
    for line in (ROOT / "projects.txt").read_text().splitlines()
    if line.strip() and not line.startswith("#")
}
skills = sorted(ROOT.glob("plugins/*/skills/*/SKILL.md")) + sorted(ROOT.glob("project-skills/*/SKILL.md"))
if not skills:
    errors.append("no skills found")
for stray in sorted(set(ROOT.rglob("SKILL.md")) - set(skills)):
    errors.append(f"{stray.relative_to(ROOT)}: a skill lives in plugins/<plugin>/skills/<name>/ or project-skills/<name>/")
names = [skill.parent.name for skill in skills]
for name in sorted({n for n in names if names.count(n) > 1}):
    errors.append(f"{name}: two skills have this name; a skill is linked and called by its bare name")
for skill in skills:
    folder = skill.parent
    in_plugin = folder.parent.name == "skills"
    text = skill.read_text()
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{folder.name}: missing frontmatter")
        continue
    front = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
    front = {k.strip(): v.strip() for k, v in front.items()}
    if front.get("name") != folder.name:
        errors.append(f"{folder.name}: name is {front.get('name')!r}, want {folder.name!r}")
    if not front.get("description"):
        errors.append(f"{folder.name}: empty description")
    project = front.get("project")
    if in_plugin and project:
        errors.append(f"{folder.name}: a skill with `project:` belongs in project-skills/, outside every plugin")
    elif not in_plugin and project not in projects:
        errors.append(f"{folder.name}: project {project!r} is not listed in projects.txt")
    # "../<skill>/references/x" is a file of the skill beside this one.
    for ref in set(re.findall(r"(?:\.\./[\w-]+/)?references/[\w./-]+", text)):
        if not (folder / ref).exists():
            errors.append(f"{folder.name}: {ref} does not exist")
    for ref in (folder / "references").glob("[!._]*") if (folder / "references").is_dir() else []:
        if f"references/{ref.name}" not in text:
            errors.append(f"{folder.name}: references/{ref.name} is never pointed at")
    for path in sorted(folder.rglob("*")):
        if path.suffix in TEXT and ".claude/skills/" in path.read_text():
            errors.append(f"{path.relative_to(ROOT)}: names an install path; write <skill-dir> or resolve from the script's own folder")

# Every plugin folder has a manifest named after it, and the marketplace lists it by that path.
try:
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    listed = {p.get("name"): p.get("source") for p in market.get("plugins", [])}
except (FileNotFoundError, json.JSONDecodeError) as e:
    errors.append(f".claude-plugin/marketplace.json: {e}")
    listed = {}
for folder in sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir()):
    try:
        name = json.loads((folder / ".claude-plugin/plugin.json").read_text()).get("name")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        errors.append(f"plugins/{folder.name}/.claude-plugin/plugin.json: {e}")
        continue
    if name != folder.name:
        errors.append(f"plugins/{folder.name}: plugin.json names it {name!r}")
    if listed.get(folder.name) != f"./plugins/{folder.name}":
        errors.append(f"plugins/{folder.name}: marketplace.json does not list it with source ./plugins/{folder.name}")
for name in sorted(set(listed) - {p.name for p in (ROOT / "plugins").iterdir()}):
    errors.append(f".claude-plugin/marketplace.json: plugin {name!r} has no folder in plugins/")

for config in sorted(ROOT.glob("profile/*.json")):
    try:
        json.loads(config.read_text())
    except json.JSONDecodeError as e:
        errors.append(f"profile/{config.name}: {e}")

for e in errors:
    print(e)
print(f"{len(skills)} skills, {len(errors)} errors")
sys.exit(1 if errors else 0)
