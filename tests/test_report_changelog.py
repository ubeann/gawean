"""report-changelog: gate 2 of render.mjs, nothing broken reaches the reader.

A render that gets past the gates drives a Chrome through playwright-core. Those tests run when node can
require playwright-core (from NODE_PATH, e.g. NODE_PATH=<folder>/node_modules) and a Chrome launches
(installed, or $CHROME_PATH), and skip otherwise. The tests of entries the gates refuse need only node.
"""
import json
import os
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

# Lays the rendered page out as render.mjs prints it (the page's own width, body.pdf) and as it cuts the album.
MEASURE = """
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright-core');
const browser = await (process.env.CHROME_PATH
  ? chromium.launch({ executablePath: process.env.CHROME_PATH }) : chromium.launch({ channel: 'chrome' }));
const page = await browser.newPage();
await page.setContent(readFileSync('page.html', 'utf8'));
const width = parseInt(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--page-w')));
await page.setViewportSize({ width, height: 900 });
const box = () => page.evaluate(() => ['.head', '.sec', '.head h1', '.sec h2'].map((q) => {
  const r = document.querySelector(q).getBoundingClientRect();
  return [Math.round(r.left), Math.round(r.width)];
}));
const album = await box();
await page.evaluate(() => document.body.classList.add('pdf'));
console.log(JSON.stringify({ width, album, pdf: await box() }));
await browser.close();
"""

# A stand-in app: /login sets a cookie from the email, every other page says who is looking at which path.
APP = """
import http from 'node:http';
const page = (res, html) => { res.setHeader('Content-Type', 'text/html'); res.end(html); };
http.createServer((req, res) => {
  const who = decodeURIComponent(/who=([^;]+)/.exec(req.headers.cookie ?? '')?.[1] ?? 'nobody');
  if (req.url !== '/login') return page(res, `<main>${who} sees ${req.url}</main>`);
  if (req.method !== 'POST') return page(res, '<form method="post"><input type="email" name="email">'
    + '<input type="password" name="password"><button type="submit">Go</button></form>');
  let body = '';
  req.on('data', (chunk) => { body += chunk; }).on('end', () => {
    const email = encodeURIComponent(new URLSearchParams(body).get('email'));
    res.writeHead(302, { 'Set-Cookie': `who=${email}`, Location: '/' }).end();
  });
}).listen(0, '127.0.0.1', function () { console.log(this.address().port); });
"""


def swap(text, start, end, new):
    """text with the span from `start` up to `end` replaced by new."""
    i = text.index(start)
    return text[:i] + new + text[text.index(end, i):]


def capture(tmp, screens, seed=None, logins=None, app=None):
    """Run the capture.mjs template in tmp with these SCREENS, and with `seed` (the ids SEED.up prints) a
    seed whose `down` leaves tmp/down.txt behind."""
    script = swap(RENDER.with_name("capture.mjs").read_text(), "const SCREENS =", "const fail =",
                  f"const SCREENS = {screens};\n")
    if seed is not None:
        Path(tmp, "up.mjs").write_text(f"console.log('seeding');\nconsole.log({json.dumps(json.dumps(seed))});\n")
        Path(tmp, "down.mjs").write_text("import { writeFileSync } from 'node:fs';\nwriteFileSync(process.argv[2], '');\n")
        up, down = f"node {Path(tmp, 'up.mjs')}", f"node {Path(tmp, 'down.mjs')} {Path(tmp, 'down.txt')}"
        script = script.replace("  up: '',\n  down: '',", f"  up: {json.dumps(up)},\n  down: {json.dumps(down)},")
    if logins:
        script = swap(script, "const LOGINS =", "\n\n", f"const LOGINS = {json.dumps(logins)};")
    Path(tmp, "capture.mjs").write_text(script)
    env = {**os.environ, "APP_URL": app} if app else None
    return subprocess.run(["node", "capture.mjs", "after"], cwd=tmp, capture_output=True, text=True, timeout=120, env=env)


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


def asks(*codes):
    """A questions section asking these codes."""
    return {"kind": "questions", "text": {"en": {"title": "Choose", "questions": [
        {"code": code, "question": f"What about {code}?", "current": "Undecided"} for code in codes]}}}


