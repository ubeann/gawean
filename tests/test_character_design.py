import tempfile
import unittest
from pathlib import Path

from PIL import Image

from helpers import run, skill

GALLERY = skill("character-design", "references/gallery.py")


class GalleryTest(unittest.TestCase):
    def test_the_first_round_creates_its_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            sketches = []
            for n, colour in enumerate(("red", "blue"), 1):
                sketches.append(tmp / f"sketch-{n}.png")
                Image.new("RGB", (300, 200), colour).save(sketches[-1])
            out = tmp / "art/mascot/rounds/anatomy.png"
            r = run(GALLERY, out, *sketches)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("numbered 1 to 2", r.stdout)
            with Image.open(out) as im:
                self.assertEqual(im.width, 2 * 480 + 3 * 20)


if __name__ == "__main__":
    unittest.main()
