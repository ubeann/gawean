---
name: ui-slice
description: Rebuild or polish one page or flow of an existing app as a slice, which is one thread and one pull request built in units the owner sees one at a time. Use when improving an app's UI page by page, when the owner names the next page or part to improve, when the owner accepts a UX audit's fixes, when the screens of a feature still on its branch need polish, or when a redesign is split by flow. Setting the direction and DESIGN.md is design-direction; auditing a flow without changing it is ux-behaviour-audit; a stakeholder's before and after album is report-changelog; screens for a product with no UI yet are the impeccable skill.
---

# UI slice

A **slice** is one page or flow of an existing app, rebuilt or polished as one pull request in one thread. It is built in **units**: one part of the page each (the header, the filter card, the table, the states), small enough that the owner looks at it and answers in a minute. Every unit passes a **gate** before it closes, a **cold review** tries to break the slice before it ships, and a **record** in the repository holds what was decided.

The steps are written down because they fade when they live in a conversation. In one product's pass, nine slices ran in one thread for seven days. The drift count and the audit ran on the first three slices and never again, the review ran only when the owner retyped the request, and five pages merged with no eyes on them but the builder's. The reviews that did run had found a page crash, two regressions and a pairing flaw.

`<skill-dir>` below is the folder holding this file.

## What the project provides

The project's agent doc names these, or you add them:

- the **picture tool**: one command that draws every state of a page on invented data at the check widths, and compares two runs. A project without one gets it as its first slice, before any page changes;
- `PRODUCT.md` and `DESIGN.md`, which the `design-direction` skill writes;
- the check command CI runs;
- the **index**: the plan file that lists the slices in order, and the folder their records go in;
- the **cold reviewer**: the model or agent that reviews, and the one that stands in when it cannot run;
- the **ship grant** in the owner's words (what may happen without a further yes: push, open the draft, merge on green, start the next slice), or "none".

Done when each is a line in the agent doc. The ship grant is the owner's line: offer the wording once and write down their answer.

## Steps

### 1. Open the slice

A thread holds one slice. In a thread that has already shipped one, give the next-thread brief of step 8, and continue here only when the owner says so.

Start the branch from the default branch's head in the thread's own checkout and do the work there, with the edit tools. The scratchpad holds throwaway files, and a second worktree only for reading a base commit. Copy `references/template.md` into the records folder as the slice's record, fill its Task line with the one task the slice serves, and add the slice's row to the index.

A **joined slice** polishes the screens of a feature that is still on its own branch, with its pull request open or not yet opened. It stays on that branch and in the thread that built the feature: its units are commits on top of the feature's, its record and index row are committed there, and **before** is the feature's screens as they stand. Every later step runs as written.

Done when the branch starts at the default branch's head, or is the feature's branch for a joined slice, and the index links a record whose Task line is filled.

### 2. Show the page and take the brief

Draw every state of the page as it is today with the picture tool and keep the set as **before**. Show the owner one sheet in chat with the page's parts numbered and named. Run the `ux-behaviour-audit` skill on the slice's task and show its report.

Then propose the units in build order: the part that shapes the others first, the page's states and the removal of what it no longer uses last. Place every audit finding in a unit. Ask in one message for what only the owner has:

- the **brief**: their instruction, references and assets. A reference gets one job, as in `design-direction`, and reference links go through `moodboard`;
- each decision that shapes every unit after it (one column or two, what leaves the page), with your recommendation;
- the **pace**: `unit` stops after each unit's report, for a page the owner directs part by part; `slice` builds the agreed units in order and stops only at a decision that is the owner's.

Done when the record lists the units, every audit finding is placed in a unit, declined by the owner or written under Open, and the owner has answered the pace and each shaping decision or handed it to your recommendation.

### 3. Build a unit

Build from `DESIGN.md`, `PRODUCT.md` and the brief. When the owner asks to explore, or the unit's layout has no settled answer, draw two or three options on the real page in one sheet, recommend one, and build the owner's pick.

