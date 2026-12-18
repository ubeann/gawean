"""report-changelog: gate 2 of render.mjs, nothing broken reaches the reader.

A render that gets past the gates drives a Chrome through playwright-core. Those tests run when node can
require playwright-core (from NODE_PATH, e.g. NODE_PATH=<folder>/node_modules) and a Chrome launches
(installed, or $CHROME_PATH), and skip otherwise. The tests of entries the gates refuse need only node.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import skill

RENDER = skill("report-changelog", "references", "render.mjs")
LAUNCH = """
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright-core');
const browser = await (process.env.CHROME_PATH
  ? chromium.launch({ executablePath: process.env.CHROME_PATH }) : chromium.launch({ channel: 'chrome' }));
await browser.close();
"""


def chrome_missing():
    """Why render.mjs cannot launch a browser here, or None when it can."""
    if not shutil.which("node"):
        return "node is not installed"
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "launch.mjs").write_text(LAUNCH)
        out = subprocess.run(["node", "launch.mjs"], capture_output=True, text=True, cwd=tmp, timeout=120)
    return f"playwright-core or a Chrome is missing: {out.stderr.strip()[-200:]}" if out.returncode else None


def entry(bullet="The total shows **Rp 0** when the form is empty", title="Total on an empty form"):
    """A fix entry with one table section, so it needs no screenshots."""
    return {"slug": "empty-total", "date": "2026-11-07", "type": "fix", "langs": ["en"],
            "head": {"en": {"title": title}},
            "sections": [{"kind": "table", "text": {"en": {
                "title": "Billing settlement", "rows": [["Total", "undefined", "Rp 0"]], "bullets": [bullet]}}}]}


def render(data, *args):
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "changelog.json").write_text(json.dumps(data))
        out = subprocess.run(["node", str(RENDER), tmp, "--no-png", *args], capture_output=True, text=True, cwd=tmp, timeout=120)
        page = Path(tmp, "out", "en", "empty-total-en.html")
        return out, page.read_text() if page.exists() else None


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Refused(unittest.TestCase):
    def test_an_object_where_text_belongs_fails_and_names_the_value(self):
        out, page = render(entry(bullet={"amount": 0}))
        self.assertEqual(out.returncode, 1)
        self.assertIn('{"amount":0}', out.stderr)
        self.assertIsNone(page)

    def test_a_rename_title_without_its_new_name_fails(self):
        out, page = render(entry(title={"old": "Vendor Lines"}))
        self.assertEqual(out.returncode, 1)
        self.assertIn("head.en.title", out.stderr)
        self.assertIsNone(page)


class Rendered(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        why = chrome_missing()
        if why:
            raise unittest.SkipTest(why)

    def test_a_fix_whose_copy_quotes_undefined_renders(self):
        # The bug being reported showed "undefined" on screen, so the copy has to say so.
        out, page = render(entry(bullet="The total no longer shows **undefined** when the form is empty"))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("no longer shows <b>undefined</b>", page)


if __name__ == "__main__":
    unittest.main()
