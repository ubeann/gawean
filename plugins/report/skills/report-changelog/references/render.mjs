#!/usr/bin/env node
// render.mjs: render one changelog entry from its changelog.json.
//   node <skill>/references/render.mjs <entry-dir> [--pdf] [--context] [--lang en,id] [--no-png]
// Run it from a folder where playwright-core (or playwright) is installed; it drives the installed Chrome,
// or the newest Playwright headless shell, or $CHROME_PATH. It writes README.md in the entry and the
// outputs under <entry>/out/<lang>/, and exits non-zero when a gate fails. The context (with its evidence)
// always goes into README.md, the repository's record; the outputs carry it only with --context.
// One layout feeds both outputs: the sections are packed in order into pages of PAGE_H, and each page is
// one album image and one PDF page, so the PDF reads exactly like the album.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join, resolve, dirname, basename } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { homedir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const valued = ['--lang'];
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : undefined; };
// `--pdf portrait|landscape` from before the shared layout still works; the value is ignored.
const legacy = ['portrait', 'landscape'];
const entryDir = resolve(args.find((a, i) => !a.startsWith('--') && !valued.includes(args[i - 1]) && !legacy.includes(a)) ?? '.');
const entry = JSON.parse(readFileSync(join(entryDir, 'changelog.json'), 'utf8'));
const withPdf = args.includes('--pdf');
const withContext = args.includes('--context');
const langs = (opt('--lang') ?? (entry.langs ?? []).join(',')).split(',').filter(Boolean);

const TYPES = ['copy', 'ui', 'fix', 'feature', 'proposal'];
// The layout width in CSS px, close to the 1440 px viewport capture.mjs shoots at, so a screenshot shows near
// its captured size. A page is A4-proportioned at that width: one album image (1.5x, so at most ~2970 px tall,
// a size chat apps send sharp) and one PDF page. SHOT_DPR is capture.mjs's deviceScaleFactor.
const WIDTH = 1400;
const PAGE_H = Math.round(WIDTH * 297 / 210);
const SHOT_DPR = 2;
// Gate 3: a screenshot shown below this share of its captured size has app text under ~7pt.
const MIN_SCALE = 0.5;
// A before/after pair sits side by side only when both shots keep this share of their size; otherwise it stacks.
const PAIR_SCALE = 0.75;
const LABELS = {
  en: {
    flow: 'In this guide', confirm: 'Please confirm', current: 'Today', recommend: 'Recommendation', answer: 'Your answer',
    before: 'Before', after: 'After', now: 'New', where: 'Where', steps: 'How to use it', changes: 'Changes',
    proposed: 'Proposed', planned: 'How it would work', follows: 'Follows', questions: 'Questions', answered: 'Answered', asked: 'asked in',
    types: { copy: 'Copy update', ui: 'UI update', fix: 'Bug fix', feature: 'New feature', proposal: 'Proposal' },
    context: 'Context', background: 'Background', reason: 'Reason', source: 'Source', people: 'People',
    decisions: 'Decisions', scope: 'Scope', verification: 'Verification', unchanged: 'Not changed',
    risks: 'Risks', followups: 'Follow-ups', rollback: 'Rollback', evidence: 'Evidence', chosen: 'chosen', over: 'over', by: 'by',
    why: 'Why', shipped: 'What shipped', open: 'Still open', pr: 'PR', branch: 'Branch', commits: 'Commits', files: 'Files', alternatives: 'Considered', more: 'more', folders: 'folders', fileCount: 'files',
  },
  id: {
    flow: 'Urutan langkah', confirm: 'Mohon konfirmasi', current: 'Saat ini', recommend: 'Saran', answer: 'Jawaban Anda',
    before: 'Sebelum', after: 'Sesudah', now: 'Baru', where: 'Lokasi', steps: 'Cara pakai', changes: 'Perubahan',
    proposed: 'Usulan', planned: 'Cara kerjanya nanti', follows: 'Lanjutan dari', questions: 'Pertanyaan', answered: 'Sudah dijawab', asked: 'ditanyakan di',
    types: { copy: 'Perubahan teks', ui: 'Perubahan tampilan', fix: 'Perbaikan bug', feature: 'Fitur baru', proposal: 'Usulan' },
    context: 'Konteks', background: 'Latar belakang', reason: 'Alasan', source: 'Sumber', people: 'Pihak terkait',
    decisions: 'Keputusan', scope: 'Cakupan', verification: 'Verifikasi', unchanged: 'Tidak berubah',
    risks: 'Risiko', followups: 'Tindak lanjut', rollback: 'Rollback', evidence: 'Bukti', chosen: 'dipilih', over: 'dibanding', by: 'oleh',
    why: 'Alasan perubahan', shipped: 'Yang dirilis', open: 'Masih terbuka', pr: 'PR', branch: 'Branch', commits: 'Commit', files: 'File', alternatives: 'Opsi lain', more: 'lainnya', folders: 'folder', fileCount: 'file',
  },
};
const labels = (lang) => ({ ...LABELS.en, ...(LABELS[lang] ?? {}), ...(entry.labels?.[lang] ?? {}) });

