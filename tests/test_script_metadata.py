import json
import re
import unittest

from helpers import ROOT

PINS = dict(line.split("==") for line in (ROOT / "tests/requirements.txt").read_text().split())
IMPORTS = {"pillow": "PIL", "numpy": "numpy"}


class ScriptMetadataTest(unittest.TestCase):
    """`uv run <script>` must install what the script imports, at the versions the tests ran on."""

    def test_every_script_declares_the_packages_it_imports_at_the_tested_pins(self):
        checked = 0
        for path in sorted([*ROOT.glob("plugins/*/skills/*/references/*.py"), *ROOT.glob("project-skills/*/references/*.py")]):
            text = path.read_text()
            # what the script imports, and what a script beside it that it imports does
            read = [text] + [p.read_text() for p in path.parent.glob("*.py")
                             if re.search(rf"^\s*(?:import|from) {p.stem}\b", text, re.M)]
            needs = [f"{name}=={PINS[name]}" for name, module in IMPORTS.items()
                     if any(re.search(rf"^\s*(?:import|from) {module}\b", t, re.M) for t in read)]
            if not needs:
                continue
            checked += 1
            declared = re.search(r"^# /// script\n(?:#.*\n)*?# dependencies = (\[.*\])\n(?:#.*\n)*?# ///$", text, re.M)
            with self.subTest(script=str(path.relative_to(ROOT))):
                self.assertIsNotNone(declared, "no inline script metadata")
                self.assertEqual(json.loads(declared.group(1)), needs)
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
