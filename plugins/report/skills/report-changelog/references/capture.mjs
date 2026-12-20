#!/usr/bin/env node
// capture.mjs: screenshot every screen a change touches, for one changelog entry.
//   node <entry>/capture.mjs before|after
// Copy this into the entry folder as capture.mjs and fill SCREENS; it is committed with the entry so the
// shots can be retaken. Run it from a folder where playwright-core is installed (the project root, or the
// scratchpad). The app URL, the logins and the seed commands come from the project's agent doc.
import { execSync } from 'node:child_process';
import { mkdirSync, existsSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const phase = process.argv[2];
if (!['before', 'after'].includes(phase)) { console.error('usage: node capture.mjs before|after'); process.exit(1); }

const APP = process.env.APP_URL ?? 'http://127.0.0.1:8000';
// One seeded login per role the report shows, each with the permissions its screens need. A screen picks one
// with `as`; the first is the default. An app without a login leaves the email unset.
const LOGIN_URL = '/login';
const LOGINS = {
  admin: { email: process.env.SHOT_EMAIL, password: process.env.SHOT_PASSWORD },
  // finance: { email: 'finance@example.test', password: 'password' },
};

// The records the screens show. `up` builds one in each state a screen needs (the entry's seed file, a seeder,
// a factory state) and prints one JSON object of their ids as its last line, e.g. {"invoice": "0193..."}.
// `down` removes them. Both run from the project root, `up` before the first shot and `down` after the last,
// so every run shoots the same rows and leaves the database as it found it.
const SEED = {
  cwd: join(here, '..', '..', '..'),
  up: '',
  down: '',
};

// One entry per screen. `expect` is the text that proves the crop holds the change: the old string
// before, the new one after. A crop that misses it fails here instead of in someone's eyes later.
// `act` drives the page into the state to show (open a tab, add a row, fill a field); it runs in both phases,
// so write it against what both versions share (roles, ids, field names) rather than the text being changed.
// Required per screen:
//   seed       the key of the seeded record it shows, as SEED.up printed it, or false for a screen that shows
//              none (a create form, a file). `path` and `url` may be functions of the ids: (ids) => `/x/${ids.x}`
// Optional per screen:
//   as         the role in LOGINS that opens it, when it is not the first
//   url        a full URL instead of APP + path, e.g. the HTML of a PDF template rendered to a file
//   viewport   the size to shoot at; a printed document goes at its paper width, A4 portrait at 96 dpi is
//              { width: 794, height: 1123 }, so the shot shows the page as it prints and its wrapping bugs
//   clipUntil  an element the crop stops above, to keep only the top of a long `locate`
//   Keep 1440 px for app screens: render.mjs lays the report out at 1400 px, so they show near their real size.
const SCREENS = [
  {
    name: '01-form-empty',
    seed: 'invoice',
    path: (ids) => `/invoices/${ids.invoice}/settle`,
    locate: (page) => page.locator('section').filter({ hasText: 'Billing Details' }).last(),
    expect: { before: 'Vendor Lines', after: 'Shipment Lines' },
  },
  {
    name: '02-form-one-line',
    seed: 'invoice',
    path: (ids) => `/invoices/${ids.invoice}/settle`,
    act: async (page) => {
      await page.locator('[data-test="add-line"]').click();
      await page.locator('input[id$="unit_price"]').first().fill('1500000');
    },
    locate: (page) => page.locator('section').filter({ hasText: 'Billing Details' }).last(),
    expect: { before: 'Vendor Total', after: 'Shipment Lines Total' },
  },
  {
    name: '03-invoice-pdf',
    seed: false,
    url: process.env.INVOICE_HTML,
    viewport: { width: 794, height: 1123 },
    locate: (page) => page.locator('body'),
    expect: { before: 'Vendor Lines', after: 'Shipment Lines' },
  },
];

const fail = (lines) => { console.error(lines.map((f) => `✗ ${f}`).join('\n')); process.exit(1); };
// A screen that names no seed shows whatever rows happen to exist, and the next run shows different ones.
const unnamed = SCREENS.flatMap((s) => [
  s.seed === undefined ? `${s.name}: name the seeded record it shows (seed: '<key>'), or seed: false when it shows none` : null,
  s.seed && !SEED.up ? `${s.name}: shows the seed "${s.seed}" but SEED.up is empty` : null,
  s.as && !LOGINS[s.as]?.email ? `${s.name}: LOGINS has no login for the role "${s.as}"` : null,
].filter(Boolean));
if (unnamed.length) fail(unnamed);

async function launch(chromium) {
  if (process.env.CHROME_PATH) return chromium.launch({ executablePath: process.env.CHROME_PATH });
  try { return await chromium.launch({ channel: 'chrome' }); } catch {}
  const cache = join(homedir(), 'Library/Caches/ms-playwright');
  const shell = existsSync(cache) && readdirSync(cache).filter((d) => d.startsWith('chromium_headless_shell-')).sort().pop();
  if (!shell) throw new Error('no Chrome found: install Google Chrome or set CHROME_PATH');
  const sub = readdirSync(join(cache, shell)).find((x) => x.startsWith('chrome-headless-shell'));
  return chromium.launch({ executablePath: join(cache, shell, sub, 'chrome-headless-shell') });
}

const VIEWPORT = { width: 1440, height: 1000 };
async function shoot(ids) {
  const missing = SCREENS.filter((s) => s.seed && !(s.seed in ids)).map((s) => `${s.name}: SEED.up printed no "${s.seed}"`);
  if (missing.length) return missing;
  const at = (where) => typeof where === 'function' ? where(ids) : where;
  const out = join(here, 'shots', phase);
  mkdirSync(out, { recursive: true });
  const { chromium } = createRequire(join(process.cwd(), 'noop.js'))('playwright-core');
  const browser = await launch(chromium);
  // One page per role, each in its own browser context, so one role's session never opens another's screen.
  const pages = new Map();
  const pageFor = async (role) => {
    if (pages.has(role)) return pages.get(role);
    const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 2 });
    const login = LOGINS[role];
    if (login?.email) {
      await page.goto(APP + LOGIN_URL);
      await page.fill('input[type=email]', login.email);
      await page.fill('input[type=password]', login.password);
      await page.click('button[type=submit]');
      await page.waitForURL((u) => !u.pathname.startsWith(LOGIN_URL));
    }
    pages.set(role, page);
    return page;
  };
  const failed = [];
  for (const s of SCREENS) {
    const page = await pageFor(s.as ?? Object.keys(LOGINS)[0]);
    await page.setViewportSize(s.viewport ?? VIEWPORT);
    await page.goto(at(s.url) ?? APP + at(s.path), { waitUntil: 'networkidle' });
    if (s.act) await s.act(page);
    await page.waitForTimeout(500);
    const el = s.locate(page);
    await el.scrollIntoViewIfNeeded();
    // innerText includes cells outside a scroll container. A partial table may be intentional.
    const clipped = await el.evaluate((root) => {
      const crop = root.getBoundingClientRect();
      return [...root.querySelectorAll('table, [role="table"], [role="grid"]')].some((table) => {
        const box = table.getBoundingClientRect();
        if (!box.width) return false;
        if (box.left < crop.left - 1 || box.right > crop.right + 1) return true;
        for (let parent = table.parentElement; parent && parent !== root; parent = parent.parentElement) {
          if (getComputedStyle(parent).overflowX === 'visible') continue;
          const bounds = parent.getBoundingClientRect();
          if (box.left < bounds.left - 1 || box.right > bounds.right + 1) return true;
        }
        return false;
      });
    });
    if (clipped) console.warn(`! ${s.name}: table extends beyond the crop or scroll area. Check both edges and widen the viewport if needed.`);
    const text = await el.innerText();
    if (!text.includes(s.expect[phase])) { failed.push(`${s.name}: the crop does not contain "${s.expect[phase]}"`); continue; }
    const file = join(out, `${s.name}.png`);
    if (s.clipUntil) {
      const [box, until] = [await el.boundingBox(), await s.clipUntil(page).boundingBox()];
      await page.screenshot({ path: file, clip: { x: box.x, y: box.y, width: box.width, height: until.y - box.y } });
    } else await el.screenshot({ path: file });
    console.log(`✓ shots/${phase}/${s.name}.png`);
  }
  await browser.close();
  return failed;
}

const seeded = SCREENS.some((s) => s.seed);
let failed;
try {
  let ids = {};
  if (seeded) {
    const last = execSync(SEED.up, { cwd: SEED.cwd, encoding: 'utf8' }).trim().split('\n').pop();
    try { ids = JSON.parse(last); } catch { ids = null; }
    if (!ids || typeof ids !== 'object') failed = [`SEED.up must print one JSON object of ids as its last line, got: ${last}`];
  }
  failed ??= await shoot(ids);
} finally {
  if (seeded && SEED.down) execSync(SEED.down, { cwd: SEED.cwd, stdio: 'inherit' });
}
if (failed.length) fail(failed);