// Gate 1: the entry is complete and every screenshot exists.
const errors = [];
const need = (cond, msg) => { if (!cond) errors.push(msg); };
need(/^\d{4}-\d{2}-\d{2}$/.test(entry.date ?? ''), 'date must be YYYY-MM-DD');
need(entry.slug, 'slug is missing');
need(TYPES.includes(entry.type), `type must be one of ${TYPES.join(', ')}`);
need(langs.length, 'langs is empty');
need(entry.sections?.length, 'sections is empty');
for (const lang of langs) {
  const t = entry.head?.[lang]?.title;
  need(t, `head.${lang}.title is missing`);
  need(!t || typeof t === 'string' || (t.old && t.new), `head.${lang}.title is a rename, so it needs both old and new`);
  (entry.sections ?? []).forEach((s, i) => need(s.text?.[lang]?.title, `sections[${i}].text.${lang}.title is missing`));
}
(entry.sections ?? []).forEach((s, i) => {
  const shots = s.kind === 'pair' ? [s.before, s.after] : s.kind === 'single' ? [s.shot] : [];
  need(['pair', 'single', 'table', 'questions'].includes(s.kind), `sections[${i}].kind must be pair, single, table or questions`);
  for (const p of shots) need(p && existsSync(join(entryDir, p)), `sections[${i}]: screenshot ${p} does not exist`);
  if (s.kind === 'questions') for (const lang of langs) {
    const qs = s.text?.[lang]?.questions;
    need(Array.isArray(qs) && qs.length, `sections[${i}].text.${lang}.questions needs at least one question`);
    if (Array.isArray(qs)) qs.forEach((q, j) => {
      need(q?.code && q.question && q.current, `questions[${j}] needs code, question and current`);
      need(q?.options == null || Array.isArray(q.options), `questions[${j}].options must be a list`);
    });
  }
  if (s.kind === 'table') for (const lang of langs) need(s.text?.[lang]?.rows?.length, `sections[${i}].text.${lang}.rows is empty`);
});
(entry.context?.evidence ?? []).forEach((e, i) => need(e.file && existsSync(join(entryDir, e.file)), `context.evidence[${i}]: ${e.file} does not exist`));

// The question ledger: every question the `questions` sections of this entry and of the entries it follows
// have asked, and every answer their contexts record. A question stays open until one of them holds its answer.
function ledger(dir, data, seen = []) {
  const name = basename(dir);
  const c = data.context ?? {};
  let prev = { asked: new Map(), answers: new Map() };
  if (c.follows) {
    const file = join(dir, '..', String(c.follows), 'changelog.json');
    if (seen.includes(c.follows)) errors.push(`context.follows: ${c.follows} follows itself`);
    else if (!existsSync(file)) errors.push(`context.follows: no entry ${c.follows} beside ${name}`);
    else prev = ledger(dirname(file), JSON.parse(readFileSync(file, 'utf8')), [...seen, name]);
  }
  const first = (data.langs ?? [])[0];
  const asked = new Map((data.sections ?? []).filter((s) => s.kind === 'questions')
    .flatMap((s) => s.text?.[first]?.questions ?? []).filter((q) => q?.code).map((q) => [String(q.code), { question: q.question, entry: name }]));
  const answers = new Map((c.answers ?? []).filter((a) => a?.code).map((a) => [String(a.code), { ...a, entry: name }]));
  return { prev, own: { asked, answers }, asked: new Map([...prev.asked, ...asked]), answers: new Map([...prev.answers, ...answers]) };
}
const book = ledger(entryDir, entry);
(entry.context?.answers ?? []).forEach((a, i) => {
  need(a?.code && a.answer, `context.answers[${i}] needs code and answer`);
  need(!a?.code || book.asked.has(String(a.code)), `context.answers[${i}]: no question ${a?.code} in this entry or the entries it follows`);
});
// Gate 1b: nothing asked earlier is lost. An open question is asked again or answered here, and a code that
// already has its answer is never reused for a new question.
for (const code of book.prev.asked.keys()) {
  const closed = book.prev.answers.get(code);
  if (closed) need(!book.own.asked.has(code), `${code} was answered in ${closed.entry}: give the new question a new code`);
  else need(book.own.asked.has(code) || book.own.answers.has(code), `${code} is still open after ${entry.context.follows}: ask it again in a questions section, or record its answer in context.answers`);
}
const stillOpen = [...book.asked].filter(([code]) => !book.answers.has(code));
const answered = [...book.asked].filter(([code]) => book.answers.has(code));
const answerLine = (code, q) => {
  const a = book.answers.get(code);
  return `\`${code}\` ${q.question} **${a.answer}**${[a.by, a.date].some(Boolean) ? ` (${[a.by, a.date].filter(Boolean).join(', ')})` : ''}`;
};
const openLine = (code, q, L) => `\`${code}\` ${q.question} · ${L.asked} ${q.entry}`;
if (errors.length) fail(errors);

