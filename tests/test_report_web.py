"""report-web: the banned-strings gate of SKILL.md step 5, and the contents rail of references/web.js.

The rail test drives a Chrome through playwright-core. It runs when node can require playwright-core (from
NODE_PATH, e.g. NODE_PATH=<folder>/node_modules) and a Chrome launches (installed, or $CHROME_PATH), and
skips otherwise.
"""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import skill

LAUNCH = """
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright-core');
const browser = await (process.env.CHROME_PATH
  ? chromium.launch({ executablePath: process.env.CHROME_PATH }) : chromium.launch({ channel: 'chrome' }));
"""

# Open the report, then print the rail links marked current at the top, and after scrolling to the last section.
RAIL = LAUNCH + """
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
await page.goto('file://' + process.argv[2]);
const current = async () => {
  await page.waitForTimeout(300);
  return page.evaluate(() => [...document.querySelectorAll('nav.rail a.current')].map((a) => a.getAttribute('href')));
};
const top = await current();
await page.evaluate(() => document.querySelector('#b').scrollIntoView({ behavior: 'instant' }));
console.log(JSON.stringify({ top, last: await current() }));
await browser.close();
"""


def node(script, *args, cwd):
    path = Path(cwd, "script.mjs")
    path.write_text(script)
    return subprocess.run(["node", str(path), *map(str, args)], capture_output=True, text=True, cwd=cwd, timeout=120)


def chrome_missing():
    """Why the browser tests cannot run here, or None when they can."""
    if not shutil.which("node"):
        return "node is not installed"
    with tempfile.TemporaryDirectory() as tmp:
        out = node(LAUNCH + "await browser.close();", cwd=tmp)
    return f"playwright-core or a Chrome is missing: {out.stderr.strip()[-200:]}" if out.returncode else None


def gate(name):
    """The gate as the skill's SKILL.md states it: a strip pattern and a banned pattern."""
    text = skill(name, "SKILL.md").read_text()
    strip = re.search(r"^\s*strip:\s+(\S.*)$", text, re.M)
    banned = re.search(r"^\s*banned:\s+(\S.*)$", text, re.M)
    if not (strip and banned):
        raise AssertionError(f"{name}/SKILL.md states no strip: and banned: pattern")
    return strip.group(1), banned.group(1)


def report(text="Inflasi naik"):
    """A report shaped as SKILL.md step 2 says: a head with an id, sections, a rail, web.js inlined."""
    css = skill("report-web", "references", "style.css").read_text()
    js = skill("report-web", "references", "web.js").read_text()
    part = '<section class="part" id="{0}"><div class="kicker">{0}</div><h2>{1}</h2><p class="lede">Lede</p></section>'
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>'
            '<nav class="rail"><a href="#awal">Awal</a><a href="#a">a</a><a href="#b">b</a></nav><main>'
            '<header class="head" id="awal" style="min-height:1200px"><h1>Report</h1></header>'
            f'{part.format("a", text)}{part.format("b", "Claim")}<div style="height:900px"></div></main>'
            f'<script>{js}</script></body></html>')


class BannedStrings(unittest.TestCase):
    def found(self, html):
        strip, banned = gate("report-web")
        return re.findall(banned, re.sub(strip, "", html))

    def test_the_report_passes_with_its_own_script_and_stylesheet(self):
        self.assertEqual(self.found(report()), [])

    def test_an_unrendered_value_in_a_section_fails(self):
        self.assertEqual(self.found(report("Rp NaN, undefined")), ["NaN", "undefined"])


class Rail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        why = chrome_missing()
        if why:
            raise unittest.SkipTest(why)

    def test_the_head_link_is_current_at_the_top_and_a_section_link_further_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp, "report.html")
            page.write_text(report())
            out = node(RAIL, page, cwd=tmp)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), {"top": ["#awal"], "last": ["#b"]})


if __name__ == "__main__":
    unittest.main()
