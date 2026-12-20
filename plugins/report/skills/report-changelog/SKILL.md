---
name: report-changelog
description: Build a before/after report of a change to an app (copy, UI, bug fix or new feature), or a proposal that asks a stakeholder to confirm a change before it is built, and file it in the project as a changelog entry. Use when a change or release needs explaining to a stakeholder, when a planned change needs their confirmation or answers first, when the user asks for a before/after or a changelog, or when tracing why something changed. A report from computed data is report-web (scrolling) or report-deck (paged).
---

# Report changelog

An **entry** is one folder in the project, `docs/changelog/<date>-<slug>/`: a `changelog.json`, the `capture.mjs` that took the screenshots, the `shots/`, the `evidence/` the request came with, and a generated `README.md`. The JSON is the single source of truth. `references/render.mjs` turns it into the outputs in seconds, so a language, a page break or a wording fix is a re-render and never a hand edit of HTML. The layout and every field are in `references/entry.md`.

Two readers, two records. The **outputs** go to the stakeholder and show only the project update: what changed, where, and what did not. The **context** is the repository's backtrack record, with its evidence: it always lives in `changelog.json` and the generated `README.md`, and reaches an output only when the user asks for it with `--context`.

## What the project provides

The project's agent doc names these, or you add them:

- the app URL and how to start it;
- a seeded login for each role a report shows, with the permissions that role's screens need;
- the **seed**: one command that builds a record in each state a screen needs and prints their ids, and one that removes them, so a capture never edits real rows and leaves none behind;
- `playwright-core` installed somewhere the scripts can run from (a dev dependency, or the scratchpad);
- the reader's languages, e.g. "PIC reports: Indonesian; app text stays English".

Done when each is a line in the agent doc. Ask the user for the languages the first time; the rest you can find and then write down.

## Steps

### 1. Open the entry

Classify the change as the entry's `type`: `copy`, `ui`, `fix`, `feature` or `proposal`. It shows as a badge on the cover, and it decides the sections: a feature has no "before" and shows where to find it and how to use it; a fix's "before" shows the wrong behaviour; a proposal comes before the build and shows today beside what is planned, as diagrams or mockups saved in the entry, then asks its questions in a `questions` section. A proposal skips steps 2 and 3 unless it shows today's screens.

An entry that continues an earlier one (a proposal's follow-up, the feature a proposal led to) names it in `context.follows` and records each answer received since in `context.answers`. The questions then carry from entry to entry; `references/entry.md` has the rules. Create the folder, copy `references/example.json` in as `changelog.json`, and fill `context` from what the conversation, ticket and user have said so far: background, reason, source (the request and this session or thread), people. Save the **evidence**: copy every image the user attached that shows the request, the bug or a decision (a chat screenshot, an error page, what the PIC saw) into `evidence/` under a name that says what it is, and describe each in `context.evidence`; `references/entry.md` says where attachments live and when to keep them out of git. List every screen the change touches: search for each string or component you will change and follow it to every page that renders it.

Done when the screen list covers every file that renders a changed string, every attached image that shows the request, bug or decision is in `evidence/`, every context field holds something the user or a source said, with fields nobody supplied left out, and every question the followed entry left open is asked again here or has its answer in `context.answers`.

### 2. Capture the before

Copy `references/capture.mjs` into the entry and fill in `LOGINS` and `SEED` from the agent doc and one `SCREENS` entry per screen: the role that opens it, the seeded record it shows, its path, the action that brings it into the state to show, the element to crop, and the text that proves the crop holds the change. A state the seed does not build yet goes into the seed first, so every later capture shows it again; a project with no seeder gets the entry's own `seed` file. The script refuses a screen that names no seed. App screens keep the template's 1440 px viewport; a printed document (an invoice, a PDF template rendered to HTML) gets its paper size in `viewport`, so the shot shows the page as it prints. Run `node capture.mjs before` before your first edit. If the before state is already gone, run it against a worktree checked out at the parent commit.

Done when `shots/before/` has one PNG per screen and the script exited 0.

### 3. Change, then capture the after

Make the change. Run `node capture.mjs after` with the same script, viewport and seeded records, so each pair differs only by the change. A feature captures its new screens here as `single` sections.

While the owner is still directing the screens, each further change repeats this step alone: recapture the screens it touched and stop there. Steps 4 to 6 run once, from the final captures, when the owner asks for the report or says the screens are settled; a later request to refresh the report runs them once more.

Done when every before has an after of the same name, and every crop passed its text check, and the raw PNGs show complete labels and clean edges. For clipped tables, capture the relevant columns or widen the viewport. For a modal, locate its inner panel and check the bottom edge for backdrop pixels.

### 4. Write the copy

Fill `head` and each section's `text` for every language in `langs`: a title, at most three summary points, a section per screen with its breadcrumb and bullets, one `table` section for wording no screenshot shows, and a footer that says what did not change. The footer is the line a PIC looks for. The app's own words stay in the app's language in every locale, in `**bold**`.

Order feature screens by task and name the acting role at each handoff. Separate requests for confirmation from instructions. For several decisions, use the coded questions in `references/entry.md`.

Done when every language covers every section in the same order and each coded prompt matches its question.

### 5. Render and look

From a folder with `playwright-core`:

```sh
node <skill>/references/render.mjs docs/changelog/<entry> [--pdf] [--context]
```

It inlines `references/style.css`; to match the product, change only its palette tokens. It always writes the entry's `README.md`, and for each language `out/<lang>/album/`: the cover and the sections packed in order into **pages**, one image each, about 1930px wide and at most about 2970px tall, a size a chat app sends sharp as one album. A section with `"break": true` starts a new page; use it where a new flow begins. `--pdf` prints the same pages, one per PDF page, so the PDF reads exactly like the album; add it when the user asks for one, or when the report runs past four sections. Add `--context` only when the user asks for it: it appends the context and the evidence as the last pages.

A pair sits side by side when both shots keep their size there, and stacks otherwise. The render fails when a screenshot shows below half its captured size, and, with `--pdf`, when a screen section is taller than a page: crop the shot in `capture.mjs` (a tighter `locate`, or `clipUntil`) or split the section.

Read every album image; the PDF pages are the same pages.

Done when the render exits 0 and you have seen every album image.

### 6. File it

Open the PR first, then fill `context.scope` (PR, branch, commits, files), `verification`, `decisions` with who chose what over what, `unchanged`, `risks` and `rollback`, and re-render. Add the changelog line from `references/entry.md` and `docs/changelog/*/out/` to `.gitignore`. Commit the entry as its own docs commit on the change's branch, and link the entry folder from the PR body. A proposal has no pull request yet: commit its entry on the branch the planning happens on and leave `scope` out.

Done when the entry and the changelog line are committed on the branch and the PR body, when there is a pull request, links the entry.

### 7. Hand over

Give the user the paths: the album folder per language and the PDF. Tell them to send the album images as photos, in order, and the PDF as a document. Name the questions still open, which the render prints as `? still open`.

When an answer comes back, record it in `context.answers` with who gave it and when, and re-render: the record then lists it as answered.

If the stakeholder later asks why, who decided, or for evidence, answer from the entry's `README.md` and `evidence/`, or re-render with `--context` if the user wants it as a file.

Done when the user has the paths for every language and output, and the codes of the questions still open.