Use the shared components, and move a part into them when a second page needs it. Remove what the unit replaces in the same commit: the old markup, its styles, its copy keys. Write copy in every language the app ships. Add the unit's new states to the picture tool's scenarios.

Done when the part renders in every state it has (loading, empty, failed, its longest value, a missing value, each language) and a search finds no caller of what it replaced.

### 4. Gate the unit

Fill the unit's row in the record, one result per cell with its number:

| Cell | Passes when |
|---|---|
| Check | the project's check command exits 0 |
| Pictures | every state has an after, compared against before only this unit's pictures moved, and you have looked at each one that moved |
| Sweep | no sideways scroll and no overlap at any check width or at the smallest window |
| Drift | the drift count of `design-direction` (its step 6) on the unit's screens is within budget |
| Faults | each hard moment is tried by hand or by a test: a read that fails, a cancel, a save that fails, an empty list, the longest value, a missing value, the second language |

A check you run a second time from the scratchpad becomes a target of the picture tool or the check command, in its own commit, before the unit closes.

Done when every cell of the row holds a result, and each failure is fixed or is a line under Open with its reason.

### 5. Report the unit

Commit the unit together with its record row. Report it in chat in the shape `references/record.md` gives: the before and after pair, what changed, the gate row, the decisions the owner can overrule, and what went to Open.

Then follow the pace. At `unit`, stop for the owner's answer. At `slice`, start the next unit, and stop only for a decision that is the owner's.

Done when the report is in chat with its pictures and the unit is committed.

### 6. Cold review

When the last unit has passed its gate, hand the slice to the project's cold reviewer with `references/review-brief.md` filled in: a reviewer who did not see it made, edits nothing, and tries to break it. A unit that changes behaviour beyond the look (a backend call, authentication, what an export writes) gets its own cold review when it closes.

When the named reviewer cannot run (no credit, no access), the stand-in runs the same brief, and the record says which one reviewed. Fix every high finding. Fix each medium one or take the owner's waiver. A re-check is a new review that gets the earlier findings. Write the result into the record's Review section.

Done when the record names the reviewer and the count of findings, no high finding is open, and every other finding is fixed with its commit, waived by the owner, or written under Open.

### 7. Ship

Set the record's Status to `reviewed` and check it:

```sh
python3 <skill-dir>/references/check_slice.py <record> --index <index file>
```

With a ship grant, do what it allows in one go. Without one, ask once for all of it in a single question: push, open the draft, merge when the checks are green. The pull request's body carries the gate table and the Review line; a joined slice adds them to the feature's pull request. Once the pull request exists, write its link into the record, set Status to `shipped`, run the check again and push that commit before the merge. A stakeholder who needs the before and after as an album gets it from the `report-changelog` skill, which ships in this marketplace's `report` plugin.

Done when `check_slice.py` exits 0 on a `shipped` record, the pull request is in the state the grant or the owner's answer allows, and the index row shows that state.

### 8. Next-thread brief

End with the **next-thread brief**, in chat and ready to paste into a new thread: the next slice in the index and this skill for it, the files that hold what was decided (the index, this slice's record, `DESIGN.md`), each line under Open, and each decision still the owner's. The next slice starts from the brief in a new thread, which reads the files and none of this conversation.

Done when the brief is in chat.

## Working habits

- The index stays an **index**: one row per slice with its status and its record, plus the decisions still open. A slice's detail lives only in its record, which is edited in place. `check_slice.py` fails an index past 200 lines or with a heading that repeats.
- What no check here can reach (the packaged window, a screen reader, real data) is written once in the index as the **standing gap**. A unit's report names it only when the unit changed it.
- On macOS, a picture run longer than a few minutes goes under `caffeinate -i`. A Mac that slept turned one 214 second comparison into 163 minutes.