// Gate 2: every value the report prints from the entry is text, so nothing broken reaches the reader. A missing
// optional field prints nothing; a list or an object where text belongs is an error in changelog.json.
const asText = (s) => {
  if (s == null || typeof s === 'string' || typeof s === 'number') return String(s ?? '');
  const msg = `changelog.json holds ${JSON.stringify(s).slice(0, 80)} where text belongs`;
  if (!errors.includes(msg)) errors.push(msg);
  return '';
};
const esc = (s) => asText(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// Inline markup: **bold** for the app's own labels, `code` for identifiers.
const md = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>');
const titleHtml = (t) => typeof t === 'string' ? md(t) : `<span class="old">${esc(t.old)}</span><span class="arrow">→</span>${esc(t.new)}`;
const titleText = (t) => typeof t === 'string' ? t.replace(/\*\*/g, '') : `${t.old} → ${t.new}`;
const fmtDate = (d, lang) => new Intl.DateTimeFormat(lang, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(d + 'T00:00:00Z'));
const caption = (e) => [e.what, e.from, e.date].filter(Boolean).join(' · ');
const list = (xs) => `<ul>${xs.map((x) => `<li>${md(x)}</li>`).join('')}</ul>`;

// Scope on a big change: the card shows at most LIMIT commits and LIMIT files; past that, files fold into
// their folders with a count. README.md keeps every commit and file, folded in <details>.
const LIMIT = 6;
const SCOPE = '\u0000scope';
const commit = (x) => typeof x === 'string' ? { sha: x } : x;
// A long path keeps its tail: "…/Invoices/Pages/" says more than "app/Filament/Resou…".
const short = (path, max = 44) => {
  if (path.length <= max) return path;
  const slash = path.endsWith('/') ? '/' : '';
  const parts = path.split('/').filter(Boolean);
  let tail = '';
  for (let i = parts.length - 1; i >= 0; i--) {
    const next = parts[i] + (tail ? '/' + tail : slash);
    if (tail && ('…/' + next).length > max) break;
    tail = next;
  }
  return '…/' + tail;
};
const counted = (label, n) => n > 1 ? `${label} (${n})` : label;
const commitsHtml = (cs, L) => cs.slice(0, LIMIT).map((c) => `<div class="commit"><code>${esc(c.sha.slice(0, 7))}</code>${c.subject ? `<span>${md(c.subject)}</span>` : ''}</div>`).join('')
  + (cs.length > LIMIT ? `<div class="muted">+${cs.length - LIMIT} ${esc(L.more)}</div>` : '');
function filesHtml(files, L) {
  if (files.length <= LIMIT) return files.map((f) => `<code class="file">${esc(short(f))}</code>`).join('');
  const dirs = new Map();
  for (const f of files) { const d = f.includes('/') ? f.slice(0, f.lastIndexOf('/') + 1) : './'; dirs.set(d, (dirs.get(d) ?? 0) + 1); }
  const sorted = [...dirs].sort((a, b) => b[1] - a[1]);
  return sorted.slice(0, LIMIT).map(([d, n]) => `<div class="dir"><code>${esc(short(d))}</code><span class="muted">${n} ${esc(L.fileCount)}</span></div>`).join('')
    + (sorted.length > LIMIT ? `<div class="muted">+${sorted.length - LIMIT} ${esc(L.folders)}</div>` : '');
}
// Header icons, inline so the report needs no network: one per group, never per field.
const svg = (d) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const ICON = {
  people: svg('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><circle cx="17" cy="9" r="2.5"/><path d="M16.5 14.2c2.8.3 5 2.4 5 5.8"/>'),
  source: svg('<path d="M4 5h16v11H9l-5 4z"/>'),
  shipped: svg('<circle cx="12" cy="12" r="3.5"/><path d="M3 12h5.5M15.5 12H21"/>'),
  rollback: svg('<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>'),
  open: svg('<path d="M12 3 2 20h20z"/><path d="M12 10v4.5M12 17.5v.01"/>'),
  evidence: svg('<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>'),
};

function contextRows(L) {
  const c = entry.context ?? {};
  const rows = [];
  const add = (label, html) => { if (html) rows.push([label, html]); };
  add(L.background, c.background && md(c.background));
  add(L.reason, c.reason && md(c.reason));
  add(L.follows, c.follows && md(`\`${c.follows}\``));
  add(L.source, c.source?.length && list(c.source.map((s) => [s.kind, s.ref, s.note].filter(Boolean).join(' · '))));
  add(L.people, c.people?.length && list(c.people.map((p) => `${p.role}: ${p.name}`)));
  add(L.decisions, c.decisions?.length && list(c.decisions.map((d) =>
    `${d.question} **${d.chosen}** ${L.chosen}${d.by ? ` ${L.by} ${d.by}` : ''}${d.options?.length ? `, ${L.over} ${d.options.join(', ')}` : ''}${d.why ? `. ${d.why}` : ''}`)));
  const sc = c.scope ?? {};
  add(L.scope, (sc.pr || sc.branch || sc.commits?.length || sc.files?.length) && SCOPE);
  add(L.verification, c.verification?.length && list(c.verification));
  add(L.unchanged, c.unchanged?.length && list(c.unchanged));
  add(L.risks, c.risks?.length && list(c.risks));
  add(L.followups, c.followups?.length && list(c.followups));
  add(`${L.questions}: ${L.open.toLowerCase()}`, stillOpen.length && list(stillOpen.map(([code, q]) => openLine(code, q, L))));
  add(`${L.questions}: ${L.answered.toLowerCase()}`, answered.length && list(answered.map(([code, q]) => answerLine(code, q))));
  add(L.rollback, c.rollback && md(c.rollback));
  for (const x of c.extra ?? []) add(esc(x.label), md(x.text));
  return rows;
}

// The context page: the story on the left (why, decisions, what was checked), the facts in a side column
// (people, source, scope, rollback), what is still open in a band below, then the evidence.
function contextHtml(L) {
  const c = entry.context;
  const block = (label, body) => body ? `<div class="block"><h4>${esc(label)}</h4>${body}</div>` : '';
  const ul = (xs, cls = '') => xs?.length ? `<ul class="${cls}">${xs.map((x) => `<li>${md(x)}</li>`).join('')}</ul>` : '';
  const decisions = (c.decisions ?? []).map((d) => `<div class="decision"><p class="q">${md(d.question)}</p>
    <p class="chips"><span class="chip yes">✓ ${esc(d.chosen)}</span>${(d.options ?? []).map((o) => `<span class="chip no">${esc(o)}</span>`).join('')}</p>
    ${d.by || d.why ? `<p class="why">${d.by ? `${esc(L.chosen)} ${esc(L.by)} <b>${esc(d.by)}</b>` : ''}${d.by && d.why ? '. ' : ''}${d.why ? md(d.why) : ''}</p>` : ''}</div>`).join('');
  const sc = c.scope ?? {};
  const commits = (sc.commits ?? []).map(commit);
  const files = sc.files ?? [];
  const pr = sc.pr && (sc.pr.match(/github\.com\/([^/]+\/[^/]+)\/pull\/(\d+)/) ?? null);
  const kv = [
    [L.pr, sc.pr && (pr ? `<b>#${pr[2]}</b> <span class="muted">${esc(pr[1])}</span>` : esc(sc.pr))],
    [L.branch, sc.branch && `<code>${esc(sc.branch)}</code>`],
    [counted(L.commits, commits.length), commits.length && commitsHtml(commits, L)],
    [counted(L.files, files.length), files.length && filesHtml(files, L)],
  ].filter(([, v]) => v);
  const card = (label, body, icon) => body ? `<div class="card"><h4>${ICON[icon] ?? ''}${esc(label)}</h4>${body}</div>` : '';
  const people = c.people?.length && `<dl class="people">${c.people.map((p) => `<dt>${esc(p.role)}</dt><dd>${esc(p.name)}</dd>`).join('')}</dl>`;
  const source = c.source?.length && `<ul class="source">${c.source.map((x) => `<li><span class="pill">${esc(x.kind)}</span>${md(x.ref)}${x.note ? `<span class="muted">${md(x.note)}</span>` : ''}</li>`).join('')}</ul>`;
  const dl = (rows) => `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>`;
  // A big scope would stretch the side column far past the story; it gets a full-width card below instead.
  const big = commits.length > 3 || files.length > LIMIT;
  const scope = kv.length && !big && dl(kv);
  const wide = kv.length && big && `<div class="card wide"><h4>${ICON.shipped}${esc(L.shipped)}</h4><div class="scope-cols">${dl(kv.filter(([k]) => !k.startsWith(L.files)))}${dl(kv.filter(([k]) => k.startsWith(L.files)))}</div></div>`;
  const extra = (c.extra ?? []).map((x) => block(x.label, `<p>${md(x.text)}</p>`)).join('');
  const open = [block(L.risks, ul(c.risks)), block(L.followups, ul(c.followups)), block(L.questions, ul(stillOpen.map(([code, q]) => openLine(code, q, L))))].join('');
  const evidence = c.evidence ?? [];
  return `<section class="sec ctx" id="context"><h2>${esc(L.context)}</h2>
<div class="ctx-grid"><div class="ctx-main">
${block(L.background, c.background && `<p>${md(c.background)}</p>`)}
${block(L.reason, c.reason && `<p>${md(c.reason)}</p>`)}

${block(L.verification, ul(c.verification, 'ticks'))}
${block(L.unchanged, ul(c.unchanged, 'ticks'))}
${block(L.answered, ul(answered.map(([code, q]) => answerLine(code, q)), 'ticks'))}
${extra}
</div><aside class="ctx-side">
${card(L.people, people, 'people')}${card(L.source, source, 'source')}${card(L.shipped, scope, 'shipped')}${card(L.rollback, c.rollback && `<p>${md(c.rollback)}</p>`, 'rollback')}
</aside></div>
${block(L.decisions, decisions)}
${wide || ''}
${open ? `<div class="open"><h3>${ICON.open}${esc(L.open)}</h3><div class="open-grid">${open}</div></div>` : ''}
${evidence.length ? `<div><h3>${ICON.evidence}${esc(L.evidence)}</h3><div class="evidence">${evidence.map((e) => `<figure><img src="${esc(e.file)}" alt=""><figcaption>${md(caption(e))}</figcaption></figure>`).join('')}</div></div>` : ''}
</section>`;
}

function html(lang, mode) {
  const L = labels(lang);
  const h = entry.head[lang];
  const n = entry.sections.length;
  const eyebrow = [entry.project, entry.module].filter(Boolean).map(esc).join(' · ');
  const badge = `<span class="badge t-${entry.type}">${esc(L.types[entry.type])}</span>`;
  const number = (i) => String(i + 1).padStart(2, '0');
  // A proposal shows what is planned: nothing is new yet, and a pair is today beside the proposal.
  const planned = entry.type === 'proposal';
  const role = (s) => [s.text[lang].role, s.tag ?? (s.kind === 'single' && !s.text[lang].role && !planned ? L.now : '')].filter(Boolean).map(esc).join(' · ');
  const flow = ['feature', 'proposal'].includes(entry.type) && n > 1
    ? `<nav><h3>${esc(L.flow)}</h3>${entry.sections.map((s, i) =>
      `<div><b>${number(i)}</b><span>${md(s.text[lang].title)}</span><strong>${role(s)}</strong></div>`).join('')}</nav>` : '';
  const sections = entry.sections.map((s, i) => {
    const t = s.text[lang];
    const top = `<div class="index"><b>${number(i)} / ${n}</b>${role(s)}<small>${esc(entry.project)}</small></div>
      <h2>${md(t.title)}</h2>${t.where ? `<p class="where">${md(t.where)}</p>` : ''}`;
    // Older bilingual guides put a coded request at the end of the instructions.
    const steps = [...(t.steps ?? [])];
    const legacyAsk = /^(?:Please confirm|Mohon konfirmasi) \([^)]+\):/i.test(steps.at(-1)) ? steps.pop() : '';
    const notes = `${t.bullets?.length ? `<ul class="changes">${t.bullets.map((b) => `<li>${md(b)}</li>`).join('')}</ul>` : ''}`
      + (steps.length ? `<div class="instructions"><h3>${esc(planned ? L.planned : L.steps)}</h3><ol class="steps">${steps.map((b) => `<li>${md(b)}</li>`).join('')}</ol></div>` : '')
      + (legacyAsk ? `<aside class="ask">${md(legacyAsk)}</aside>` : '')
      + (t.confirm ? `<aside class="ask"><b>${esc(L.confirm)}</b> · ${md(t.confirm)}</aside>` : '');
    const wrap = (body) => `<section class="sec sec-${s.kind}" id="s${i + 1}">${top}${body}${notes}</section>`;
    const fig = (src, tag, cls) => `<figure class="shot">${tag ? `<figcaption class="tag ${cls}">${esc(tag)}</figcaption>` : ''}<img src="${esc(src)}" alt=""></figure>`;
    if (s.kind === 'pair') return wrap(`<div class="pair">${fig(s.before, planned ? L.current : L.before, 'b')}${fig(s.after, planned ? L.proposed : L.after, 'a')}</div>`);
    if (s.kind === 'single') return wrap(fig(s.shot));
    if (s.kind === 'questions') return wrap(t.questions.map((q) => `<article>
      <b>${esc(q.code)}</b><div><strong>${md(q.question)}</strong>
      <div>${esc(L.current)} · ${md(q.current)}</div>
      ${q.recommendation ? `<div><b>${esc(L.recommend)}</b> · ${md(q.recommendation)}</div>` : ''}</div>
      <div class="answer">${esc(L.answer)}${(q.options ?? []).map((o) => `<div>□ ${md(o)}</div>`).join('')}</div></article>`).join(''));
    const cols = t.columns ?? [L.where, L.before, L.after];
    const rows = t.rows.map((r) => `<tr>${r.map((c, j) => `<td class="${cols.length === 3 ? ['', 'o', 'n'][j] : ''}">${md(c)}</td>`).join('')}</tr>`).join('');
    const worksheet = cols.length === 4 && /^(code|kode)$/i.test(cols[0]);
    return wrap(`<table class="${worksheet ? 'worksheet' : ''}"><thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`);
  }).join('\n');
  const cL = labels(entry.context?.lang ?? langs[0]);
  const ctx = withContext && entry.context ? contextHtml(cL) : '';
  return `<!doctype html><html lang="${esc(lang)}"><head><meta charset="utf-8"><base href="${pathToFileURL(entryDir + '/').href}">
<title>${esc(titleText(h.title))}</title><style>${readFileSync(join(here, 'style.css'), 'utf8')}:root { --page-w: ${WIDTH}px; }</style></head>
<body class="${mode}"><div class="page">
<div class="cover" id="cover"><header class="head"><div><p class="eyebrow">${badge}${eyebrow}</p><h1>${titleHtml(h.title)}</h1></div>
<div class="meta"><b>${esc(fmtDate(entry.date, lang))}</b>${h.meta ? `<br>${md(h.meta)}` : ''}</div></header>
${h.summary?.length ? `<div class="summary">${h.summary.map((c) => `<div><b>${esc(c.label)}</b><span>${md(c.text)}</span></div>`).join('')}</div>` : ''}
${flow}
${h.footer ? `<p class="footnote">${md(h.footer)}</p>` : ''}</div>
${sections}
${h.footer ? `<footer class="foot">${md(h.footer)}</footer>` : ''}
${ctx}
</div></body></html>`;
}

