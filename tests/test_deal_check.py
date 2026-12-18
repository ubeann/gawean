"""deal-check: cards.py turns run.json into the photo cards shown in chat."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

CARDS = skill("deal-check", "references", "cards.py")


def item(**over):
    x = {"store": "S", "brand": "B", "model": "M0", "colour": "Black", "url": "https://x/0",
         "price": 700000, "list_price": 1799000, "image": None, "verdict": "buy", "note": "n",
         "evidence": {"year": "2024", "stars": "4.6 (212)", "review": "not found",
                      "trend": "no history", "popularity": "Rank 3"}}
    x.update(over)
    return x


class Cards(unittest.TestCase):
    def cards(self, items):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "run.json")
            src.write_text(json.dumps({"date": "2026-12-18", "slug": "t", "noun": "shoes", "items": items}))
            out = run(CARDS, src, "--out", Path(tmp, "cards"))
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            return Path(tmp, "cards", "cards-1.html").read_text()

    def test_a_float_price_prints_as_whole_rupiah(self):
        # run.json is written by an agent, and 700000.0 is a price it writes.
        page = self.cards([item(price=700000.0, list_price=1799000.0)])
        self.assertEqual(re.findall(r'class="[pw]">(Rp [^<]*)<', page), ["Rp 700.000", "Rp 1.799.000"])


if __name__ == "__main__":
    unittest.main()
