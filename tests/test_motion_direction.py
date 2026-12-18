import json
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

INVENTORY = skill("motion-direction", "references", "motion_inventory.py")


class InventoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name, "src")
        self.src.mkdir()
        self.out = Path(tmp.name, "inventory.json")

    def inventory(self, name, code):
        """Inventory one source file; returns the JSON rows."""
        Path(self.src, name).write_text(code)
        r = run(INVENTORY, self.src, "--json", self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(self.out.read_text())

    def durations(self, rows):
        return sorted(d["ms"] for d in rows["durations"])

    def easings(self, rows):
        return sorted(e["value"] for e in rows["easings"])

    def test_gsap_durations_are_seconds(self):
        rows = self.inventory("a.js", "import { gsap } from 'gsap';\n"
                                      "gsap.to('.a', { x: 100, duration: 0.5, ease: 'power2.out' });\n"
                                      "gsap.to('.b', { duration: 2 });\n")
        self.assertEqual(self.durations(rows), [500, 2000])
        self.assertEqual(self.easings(rows), ["power2.out"])

    def test_motion_durations_are_seconds(self):
        rows = self.inventory("b.js", "import { animate } from 'motion';\n"
                                      "animate('.a', { opacity: 1 }, { duration: 0.3, delay: 0.1 });\n")
        self.assertEqual(self.durations(rows), [100, 300])

    def test_web_animations_durations_stay_milliseconds(self):
        rows = self.inventory("c.js", "el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, easing: 'ease-out' });\n")
        self.assertEqual(self.durations(rows), [300])
        self.assertEqual(self.easings(rows), ["ease-out"])

    def test_svelte_transition_directive_durations_are_read(self):
        rows = self.inventory("T.svelte", '<script>import { fly, fade } from "svelte/transition";</script>\n'
                                          "<div transition:fly={{ duration: 300 }}>x</div>\n"
                                          "<p in:fade={{ duration: 450 }}>y</p>\n")
        self.assertEqual(self.durations(rows), [300, 450])

    def test_css_transition_in_a_svelte_style_block_is_still_read(self):
        rows = self.inventory("S.svelte", "<style>\n  .a {\n    transition: opacity 200ms ease-out,\n"
                                          "      transform 300ms ease-out;\n  }\n</style>\n")
        self.assertEqual(self.durations(rows), [200, 300])

    def test_a_missing_source_path_fails_with_a_reason(self):
        missing = self.src / "nope"
        r = run(INVENTORY, missing)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn(str(missing), r.stderr)


if __name__ == "__main__":
    unittest.main()
