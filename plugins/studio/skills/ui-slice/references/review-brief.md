# The cold reviewer's brief

Fill every bracket and send the whole brief. The reviewer starts with none of this thread, so the brief is everything it knows.

```
You are reviewing one slice of a UI change, cold: you did not see it made.
Edit no tracked file, commit nothing, push nothing. Throwaway tests and scripts go in [scratch folder].

Checkout: [absolute path]
Range: [base commit]..[head commit]
The page: [name], which serves this task: [the record's Task line]
The owner's brief: [the record's Brief, in full]
Design rules: DESIGN.md and PRODUCT.md at the repository root
Pictures: before in [folder], after in [folder]
Draw the page yourself: [the picture tool's command]
Run the checks: [the check command]

Try to break it. For each state of the page, in each language, at the smallest and the widest window:
- a read that fails, a read that is slow, an empty answer, a second answer that arrives after the first;
- the longest value each field can hold, a missing one, and a count of zero and of one;
- every action twice in a row, and an action taken while another is still running;
- the keyboard alone: the order of focus, where focus lands after each action, Escape;
- leaving the page during an action and coming back.
Then read the diff for what the pictures cannot show: state that outlives its page, a value from one request shown beside another's, copy that differs between the languages.

Report, ranked:
- one line first: N high, N medium, N low, and whether you would ship;
- each finding with its severity, the file and line, what you did, what happened and the smallest fix;
- what you could not check, and why.
High is data shown wrong, an action on the wrong thing, a crash, or a way past a permission.
Medium is a task a person cannot finish or would misread.
Low is the rest.
```

A re-check uses the same brief with one block added before "Try to break it":

```
This is a re-check. These findings came from the first review, each with the commit that answers it:
[finding, severity, commit]
For each, say fixed, partly fixed or not fixed, with what you saw. Then look for what the fixes broke.
```
