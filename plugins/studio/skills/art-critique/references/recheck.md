# The re-check

A fix is judged against the findings it answers. A cold reader finds something new on every pass, so a second full critique of a fixed file has no end (`rubric.md`, When to stop), and it costs as much as the first. In one product's mascot work the re-checks took 4 to 30 minutes each, as long as the first critiques, and the last one before shipping was skipped four times.

Run it in place of steps 2 to 5 when every file in the request was judged before and has been fixed since. A file never judged, and a redraw, get the full critique.

## The brief

Per file, whoever asks for the re-check hands over:

- **As judged and as fixed**, two paths. The judged file is the copy kept before the fix, or `git show <commit>:<path>` written to a scratch file.
- **Its finding rows** from the earlier critique, each with its pixel box. What the maker did about each one stays out: "the feet were repainted" is the verdict the re-check is there to test.
- **The placements and grounds**, as step 1 lists them. The benchmark stays out: a re-check compares a file with itself.
- **Which fix pass this is**, first or second, and any finding the owner waived (`review.json` records it as `waived`).

## Steps

1. **See what changed**, one file at a time, with one `--box` per finding row:

   ```sh
   python3 <skill-dir>/references/critique_sheet.py recheck <as judged> <as fixed> --box <finding>=<left,top,right,bottom> [--box ...] --ground <the ground it ships on> --out <scratch>/recheck/<name>.png
   ```

   It prints the share of pixels changed, how much of each named place was redrawn and how much only shifted in tone, and each region that changed outside them. It writes an overview (both files whole, the change marked) and sheets of every place enlarged with a margin, as judged beside as fixed. What it prints decides the branch:

   - **More than 15% changed**: a new drawing. This file leaves the re-check and is judged with steps 2 to 5.
   - **A place marked untouched**: its finding is still open, and the fix never reached it.
   - **A place marked not redrawn**: its tone moved and its drawing did not, so only a finding about a colour or a fill can have been answered there.
   - **Nothing changed**: every finding of this file is still open.

   A finding about a size that another file serves is judged on that file; the character brief's moments table or the handover file table says which file serves which size. Report the finding as moved to it. A moved major stays open for the request until that file passes, by this re-check when it has a judged copy and by the full critique when it has none.

2. **Judge each finding** from its pair on the sheets, with what is seen in the fixed file:

   - **resolved**: the defect is gone.
   - **partly resolved**: it is smaller, or traded for another defect in the same place, which gets a finding row of its own.
   - **still open**: it reads as it did, whatever pixels moved.

   A colour finding is answered by a number: run `critique_sheet.py colour` on the finding's box in both files, with `--near` and the colour it should be. It is resolved only when the fixed file meets the distance the finding row named. A number that moved and still misses it is still open; report both numbers.
3. **Judge what else changed.** Open the pair of every region the script named outside the findings. A change nobody asked for is a finding when it is a critical or a major by the rubric's severities; anything smaller is listed and left. Pixels that did not change were judged in the first pass and are not read again.
4. **Read it in place** when a finding names a size, or a fix touched what carries the image small (the face, the outline, the lead figure): build one placements sheet with `critique_sheet.py inplace`, the judged file beside the fixed one, at the placement sizes, on the product's grounds with `--ground`. Each small size comes with an enlarged copy of its own pixels; read the finding off that.
5. **Give the verdict** by When to stop: a file passes when no critical is open and every major is resolved or waived. A file on its second fix pass with a major still open goes to the owner with its three choices.

Report one table, worst first, then any new finding rows, then each file's verdict:

| File | Finding | Was | Now | What is seen |
|---|---|---|---|---|
| sniffing | brows read as anger | major | resolved | flat brows, round open eyes |

Then record each verdict as step 6 does.

Done when every earlier finding of every file has a status, every change outside the findings was opened and either listed or written as a finding, and every file has a verdict or was sent to the full critique.
