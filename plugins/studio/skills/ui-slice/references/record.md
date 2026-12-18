# The record, the index and the unit report

Three shapes the slice writes. `check_slice.py` reads the first two.

## The record

One file per slice in the project's records folder, copied from `template.md` and edited in place. It is the slice's single source: the pull request body and the next-thread brief are read off it.

| Field | Holds |
|---|---|
| Status | `building` until the last unit is gated and reviewed, `reviewed` once the Review section is final, `shipped` once the pull request exists and its link is in `PR` |
| Task | the one task the page serves, as a person and a verb: "staff find projects whose report is late" |
| Pace | `unit` or `slice`, the owner's answer in step 2 |
| Brief | the owner's instruction in their words, each reference with its one job, the assets |
| Units | one row per unit. `Part` is filled when the units are agreed, the five gate cells and `Commit` when the unit closes |
| Review | `Reviewer` (the model or agent, and "stand-in" when it was one), `Range` (the commits reviewed), `Findings` as `N high, N medium, N low`, then a row for every high and medium finding |
| Decisions | who chose what over what, one line each. A waiver is a decision |
| Open | what the slice leaves, one line each with its reason, or `none` |

A gate cell holds the result with its number, short enough for a table: `pass`, `12 moved, 0 stray`, `0 of 148 fail`, `within budget`, `6 tried, 0 fail`. A cell that does not apply says so with the reason: `none: no export on this page`.

A finding's State starts with one of three words: `fixed` with the commit, `waived` with who waived it, or `open`. A high finding is never `open` in a reviewed record.

## The index

The plan file. It holds, in this order:

1. the goal of the pass in a few lines;
2. one row per slice: id, page, status (`next`, `building`, `shipped` with the pull request), and a link to its record;
3. the decisions still open across slices;
4. the standing gap: what no check in the project can reach.

Everything about one slice goes in its record. The index gets a status word and a link.

## The unit report

What goes in chat when a unit closes, in this order:

1. one line: the unit, and that it is committed (with the commit) and not pushed;
2. the before and after pair as one image;
3. **What changed**, at most five bullets, each a thing the owner can see in the picture;
4. the unit's gate row, as it stands in the record;
5. **Yours to overrule**, when there is one: each choice you made that the owner might make differently, with the alternative;
6. **Went to Open**, when there is one: the lines the unit added there.

A line the owner cannot act on stays out. At pace `slice` the report ends there and the next unit starts. At pace `unit` it ends with the next unit's name.