// README.md: the backtrack record, readable on the forge without rendering anything.
function readme() {
  const lang = entry.context?.lang ?? langs[0];
  const L = labels(lang);
  const h = entry.head[lang] ?? entry.head[langs[0]];
  const tl = (lang in entry.head) ? lang : langs[0];
  const plain = (s) => String(s ?? '');
  const out = [`# ${titleText(h.title)}`, '',
    `${entry.date} · ${L.types[entry.type]}${entry.project ? ` · ${entry.project}` : ''}${entry.module ? ` / ${entry.module}` : ''}`, '',
    '<!-- Generated by report-changelog from changelog.json. Edit the JSON and re-render. -->', ''];
  for (const c of h.summary ?? []) out.push(`- **${c.label}:** ${plain(c.text)}`);
  out.push('', `## ${L.context}`, '');
  const sc = entry.context?.scope ?? {};
  const fold = (title, lines) => lines.length > LIMIT
    ? ['', `<details><summary>${title}</summary>`, '', ...lines, '', '</details>']
    : ['', `${title}:`, '', ...lines];
  const scopeMd = () => [
    ...[sc.pr && `- ${L.pr}: ${sc.pr}`, sc.branch && `- ${L.branch}: \`${sc.branch}\``].filter(Boolean),
    ...(sc.commits?.length ? fold(counted(L.commits, sc.commits.length), sc.commits.map(commit).map((x) => `- \`${x.sha}\`${x.subject ? ` ${x.subject}` : ''}`)) : []),
    ...(sc.files?.length ? fold(counted(L.files, sc.files.length), sc.files.map((f) => `- \`${f}\``)) : []),
  ].join('\n');
  for (const [k, v] of contextRows(L)) {
    if (v === SCOPE) { out.push(`**${k}**`, '', scopeMd(), ''); continue; }
    const text = v.replace(/<li>/g, '\n- ').replace(/<b>(.*?)<\/b>/g, '**$1**').replace(/<code>(.*?)<\/code>/g, '`$1`')
      .replace(/<\/?(ul|li)>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
    out.push(`**${k}**${text.startsWith('\n') ? text : ` ${text}`}`, '');
  }
  const evidence = entry.context?.evidence ?? [];
  if (evidence.length) {
    out.push(`### ${L.evidence}`, '');
    for (const e of evidence) out.push(`![${plain(e.what)}](${e.file})`, '', `_${caption(e)}_${e.thread ? ` · ${e.thread}` : ''}`, '');
  }
  out.push(`## ${L.changes}`, '');
  entry.sections.forEach((s, i) => {
    const t = s.text[tl] ?? s.text[langs[0]];
    out.push(`### ${i + 1}. ${plain(t.title)}`, '');
    if (t.role) out.push(`**${plain(t.role)}**`, '');
    if (t.where) out.push(plain(t.where), '');
    if (s.kind === 'pair') out.push(`| ${entry.type === 'proposal' ? L.current : L.before} | ${entry.type === 'proposal' ? L.proposed : L.after} |`, '|---|---|', `| ![](${s.before}) | ![](${s.after}) |`, '');
    if (s.kind === 'single') out.push(`![](${s.shot})`, '');
    if (s.kind === 'table') {
      const cols = t.columns ?? [L.where, L.before, L.after];
      out.push(`| ${cols.join(' | ')} |`, `|${cols.map(() => '---').join('|')}|`, ...t.rows.map((r) => `| ${r.map((c) => plain(c).replace(/\|/g, '\\|')).join(' | ')} |`), '');
    }
    for (const b of t.bullets ?? []) out.push(`- ${plain(b)}`);
    (t.steps ?? []).forEach((b, j) => out.push(`${j + 1}. ${plain(b)}`));
    if (t.bullets?.length || t.steps?.length) out.push('');
    if (t.confirm) out.push(`**${L.confirm}** · ${t.confirm}`, '');
    if (s.kind === 'questions') for (const q of t.questions) {
      out.push(`#### ${q.code} · ${q.question}`, '', `${L.current} · ${q.current}`, '');
      if (q.recommendation) out.push(`${L.recommend} · ${q.recommendation}`, '');
      out.push(`**${L.answer}**`, '', ...(q.options ?? []).map((o) => `- [ ] ${o}`), '');
    }
  });
  if (h.footer) out.push(`_${plain(h.footer)}_`, '');
  return out.join('\n');
}

async function launch() {
  const require = createRequire(join(process.cwd(), 'noop.js'));
  let pw;
  for (const name of ['playwright-core', 'playwright']) { try { pw = require(name); break; } catch {} }
  if (!pw) fail([`playwright-core not found from ${process.cwd()}: run "npm i playwright-core" in this folder (no browser download needed)`]);
  if (process.env.CHROME_PATH) return pw.chromium.launch({ executablePath: process.env.CHROME_PATH });
  try { return await pw.chromium.launch({ channel: 'chrome' }); } catch {}
  const cache = join(homedir(), 'Library/Caches/ms-playwright');
  const shells = existsSync(cache) ? readdirSync(cache).filter((d) => d.startsWith('chromium_headless_shell-')).sort() : [];
  for (const d of shells.reverse()) {
    const dir = join(cache, d);
    const sub = readdirSync(dir).find((x) => x.startsWith('chrome-headless-shell'));
    if (sub) return pw.chromium.launch({ executablePath: join(dir, sub, 'chrome-headless-shell') });
  }
  fail(['no Chrome found: install Google Chrome or set CHROME_PATH']);
}

function fail(msgs) { console.error(msgs.map((m) => `✗ ${m}`).join('\n')); process.exit(1); }

const record = readme();
const screens = Object.fromEntries(langs.map((lang) => [lang, html(lang, 'album')]));
if (errors.length) fail(errors);
writeFileSync(join(entryDir, 'README.md'), record);
const browser = await launch();
const warnings = [];
const written = [join(entryDir, 'README.md')];
const name = (ids) => ids.map((id) => id.startsWith('cover') || id.startsWith('context') ? id : id.slice(1)).join('-');
for (const lang of langs) {
  const dir = join(entryDir, 'out', lang);
  mkdirSync(join(dir, 'album'), { recursive: true });
  const base = `${entry.slug}-${lang}`;
  const screen = screens[lang];
  writeFileSync(join(dir, `${base}.html`), screen);
  const page = await browser.newPage({ viewport: { width: WIDTH, height: 900 }, deviceScaleFactor: 1.5 });
  await page.goto(pathToFileURL(join(dir, `${base}.html`)).href, { waitUntil: 'load' });
  // Stack a pair whose shots would shrink side by side, then measure every shot and every block.
  const { small, blocks } = await page.evaluate(({ SHOT_DPR, PAIR_SCALE, PAGE_H }) => {
    const shown = (img) => img.getBoundingClientRect().width / (img.naturalWidth / SHOT_DPR);
    for (const pair of document.querySelectorAll('.pair')) if ([...pair.querySelectorAll('img')].some((i) => shown(i) < PAIR_SCALE)) pair.classList.add('stack');
    // Fit tall single screenshots in the space left by the copy. Never trim pixels.
    for (const img of document.querySelectorAll('.sec-single img')) {
      const section = img.closest('section');
      if (section.offsetHeight > PAGE_H) section.classList.add('dense');
      const excess = img.closest('section').offsetHeight - PAGE_H;
      if (excess > 0) img.style.width = Math.min(img.width, Math.ceil(Math.max(img.naturalWidth / SHOT_DPR * PAIR_SCALE,
        img.width * (img.height - excess - 4) / img.height))) + 'px';
    }
    // Pack context groups, worksheet rows, and guide entries without splitting a row.
    for (const root of document.querySelectorAll('#cover, .sec-table, .sec-questions, #context')) {
      if (root.offsetHeight <= PAGE_H) continue;
      const selector = root.id === 'cover' ? 'nav > div, .footnote'
        : root.id === 'context' ? ':scope > :not(h2)'
        : root.querySelector('table') ? 'tbody > tr' : 'article';
      const units = [...root.querySelectorAll(selector)];
      if (!units.length) continue;
      const template = root.cloneNode(true);
      template.querySelectorAll(selector).forEach((e) => e.remove());
      template.querySelectorAll('.instructions, .changes, .ask').forEach((e) => e.remove());
      const tail = [...root.querySelectorAll('.instructions, .changes, .ask')];
      for (const e of [...units, ...tail]) e.remove();
      let part = root;
      let count = 1;
      const append = (e) => {
        const parent = e.matches('tr') ? part.querySelector('tbody')
          : selector.startsWith('nav') && !e.matches('.footnote') ? part.querySelector('nav') : part;
        parent.append(e);
      };
      for (const e of [...units, ...tail]) {
        append(e);
        if (part.offsetHeight <= PAGE_H || e === units[0]) continue;
        const next = template.cloneNode(true);
        next.id = root.id + '-' + ++count;
        part.after(next);
        part = next;
        append(e);
      }
    }
    const small = [...document.querySelectorAll('.shot img')].map((i) => [i.closest('section, .cover').id, i.getAttribute('src'), shown(i)]);
    const blocks = [...document.querySelectorAll('.cover, section.sec')].map((e) => {
      const r = e.getBoundingClientRect();
      return { id: e.id, x: r.x, y: r.y + scrollY, width: r.width, height: r.height };
    });
    return { small, blocks };
  }, { SHOT_DPR, PAIR_SCALE, PAGE_H });
  // Let Chrome repaint the restacked layout first, or a full-page capture repeats stale tiles.
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
  for (const [id, src, k] of small) if (k < MIN_SCALE) errors.push(`${lang} ${id}: ${src} shows at ${Math.round(k * 100)}% of its captured size; crop it in capture.mjs to the part that changed`);
  // Pack the blocks in order into pages. A section with "break": true, and the context, start a new page.
  const forced = new Set([...entry.sections.flatMap((s, i) => s.break ? [`s${i + 1}`] : []), 'context']);
  const pages = [];
  for (const b of blocks) {
    const last = pages.at(-1);
    if (last && !forced.has(b.id) && last.height + b.height <= PAGE_H) { last.blocks.push(b); last.height += b.height; }
    else pages.push({ blocks: [b], height: b.height });
  }
  // Gate 4: a screen section fits on one page, so its screenshots never split across PDF pages.
  for (const b of blocks) {
    const shot = ['single', 'pair'].includes(entry.sections[Number(b.id.slice(1)) - 1]?.kind);
    if (!shot && b.height > PAGE_H) errors.push(`${lang} ${b.id}: split the content to fit a ${PAGE_H}px page`);
    if (shot && b.height > PAGE_H) (withPdf ? errors : warnings).push(`${lang} ${b.id}: ${Math.round(b.height)}px is taller than a ${PAGE_H}px page; crop its screenshots in capture.mjs or split the section`);
  }
  if (!args.includes('--no-png')) {
    for (const [i, p] of pages.entries()) {
      const [first, last] = [p.blocks[0], p.blocks.at(-1)];
      const file = join(dir, 'album', `${String(i + 1).padStart(2, '0')}-${name(p.blocks.map((b) => b.id))}.png`);
      // Round inward in the padding so fractional device pixels cannot pick up the next header.
      await page.screenshot({ path: file, fullPage: true, clip: { x: first.x, y: Math.ceil(first.y), width: first.width, height: Math.floor(last.y + last.height) - Math.ceil(first.y) - 1 } });
      written.push(file);
    }
  }
  if (withPdf) {
    await page.evaluate((starts) => {
      document.body.classList.add('pdf');
      for (const id of starts) document.getElementById(id).classList.add('page-start');
    }, pages.slice(1).map((p) => p.blocks[0].id));
    await page.addStyleTag({ content: `@page { size: ${WIDTH}px ${PAGE_H}px; margin: 0; }` });
    const file = join(dir, `${base}.pdf`);
    await page.pdf({ path: file, preferCSSPageSize: true, printBackground: true });
    written.push(file);
  }
  await page.close();
}
await browser.close();
for (const w of warnings) console.warn(`! ${w}`);
if (stillOpen.length) console.log(`? still open: ${stillOpen.map(([code]) => code).join(', ')}`);
if (errors.length) fail(errors);
console.log(written.map((f) => `✓ ${f}`).join('\n'));
