import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from helpers import run, skill

SHEET = skill("art-critique", "references/critique_sheet.py")


class CropsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_a_crop_never_runs_past_the_image(self):
        banner = self.tmp / "banner.png"
        Image.new("RGB", (1280, 640), (200, 30, 30)).save(banner)
        r = run(SHEET, "crops", banner, "--out", self.tmp / "crops")
        self.assertEqual(r.returncode, 0, r.stderr)
        crops = sorted((self.tmp / "crops").glob("banner-r*c*.png"))
        self.assertTrue(crops)
        for f in crops:
            with Image.open(f) as im:
                self.assertEqual(im.height, 640, f.name)
                self.assertLessEqual(im.width, 768, f.name)
                self.assertEqual(im.convert("RGB").getcolors(), [(im.width * im.height, (200, 30, 30))], f.name)


class TallyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.pairs = self.tmp / "pairs.json"
        self.pairs.write_text(json.dumps({"pair-01-ab": ["x.png", "y.png"], "pair-01-ba": ["y.png", "x.png"]}))

    def tally(self, votes):
        f = self.tmp / "votes.json"
        f.write_text(json.dumps(votes))
        return run(SHEET, "tally", f, "--pairs", self.pairs)

    def test_agreeing_votes_give_the_win(self):
        r = self.tally({"pair-01-ab": 1, "pair-01-ba": 2})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("| 1 | x.png | 1 |", r.stdout)

    def test_a_vote_that_is_not_0_1_or_2_is_refused(self):
        for bad in ("1", 3, True, None):
            with self.subTest(vote=bad):
                r = self.tally({"pair-01-ab": bad, "pair-01-ba": 2})
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("pair-01-ab", r.stderr)
                self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
                self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
