---
name: selfcare
description: Keep the personal-care journal in the selfcare repo and decide from evidence. Assess a hair, skin or supplement concern into observations and tests, pick one product per routine step with an evidence card (ingredient list, active, study type, fit, conflicts), file reports, photos and labels in a dated log, and review each trial on its check date. Use when the user describes a body-care concern, asks which product or supplement to use or whether one suits them, reports how a routine is going, sends a hair, skin or label photo, or a trial is due. Whether a price or discount is real is deal-check; reading a video is video-context.
project: selfcare
---

# Selfcare

A product earns its place in a routine when four things hold: the concern is a recorded **observation**, the formula was read and not only claimed, nothing already in the routine works against it, and a **trial** showed it on this body. Stars and sold counts prove none of them. Every run leaves a dated entry in the **log**; the reply summarises what was filed.

## Steps

### 1. Recall

Read `profile.md`, `INDEX.md` and the area's `routine.md`, then run `grep -ril "<topic words>" log/ areas/ trials/` and read every hit. The journal is the starting point: a question it answers is not asked again, and a product it already judged is extended in its own file.

Done when you can name the area (a folder under `areas/`, or a new one), the observations that bear on the request with their status, and the trial running in that area, if any.

### 2. Branch

Run every branch the message triggers, in this order, then finish with step 3.

| Branch | The message |
|---|---|
| **Log** | reports a result, a reaction, a purchase or a habit, or carries a photo or a label |
| **Review** | asks whether something is working, or `INDEX.md` shows a running trial at or past its check date |
| **Assess** | raises a concern that no `confirmed` observation explains, or opens a new area |
| **Pick** | asks which product for a step, whether a named product suits them, or to compare products |

### Log

1. Save what was sent, by `references/photos.md`: a photo to `photos/<area>/`, a label to `sources/labels/`, a `video-context` bundle to `sources/video/`. Open each image before naming it, and write what it shows and what it cannot show.
2. Append to `log/<YYYY-MM>.md` under a `## <today>` heading: what was reported, in the user's words where the wording matters; each observation with its status; each file saved. Earlier entries stay as written: a correction is a new entry that names the date it corrects.
3. Carry the entry forward into the lines it changes in `profile.md`, a product file or a trial. A label fills the product's `ingredients` and reruns its `conflicts` field.

Done when every file the entry names exists on disk and no line of `profile.md` contradicts the entry.

### Review

1. Gather the trial file, the log entries since its `start`, the baseline photos, and new photos or counts taken the way the trial's `measure` says. When the measure is missing, ask for it in the exact words of `references/photos.md` and end the branch there.
2. Compare like with like: same view, same state, same light. Then read the log for side effects the measure does not cover.
3. Write the result and a verdict in the trial file: `keep`, `adjust` (name the change, which becomes the next trial) or `drop`. A `bundle` trial's verdict speaks for the bundle as a whole.
4. Carry it forward: the product's `status`, `routine.md`, and each observation the result confirmed or overturned.

Done when the trial is `done` with a verdict, or the reply names the one photo or count still needed.

### Assess

Assess ends at tests. Products belong to Pick.

1. Write each observation in the message or its photos on its own line, with a status.
2. Check the area's red flags in `references/safety.md`. A match leads the reply, with the kind of clinician to see.
3. List the explanations that fit the observations, and for each pair the cheapest test that separates them: a photo taken a set way, a count, a label, a week of one changed habit. Tests that cost nothing come before products.
4. Ask what neither a test nor the journal can answer: five questions at most, each with why it matters.
5. File the observations and explanations in `profile.md` and the log, and each test as a planned trial or an open question.

Done when every observation has a status, and every explanation is marked `likely` or `possible` beside the test that would settle it.

### Pick

One routine step per run: the step the user named, else the first step of the area with no product behind it. The reply names the step that comes next.

1. **Brief.** From the journal: the observations and the goal this step serves, what the user owns for it, and the budget with its unit (per product, per month, or in total). A budget given without a unit takes the unit of the question it answered; with no question behind it, ask.
2. **Candidates.** Three to five from official stores in the user's country. What the user owns comes first, then any product they named.
3. **Evidence card** for each candidate, by `references/evidence.md`: ingredients, active, evidence, fit, conflicts, reviews, price. Read `references/sources.md` before the first fetch. Each value names the page or label it came from; a value with no source reads `not found`.
4. **Verdict** by the gates in the same file: `keep`, `buy`, `wait` or `skip`, and `firm` or `provisional`. A provisional verdict names what would make it firm.
5. **File.** The pick gets `areas/<area>/products/<slug>.md` from `templates/product.md`, and each rejected candidate a line with its reason under "Considered instead". `routine.md` gains the step, marked planned until the product is in use.
6. **Trial.** A pick that changes the routine gets a planned trial from `templates/trial.md`: the one change, the measure, the length. An area runs one trial at a time, so this one starts when the running one is reviewed.

Done when all seven fields of every card hold a sourced value or `not found`, every `firm` verdict rests on a read ingredient list and on a goal or an observation better than `reported`, and every change to the routine has a trial.

### 3. File and reply

1. Run `python3 scripts/check.py --write-index` and fix what it reports. Done when it exits 0.
2. Commit as `<area>: <what changed>`. The repository holds health notes and has no remote: adding one or pushing waits for the user's word.
3. Reply in this order: the finding or the pick, what is provisional and what would settle it, then the one next thing to do or send.
4. When a trial gained a check date this run, offer one scheduled check-in on that date (`schedule_task`), and create it on a yes.

## Observation status

Every observation is written with one status and the date of the log entry it rests on:

- `reported`: the user said it, from memory or feel.
- `photographed`: a photo on file shows it. Name the file.
- `confirmed`: a test named in the log gave a readable result, or a clinician said so.

A status rises only through a new log entry. An explanation built on observations stays `likely` or `possible` until one of them is `confirmed`.