def render(data, *args, size=(1200, 400), png=False, earlier=()):
    """Render data as the entry `empty-total`; `earlier` holds entries beside it, as {folder name: data}."""
    with tempfile.TemporaryDirectory() as root:
        for name, old in dict(earlier).items():
            Path(root, name).mkdir()
            Path(root, name, "changelog.json").write_text(json.dumps(old))
        tmp = Path(root, "empty-total")
        tmp.mkdir()
        Path(tmp, "changelog.json").write_text(json.dumps(data))
        Path(tmp, "shot.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{size[0]}" height="{size[1]}"/>')
        flags = [] if png else ["--no-png"]
        out = subprocess.run(["node", str(RENDER), tmp, *flags, *args], capture_output=True, text=True, cwd=tmp, timeout=120)
        page = Path(tmp, "out", "en", "empty-total-en.html")
        out.heights = [int.from_bytes(f.read_bytes()[20:24], "big") for f in page.parent.glob("album/*.png")]
        record = Path(tmp, "README.md")
        out.record = record.read_text() if record.exists() else ""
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


    def test_questions_require_current_behavior_and_a_list_of_options(self):
        data = entry()
        data["sections"] = [{"kind": "questions", "text": {"en": {
            "title": "Decide", "questions": [{"code": "A", "question": "When?", "options": "Now"}]}}}]
        out, _ = render(data)
        self.assertIn("code, question and current", out.stderr)
        self.assertIn("options must be a list", out.stderr)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class LedgerRefused(unittest.TestCase):
    """An entry that follows another keeps every question the earlier one left open."""

    def follow(self, *sections, answers=(), earlier_answers=()):
        old = entry()
        old["sections"].append(asks("Q1", "Q2"))
        old["context"] = {"answers": list(earlier_answers)}
        data = entry()
        data["sections"] += sections
        data["context"] = {"follows": "2026-11-01-plan", "answers": list(answers)}
        return render(data, earlier={"2026-11-01-plan": old})[0]

    def test_an_open_question_neither_asked_again_nor_answered_fails(self):
        out = self.follow(asks("Q1"))
        self.assertEqual(out.returncode, 1)
        self.assertIn("Q2 is still open after 2026-11-01-plan", out.stderr)
        self.assertNotIn("Q1 is still open", out.stderr)

    def test_a_code_that_already_has_its_answer_cannot_be_asked_again(self):
        out = self.follow(asks("Q1", "Q2"), earlier_answers=[{"code": "Q1", "answer": "Finance"}])
        self.assertEqual(out.returncode, 1)
        self.assertIn("Q1 was answered in 2026-11-01-plan", out.stderr)

    def test_an_answer_to_a_question_nobody_asked_fails(self):
        out = self.follow(answers=[{"code": "Q1", "answer": "Yes"}, {"code": "Q2", "answer": "No"},
                                   {"code": "Q9", "answer": "Maybe"}])
        self.assertEqual(out.returncode, 1)
        self.assertIn("no question Q9 in this entry or the entries it follows", out.stderr)

    def test_following_an_entry_that_is_not_there_fails(self):
        data = entry()
        data["context"] = {"follows": "2026-11-01-plan"}
        out, _ = render(data)
        self.assertEqual(out.returncode, 1)
        self.assertIn("no entry 2026-11-01-plan beside empty-total", out.stderr)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class CaptureRefused(unittest.TestCase):
    """capture.mjs refuses a screen whose rows or login it cannot name, before any browser starts."""

    SHOT = "locate: (page) => page.locator('main'), expect: {after: 'sees'}"

    def test_a_screen_that_names_no_seed_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = capture(tmp, f"[{{name: 'list', path: '/orders', {self.SHOT}}}]")
        self.assertEqual(out.returncode, 1)
        self.assertIn("list: name the seeded record it shows", out.stderr)

    def test_a_seed_the_command_did_not_print_fails_and_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = capture(tmp, f"[{{name: 'order', seed: 'order', path: '/orders/1', {self.SHOT}}}]", seed={"invoice": 7})
            removed = Path(tmp, "down.txt").exists()
        self.assertEqual(out.returncode, 1)
        self.assertIn('order: SEED.up printed no "order"', out.stderr)
        self.assertTrue(removed)

    def test_a_named_seed_without_a_seed_command_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = capture(tmp, f"[{{name: 'order', seed: 'order', path: '/orders/1', {self.SHOT}}}]")
        self.assertEqual(out.returncode, 1)
        self.assertIn('order: shows the seed "order" but SEED.up is empty', out.stderr)

    def test_a_role_without_a_login_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = capture(tmp, f"[{{name: 'bill', as: 'finance', seed: false, path: '/bill', {self.SHOT}}}]")
        self.assertEqual(out.returncode, 1)
        self.assertIn('bill: LOGINS has no login for the role "finance"', out.stderr)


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


    def test_feature_index_labels_and_coded_requests(self):
        data = entry()
        data["type"] = "feature"
        data["sections"].insert(0, {"kind": "single", "shot": "shot.svg", "tag": "Setup",
                                    "text": {"en": {"title": "Start", "role": "Sales & support",
                                                    "steps": ["Save", "Please confirm (A): Ready?"]}}})
        data["sections"][1]["text"]["en"].update(confirm="B · Which **label**?")
        out, page = render(data, "--pdf")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("<nav>", page)
        self.assertEqual(page.count("Sales &amp; support · Setup"), 2)
        self.assertIn('<ol class="steps"><li>Save</li></ol>', page)
        self.assertIn('<aside class="ask">Please confirm (A): Ready?', page)
        self.assertIn("<b>Please confirm</b> · B · Which <b>label</b>?", page)
        self.assertNotIn('class="crumb"', page)
        self.assertIn('<td class="o">', page)

    def test_worksheet_and_questions_in_html_and_record(self):
        data = entry()
        data["sections"][0]["text"]["en"].update(columns=["Kode", "Prompt", "Now", "Reply"],
                                                 rows=[["A", "When?", "Today", ""]])
        data["sections"].append({"kind": "questions", "text": {"en": {
            "title": "Choose", "questions": [{"code": "B", "question": "Which?", "current": "A & B",
                                              "recommendation": "Either", "options": ["A", "B"]}]}}})
        out, page = render(data, "--pdf")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("<nav>", page)
        self.assertIn('<table class="worksheet">', page)
        self.assertIn("Today · A &amp; B", page)
        self.assertIn("Recommendation</b> · Either", page)
        self.assertIn("□ B", page)
        self.assertIn("- [ ] B", out.record)
        self.assertIn("Recommendation · Either", out.record)

    def test_long_lists_and_context_paginate_within_album_limits(self):
        data = entry()
        data["sections"][0]["text"]["en"]["rows"] *= 40
        data["sections"].append({"kind": "questions", "text": {"en": {
            "title": "Choose", "questions": [{"code": str(i), "question": "When?", "current": "Today"}
                                             for i in range(20)]}}})
        data["context"] = {"background": "A sentence. " * 160, "risks": ["A risk. " * 340]}
        out, _ = render(data, "--context", "--pdf", png=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        for part in ("1-2.png", "2-2.png", "context-2.png"):
            self.assertIn(part, out.stdout)
        self.assertTrue(out.heights)
        self.assertLessEqual(max(out.heights), 2970)

    def test_capture_flags_a_table_clipped_inside_the_target(self):
        template = RENDER.with_name("capture.mjs").read_text()
        start = template.index("const SCREENS =")
        end = template.index("const fail =", start)
        screens = """const SCREENS = [{
          name: 'guide', seed: false, locate: page => page.locator('main'), expect: {after: 'Guide'},
          url: 'data:text/html,<main><div style="width:120px;overflow:auto"><table style="width:500px"><tr><td>Guide</td></tr></table></div></main>'
        }];"""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "capture.mjs").write_text(template[:start] + screens + template[end:])
            out = subprocess.run(["node", "capture.mjs", "after"], cwd=tmp, capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("guide: table extends beyond", out.stderr)

    def test_a_proposal_shows_today_beside_the_proposal_and_how_it_would_work(self):
        data = entry()
        data["type"] = "proposal"
        data["sections"] = [
            {"kind": "pair", "before": "shot.svg", "after": "shot.svg",
             "text": {"en": {"title": "Order page", "role": "Finance", "steps": ["Finance approves"]}}},
            {"kind": "single", "shot": "shot.svg", "text": {"en": {"title": "Flow"}}}]
        out, page = render(data)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('<span class="badge t-proposal">Proposal</span>', page)
        self.assertIn('<figcaption class="tag b">Today</figcaption>', page)
        self.assertIn('<figcaption class="tag a">Proposed</figcaption>', page)
        self.assertIn("<h3>How it would work</h3>", page)
        self.assertIn("<nav>", page)
        self.assertNotIn("New", page.split("</style>")[1])
        self.assertIn("| Today | Proposed |", out.record)

    def test_the_record_keeps_open_and_answered_questions_across_entries(self):
        old = entry()
        old["sections"].append(asks("Q1", "Q2"))
        data = entry()
        data["sections"].append(asks("Q2", "L1"))
        data["context"] = {"follows": "2026-11-01-plan",
                           "answers": [{"code": "Q1", "answer": "Finance", "by": "Bunga", "date": "2026-12-18"}]}
        out, _ = render(data, earlier={"2026-11-01-plan": old})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("? still open: Q2, L1", out.stdout)
        self.assertIn("**Follows** `2026-11-01-plan`", out.record)
        self.assertIn("- `Q2` What about Q2? · asked in empty-total", out.record)
        self.assertIn("- `Q1` What about Q1? **Finance** (Bunga, 2026-12-18)", out.record)

    def test_each_role_shoots_its_seeded_screen_and_the_seed_is_removed(self):
        screens = """[
          {name: 'ops', seed: 'order', path: (ids) => `/orders/${ids.order}`,
           locate: (page) => page.locator('main'), expect: {after: 'ops@example.test sees /orders/42'}},
          {name: 'finance', as: 'finance', seed: 'order', path: (ids) => `/orders/${ids.order}/bill`,
           locate: (page) => page.locator('main'), expect: {after: 'finance@example.test sees /orders/42/bill'}},
        ]"""
        logins = {role: {"email": f"{role}@example.test", "password": "secret"} for role in ("ops", "finance")}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "app.mjs").write_text(APP)
            app = subprocess.Popen(["node", "app.mjs"], cwd=tmp, stdout=subprocess.PIPE, text=True)
            try:
                url = f"http://127.0.0.1:{app.stdout.readline().strip()}"
                out = capture(tmp, screens, seed={"order": 42}, logins=logins, app=url)
            finally:
                app.kill()
                app.wait()
                app.stdout.close()
            shots = sorted(f.name for f in Path(tmp, "shots", "after").glob("*.png"))
            removed = Path(tmp, "down.txt").exists()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(shots, ["finance.png", "ops.png"])
        self.assertTrue(removed)

    def test_header_and_section_rules_reach_the_pdf_page_edge(self):
        out, page = render(entry(), "--pdf")
        self.assertEqual(out.returncode, 0, out.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "page.html").write_text(page)
            Path(tmp, "measure.mjs").write_text(MEASURE)
            got = subprocess.run(["node", "measure.mjs"], capture_output=True, text=True, cwd=tmp, timeout=120)
        self.assertEqual(got.returncode, 0, got.stderr)
        box = json.loads(got.stdout)
        head, sec, h1, h2 = box["pdf"]
        self.assertEqual([head, sec], [[0, box["width"]]] * 2)
        # The text keeps the album's width, so the pages render.mjs packed still fit.
        self.assertEqual([h1[1], h2[1]], [box["album"][2][1], box["album"][3][1]])
        self.assertLess(box["album"][0][1], box["width"])

    def test_tall_shot_fits_but_impossible_sizes_still_fail(self):
        data = entry()
        data["sections"] = [{"kind": "single", "shot": "shot.svg", "text": {"en": {"title": "Review"}}}]
        out, _ = render(data, "--pdf", size=(2000, 3400))
        self.assertEqual(out.returncode, 0, out.stderr)
        for size, error in [((2000, 7000), "taller than"), ((6000, 500), "captured size")]:
            out, _ = render(data, "--pdf", size=size)
            self.assertEqual(out.returncode, 1)
            self.assertIn(error, out.stderr)


if __name__ == "__main__":
    unittest.main()
