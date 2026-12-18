#!/usr/bin/env python3
"""Validate every <name>/SKILL.md: frontmatter name matches the folder,
description is present, every references/ path mentioned exists, no file names
an install path such as ~/.claude/skills/, and a `project:` key names a project
listed in projects.txt. Also checks that the shared profile/*.json files parse."""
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
skills = sorted(p for p in ROOT.glob("*/SKILL.md"))
if not skills:
    errors.append("no skills found")
for skill in skills:
    folder = skill.parent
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
    if project and project not in projects:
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

for config in sorted(ROOT.glob("profile/*.json")):
    try:
        json.loads(config.read_text())
    except json.JSONDecodeError as e:
        errors.append(f"profile/{config.name}: {e}")

for e in errors:
    print(e)
print(f"{len(skills)} skills, {len(errors)} errors")
sys.exit(1 if errors else 0)
