#!/usr/bin/env python3
"""Give every skill script that imports Pillow or numpy inline script metadata with the pins in
tests/requirements.txt, and point its missing-package message at uv run. Safe to run twice."""
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pins = dict(line.split("==") for line in (root / "tests/requirements.txt").read_text().split())
for path in sorted([*root.glob("plugins/*/skills/*/references/*.py"), *root.glob("project-skills/*/references/*.py")]):
    text = path.read_text()
    beside = [text] + [p.read_text() for p in path.parent.glob("*.py")
                       if re.search(rf"^\s*(?:import|from) {p.stem}\b", text, re.M)]
    deps = [name for name, mod in (("pillow", "PIL"), ("numpy", "numpy"))
            if any(re.search(rf"^\s*(?:import|from) {mod}\b", t, re.M) for t in beside)]
    if not deps:
        continue
    block = "\n".join([
        "# /// script",
        f'# requires-python = ">={"3.12" if "numpy" in deps else "3.11"}"',
        "# dependencies = [" + ", ".join(f'"{d}=={pins[d]}"' for d in deps) + "]",
        "# ///",
    ]) + "\n"
    text = re.sub(r"# /// script\n(?:#.*\n)*?# ///\n", "", text)
    first, rest = text.split("\n", 1)
    assert first.startswith("#!"), path
    text = first + "\n" + block + rest
    text = text.replace('"needs Pillow: python3 -m pip install pillow"',
                        '"needs Pillow: run this with `uv run`, or python3 -m pip install pillow"')
    text = text.replace('"needs Pillow and numpy: python3 -m pip install pillow numpy"',
                        '"needs Pillow and numpy: run this with `uv run`, or python3 -m pip install pillow numpy"')
    path.write_text(text)
    print(path.relative_to(root), deps)
