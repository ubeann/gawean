#!/usr/bin/env python3
"""Check a ui-slice record, and optionally the index that links it.

    python3 check_slice.py <record.md> [--index <plan.md>] [--max-lines 200]

A record passes when its header is filled, every closed unit has all five gate cells, and, once
its Status is `reviewed` or `shipped`, the Review section names a reviewer, counts the findings,
lists every high and medium one, and leaves no high finding open. A `shipped` record has its PR.
An index passes when it links the record, stays within --max-lines and repeats no heading.

Exits 0 when everything passes, 1 with one line per failure. Standard library only.
"""
import argparse
import re
import sys
from pathlib import Path

COLUMNS = ["Unit", "Part", "Check", "Pictures", "Sweep", "Drift", "Faults", "Commit"]
GATE = COLUMNS[2:]
STATUSES = ("building", "reviewed", "shipped")
BLANK = {"", "-", "?", "todo", "tbd", "n/a", "..."}


def blank(value):
    value = value.strip()
    return value.lower() in BLANK or (value.startswith("<") and value.endswith(">"))


def sections(text):
    """The text before the first `## ` heading, then each section's body by its heading."""
    head, *rest = re.split(r"^## +(.+?) *$", text, flags=re.M)
    return head, {rest[i].strip(): rest[i + 1] for i in range(0, len(rest), 2)}


def table(body):
    """Rows of the first markdown table in body, as dicts keyed by its header cells."""
    rows = [line.strip() for line in body.splitlines() if line.strip().startswith("|")]
    cells = [[c.strip() for c in row.removeprefix("|").removesuffix("|").split("|")] for row in rows]
    if len(cells) < 2:
        return [], []
    header = cells[0]
    data = [row for row in cells[2:] if len(row) == len(header)]
    return header, [dict(zip(header, row)) for row in data]


def field(text, name):
    m = re.search(rf"^{name}:[ \t]*(.*)$", text, flags=re.M)
    return m.group(1).strip() if m else None


def check_record(path):
    errors = []
    head, parts = sections(path.read_text())

    status = field(head, "Status")
    if status not in STATUSES:
        errors.append(f"Status is {status!r}, want one of {', '.join(STATUSES)}")
    done = status in ("reviewed", "shipped")
    if blank(field(head, "Task") or ""):
        errors.append("Task is empty")
    if field(head, "Pace") not in ("unit", "slice"):
        errors.append("Pace is not `unit` or `slice`")
    if status == "shipped" and blank(field(head, "PR") or ""):
        errors.append("Status is shipped and PR is empty")

    header, units = table(parts.get("Units", ""))
    if header != COLUMNS:
        errors.append(f"Units table columns are {header}, want {COLUMNS}")
    elif not units:
        errors.append("Units table has no row")
    for row in units if header == COLUMNS else []:
        name = f"unit {row['Unit']}"
        if blank(row["Part"]):
            errors.append(f"{name}: Part is empty")
        closed = done or not blank(row["Commit"])
        missing = [c for c in GATE if blank(row[c])]
        if closed and missing:
            errors.append(f"{name}: no result for {', '.join(missing)}")

    review = parts.get("Review", "")
    if done:
        if blank(field(review, "Reviewer") or ""):
            errors.append("Review: Reviewer is empty")
        counts = re.fullmatch(r"(\d+) high, (\d+) medium, (\d+) low", field(review, "Findings") or "")
        if not counts:
            errors.append("Review: Findings is not `N high, N medium, N low`")
        _, findings = table(review)
        listed = {"high": 0, "medium": 0}
        for f in findings:
            severity = f.get("Severity", "").lower()
            state = f.get("State", "").lower()
            label = f.get("Finding", "")[:60]
            if severity in listed:
                listed[severity] += 1
            if not state.startswith(("fixed", "waived", "open")):
                errors.append(f"Review: {label!r} has no state (fixed, waived or open)")
            elif severity == "high" and state.startswith("open"):
                errors.append(f"Review: high finding {label!r} is open")
        if counts:
            for severity, stated in zip(("high", "medium"), map(int, counts.groups())):
                if listed[severity] < stated:
                    errors.append(f"Review: {stated} {severity} counted, {listed[severity]} listed")

    if not [line for line in parts.get("Open", "").splitlines() if line.strip()]:
        errors.append("Open has no line (write `- none`)")
    return errors


def check_index(path, record, max_lines):
    errors = []
    text = path.read_text()
    lines = text.splitlines()
    if record.name not in text:
        errors.append(f"index does not link {record.name}")
    if len(lines) > max_lines:
        errors.append(f"index is {len(lines)} lines, over {max_lines}: move a slice's detail into its record")
    seen = set()
    for line in lines:
        if line.startswith("#"):
            if line.strip() in seen:
                errors.append(f"index repeats the heading {line.strip()!r}")
            seen.add(line.strip())
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("record", type=Path)
    ap.add_argument("--index", type=Path)
    ap.add_argument("--max-lines", type=int, default=200)
    args = ap.parse_args()

    errors = check_record(args.record)
    if args.index:
        errors += check_index(args.index, args.record, args.max_lines)
    for e in errors:
        print(e)
    print(f"{args.record.name}: {len(errors)} failure{'' if len(errors) == 1 else 's'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
