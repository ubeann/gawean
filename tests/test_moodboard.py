import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import run, skill

FETCH = skill("moodboard", "references", "fetch.py")


@unittest.skipUnless(shutil.which("curl"), "needs curl")
class FetchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.lib = self.tmp / "library"
        self.site = self.tmp / ("site-" + "x" * 70)  # every page URL is longer than an id
        self.site.mkdir()

    def page(self, name, head=""):
        p = self.site / name
        p.write_text(f"<html><head><title>{name}</title>{head}</head></html>\n")
        return p.as_uri()

    def fetch(self, *urls, path=None):
        env = {**os.environ, "MOODBOARD_DIR": str(self.lib)}
        if path:
            env["PATH"] = f"{path}{os.pathsep}{env['PATH']}"
        return run(FETCH, *urls, env=env)

    def cards(self):
        return {c["url"]: c for c in (json.loads(f.read_text()) for f in self.lib.glob("*/card.json"))}

    def test_a_preview_that_is_not_an_image_still_writes_the_card(self):
        (self.site / "hero.jpg").write_text("<html>consent page</html>\n")
        url = self.page("bad.html", f'<meta property="og:image" content="{(self.site / "hero.jpg").as_uri()}">')
        r = self.fetch(url)
        self.assertEqual(r.returncode, 0, r.stderr)
        card = self.cards()[url]
        self.assertEqual(card["media"], [])
        self.assertTrue(any("not an image" in n for n in card["fetch_notes"]), card["fetch_notes"])

    def test_a_preview_image_is_kept_with_its_palette(self):
        from PIL import Image
        Image.new("RGB", (8, 8), (200, 30, 30)).save(self.site / "hero.png")
        url = self.page("good.html", f'<meta property="og:image" content="{(self.site / "hero.png").as_uri()}">')
        r = self.fetch(url)
        self.assertEqual(r.returncode, 0, r.stderr)
        card = self.cards()[url]
        self.assertEqual(card["media"], ["01.jpg"])
        self.assertEqual(card["palette"][0]["hex"], "#c81e1e")

    def test_urls_sharing_a_long_prefix_get_their_own_folders(self):
        one, two = self.page("one.html"), self.page("two.html")
        r = self.fetch(one, two)
        self.assertEqual(r.returncode, 0, r.stderr)
        cards = self.cards()
        self.assertEqual(set(cards), {one, two})
        self.assertNotEqual(cards[one]["id"], cards[two]["id"])

    def test_a_short_url_keeps_its_id(self):
        offline = self.tmp / "bin"
        offline.mkdir()
        (offline / "curl").write_text("#!/bin/sh\nexit 6\n")
        (offline / "curl").chmod(0o755)
        r = self.fetch("https://example.com/a-short-page", path=offline)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.cards()["https://example.com/a-short-page"]["id"], "web-example-com-a-short-page")

    def test_a_refetch_keeps_the_folder_and_the_breakdown(self):
        """A library saved before ids carried a hash still refetches into its own folder."""
        url = self.page("one.html")
        old = self.lib / "web-saved-under-an-older-id"
        old.mkdir(parents=True)
        (old / "card.json").write_text(json.dumps({"id": old.name, "url": url, "techniques": ["halftone"]}))
        r = self.fetch("--force", url)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p.parent for p in self.lib.glob("*/card.json")], [old])
        self.assertEqual(self.cards()[url]["techniques"], ["halftone"])


if __name__ == "__main__":
    unittest.main()
