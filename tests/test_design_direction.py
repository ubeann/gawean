import json
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

DRIFT = skill("design-direction", "references", "drift.py")

# CSS Color 4 reference points: red is oklch(62.8% 0.2577 29.23) and oklab(0.628 0.2249 0.1258).
RED_OKLCH = "oklch(62.8% 0.2577 29.23)"
RED_OKLAB = "oklab(0.628 0.2249 0.1258)"


class OklchTest(unittest.TestCase):
    def drift(self, token, *screen_colours):
        """Run drift.py on one colour token and a screen whose text uses screen_colours."""
        with tempfile.TemporaryDirectory() as tmp:
            design = Path(tmp, "DESIGN.md")
            design.write_text(f'---\ncolors:\n  accent: "{token}"\n---\n')
            screen = Path(tmp, "screen.json")
            screen.write_text(json.dumps({
                "url": "page", "viewport": {"w": 500, "h": 800},
                "type": {"sizes": [], "weights": [], "families": []}, "spacing": [],
                "colour": {"text": [{"value": c, "count": 1, "samples": ["Hi"]} for c in screen_colours],
                           "background": [], "border": [], "areaShare": []},
                "radius": [], "shadow": [],
            }))
            return run(DRIFT, design, screen, "--platform", "web")

    def test_an_oklch_colour_equal_to_an_oklch_token_is_on_the_palette(self):
        r = self.drift("oklch(60% 0.25 350)", "oklch(0.6 0.25 350)")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("| Colours off the palette | 0 | 0 | ok |", r.stdout)
        self.assertNotIn("compares it as text only", r.stdout)

    def test_an_oklch_token_matches_the_same_colour_written_as_rgb(self):
        r = self.drift(RED_OKLCH, "rgb(255, 0, 0)", "#ff0000")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_oklab_colour_matches_the_same_colour_written_as_hex(self):
        r = self.drift("#ff0000", RED_OKLAB)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_different_colour_is_still_off_the_palette(self):
        r = self.drift(RED_OKLCH, "rgb(0, 0, 255)")
        self.assertEqual(r.returncode, 1)
        self.assertIn("| Colours off the palette | 0 | 1 | over |", r.stdout)
        self.assertIn("nearest token accent", r.stdout)


if __name__ == "__main__":
    unittest.main()
