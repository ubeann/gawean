#!/usr/bin/env python3
"""Compare a DESIGN.md token system with what screens actually use.

  drift.py DESIGN.md --platform web                      check the tokens against the budgets
  drift.py DESIGN.md screen-*.json --platform app        check each inventory.js result too
  drift.py none screen-*.json --platform desktop         no DESIGN.md yet: counts against the budgets only
  drift.py DESIGN.md screen-*.json --platform web --mode selling   use the word budget for selling surfaces

An inventory is the JSON from inventory.js (a rendered page) or native_inventory.py (Swift code).

Beside the token counts, each screen gets three content counts, taken one screenful (one viewport
height) at a time: primary actions (budget 1), labels that repeat their heading (budget 0), and words.
The primary is the fill of DESIGN.md's button-primary component, else its colour token named primary,
else the most saturated fill among the screen's buttons. Words have no built-in budget: a line in
DESIGN.md's body, "Word budget (doing): 90" or "Word budget (selling): 140", sets one per mode, and
until then the count is reported only.

Prints one markdown table per screen and a list of findings. Exits 1 when anything is over budget.
Standard library only.
"""
import argparse
import colorsys
import json
import math
import re
import sys
from pathlib import Path

BUDGETS = {
    #            sizes/screen, sizes/system, weights, families, radii, shadows
    "app":     dict(sizes=4, system_sizes=6, weights=2, families=2, radii=3, shadows=3),
    "web":     dict(sizes=6, system_sizes=8, weights=3, families=2, radii=4, shadows=3),
    "desktop": dict(sizes=5, system_sizes=7, weights=2, families=2, radii=3, shadows=3),
}
ROOT_PX = 16
PRIMARY_ACTIONS = 1  # per screenful, on every platform
COLOUR_TOLERANCE = 6  # max RGB distance still counted as the same colour


# ---------- DESIGN.md frontmatter: the YAML subset the format uses (nested maps of scalars)

def strip_comment(line):
    out, quote = [], None
    for ch in line:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (not out or out[-1].isspace()):
            break
        out.append(ch)
    return "".join(out).rstrip()


def scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    try:
        return float(v) if "." in v else int(v)
    except ValueError:
        return v


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        sys.exit("DESIGN.md has no YAML frontmatter")
    root = {}
    stack = [(-1, root)]
    for raw in m.group(1).splitlines():
        line = strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key, _, value = line.strip().partition(":")
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if value.strip():
            parent[key.strip()] = scalar(value)
        else:
            parent[key.strip()] = {}
            stack.append((indent, parent[key.strip()]))
    return root


# ---------- values

def to_px(v):
    """'16px' | '1rem' | 16 -> 16.0; anything else -> None."""
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r"\s*(-?[\d.]+)\s*(px|rem|em|pt|dp)?\s*", str(v))
    if not m:
        return None
    n = float(m.group(1))
    return n * ROOT_PX if m.group(2) in ("rem", "em") else n


def size_range(v):
    """A token font size as (min, max) px; clamp() gives its bounds."""
    s = str(v)
    if s.startswith("clamp("):
        parts = [to_px(p) for p in s[6:-1].split(",")]
        ends = [p for p in (parts[0], parts[-1]) if p is not None]
        return (min(ends), max(ends)) if ends else None
    px = to_px(s)
    return (px, px) if px is not None else None


def rgb(c):
    """CSS colour -> (r, g, b) or None when the format is not comparable numerically."""
    c = str(c).strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3,8})", c)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h[:3])
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(([^)]+)\)", c)
    if m:
        p = [x for x in re.split(r"[\s,/]+", m.group(1)) if x]
        return tuple(round(float(x.rstrip("%")) * (2.55 if x.endswith("%") else 1)) for x in p[:3])
    m = re.fullmatch(r"hsla?\(([^)]+)\)", c)
    if m:
        p = [x for x in re.split(r"[\s,/]+", m.group(1)) if x]
        h, s, light = float(p[0].rstrip("deg")) / 360, float(p[1].rstrip("%")) / 100, float(p[2].rstrip("%")) / 100
        return tuple(round(x * 255) for x in colorsys.hls_to_rgb(h, light, s))
    m = re.fullmatch(r"okl(ab|ch)\(([^)]+)\)", c)
    if m:
        p = [x for x in re.split(r"[\s/]+", m.group(2)) if x]
        light = float(p[0].rstrip("%")) / (100 if p[0].endswith("%") else 1)
        x, y = (float(v.rstrip("%")) * (0.004 if v.endswith("%") else 1) for v in p[1:3])  # 100% is 0.4
        if m.group(1) == "ch":  # chroma and hue to a and b
            hue = math.radians(float(p[2].rstrip("deg")))
            x, y = x * math.cos(hue), x * math.sin(hue)
        return oklab_to_srgb(light, x, y)
    return None


def oklab_to_srgb(light, a, b):
    """OKLab to 8-bit sRGB, clipped to the gamut (the matrices from Ottosson's OKLab definition)."""
    lms = [(light + ka * a + kb * b) ** 3 for ka, kb in
           ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480))]
    linear = [sum(k * v for k, v in zip(row, lms)) for row in
              ((4.0767416621, -3.3077115913, 0.2309699292),
               (-1.2684380046, 2.6097574011, -0.3413193965),
               (-0.0041960863, -0.7034186147, 1.7076147010))]
    def encode(v):
        v = min(max(v, 0.0), 1.0)
        return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
    return tuple(round(encode(v) * 255) for v in linear)


def alpha(c):
    m = re.fullmatch(r"rgba?\(([^)]+)\)", str(c).strip().lower())
    if m:
        p = [x for x in re.split(r"[\s,/]+", m.group(1)) if x]
        if len(p) > 3:
            return float(p[3].rstrip("%")) / (100 if p[3].endswith("%") else 1)
    return 1.0


def first_family(f):
    return str(f).split(",")[0].strip().strip("\"'").lower()


# ---------- the token system

class Tokens:
    def __init__(self, fm, body=""):
        self.word_budgets = {m.lower(): int(n) for m, n in
                             re.findall(r"(?im)^\W*word budget \((doing|selling)\)\W*?(\d+)", body)}
        button = (fm.get("components") or {}).get("button-primary") or {}
        ref = re.fullmatch(r"\{colors\.([\w-]+)\}", str(button.get("backgroundColor", "")).strip())
        named = (fm.get("colors") or {})
        self.primary = named.get(ref.group(1)) if ref else button.get("backgroundColor") or named.get("primary")
        self.colours = {k: v for k, v in (fm.get("colors") or {}).items() if isinstance(v, (str, int, float))}
        typo = fm.get("typography") or {}
        self.sizes = {k: size_range(r.get("fontSize")) for k, r in typo.items() if isinstance(r, dict) and r.get("fontSize")}
        self.weights = {str(r.get("fontWeight")) for r in typo.values() if isinstance(r, dict) and r.get("fontWeight")}
        self.families = {first_family(r.get("fontFamily")) for r in typo.values() if isinstance(r, dict) and r.get("fontFamily")}
        self.radii = {k: v for k, v in (fm.get("rounded") or {}).items()}
        self.spacing = {k: to_px(v) for k, v in (fm.get("spacing") or {}).items()}

    def colour_match(self, css):
        """Token name a computed colour belongs to (tints at reduced alpha count), else None."""
        c = rgb(css)
        for name, value in self.colours.items():
            t = rgb(value)
            if t is None:
                if str(value).strip().lower() == str(css).strip().lower():
                    return name
            elif c is not None and math.dist(c, t) <= COLOUR_TOLERANCE:
                return name if alpha(css) >= 0.99 else f"{name} at {round(alpha(css) * 100)}%"
        return None

    def nearest_colour(self, css):
        c = rgb(css)
        best = min(((math.dist(c, rgb(v)), k) for k, v in self.colours.items() if c and rgb(v)), default=None)
        return best[1] if best else "?"

    def size_ok(self, px):
        return any(lo - 0.5 <= px <= hi + 0.5 for lo, hi in filter(None, self.sizes.values()))

    def nearest_size(self, px):
        named = [(min(abs(px - lo), abs(px - hi)), k) for k, r in self.sizes.items() if r for lo, hi in [r]]
        return min(named)[1] if named else "?"

    def radius_ok(self, px):
        vals = [to_px(v) for v in self.radii.values()]
        return px >= 999 or any(v is not None and abs(px - v) <= 0.5 for v in vals)


def on(e):
    return f"{e['count']} element{'s' if e['count'] != 1 else ''} (\"{e['samples'][0]}\")"


def on_grid(px):
    return px <= 2 or abs(px / 4 - round(px / 4)) < 0.01


def most_in_one_screen(items, height):
    """The most items inside any window one viewport high; all of them when there is no viewport."""
    if not height:
        return items
    items = sorted(items, key=lambda a: a["y"])
    best, i = [], 0
    for j in range(len(items)):
        while items[j]["y"] - items[i]["y"] > height:
            i += 1
        if j - i + 1 > len(best):
            best = items[i:j + 1]
    return best


def primary_actions(inv, tokens):
    """(the primary actions sharing one screenful, how the primary fill was decided)"""
    filled = inv["content"].get("filledActions") or []
    if inv.get("source") == "code":
        return filled, "marked prominent in the code"
    target, how = rgb(tokens.primary) if tokens.primary else None, "DESIGN.md's primary fill"
    if target is None:  # no token to go by: the loudest fill among the buttons
        loud = []
        for a in filled:
            c = rgb(a["background"])
            if c:
                _, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
                if s >= 0.25:
                    loud.append((s * v, c))
        if not loud:
            return [], "no saturated button fill on the screen"
        target = max(loud)[1]
        how = f"rgb{target}, the most saturated button fill"
    mine = [a for a in filled if rgb(a["background"]) and alpha(a["background"]) >= 0.99
            and math.dist(rgb(a["background"]), target) <= COLOUR_TOLERANCE]
    return most_in_one_screen(mine, inv["viewport"]["h"]), how


def check_content(inv, tokens, mode):
    rows, findings = [], []
    content = inv.get("content")
    if not content:  # an inventory from before the content counts
        return rows, findings
    code = inv.get("source") == "code"
    where = "in these files" if code else "in one screenful"
    acts, how = primary_actions(inv, tokens)
    rows.append((f"Primary actions {where}", PRIMARY_ACTIONS, len(acts)))
    if len(acts) > PRIMARY_ACTIONS:
        names = ", ".join(f'"{a["sample"]}"' for a in acts[:6])
        findings.append(f"{len(acts)} primary actions {where} ({names}; {how}): keep one and demote the rest")
    repeats = content.get("repeats") or []
    if not code:  # code has no heading structure to read
        rows.append(("Labels that repeat their heading", 0, len(repeats)))
    for r in repeats[:10]:
        findings.append(f'label "{r["label"]}" repeats its heading "{r["heading"]}": say it once')
    where = "in these files" if code else "in the densest screenful"
    rows.append((f"Words {where}" + (f" ({mode})" if mode else ""), tokens.word_budgets.get(mode), content["words"]["densestScreen"]))
    return rows, findings


# ---------- checks

def check_tokens(tokens, budget):
    rows, findings = [], []
    sizes = sorted({r for r in tokens.sizes.values() if r})
    rows.append(("Font sizes in the system", budget["system_sizes"], len(sizes)))
    rows.append(("Weights in the system", budget["weights"], len(tokens.weights)))
    rows.append(("Families", budget["families"], len(tokens.families)))
    off = [f"{k} {v:g}px" for k, v in tokens.spacing.items() if v is not None and not on_grid(v)]
    rows.append(("Spacing tokens off the 4 grid", 0, len(off)))
    findings += [f"spacing token {o} is off the 4 grid; use the nearest multiple of 4" for o in off]
    unreadable = [k for k, v in tokens.colours.items() if rgb(v) is None]
    findings += [f"colour token {k} is not hex, rgb(), hsl(), oklab() or oklch(); drift.py compares it as text only" for k in unreadable]
    if not tokens.colours:
        findings.append("no colour tokens: drift.py cannot check the palette")
    return rows, findings


def check_screen(inv, tokens, budget):
    rows, findings = [], []
    sizes = [(to_px(e["value"]), e) for e in inv["type"]["sizes"]]
    rows.append(("Font sizes", budget["sizes"], len(sizes)))
    for px, e in sizes:
        if px is not None and tokens.sizes and not tokens.size_ok(px):
            findings.append(f"font size {px:g}px on {on(e)}: nearest token {tokens.nearest_size(px)}")
    weights = inv["type"]["weights"]
    rows.append(("Weights", budget["weights"], len(weights)))
    for e in weights:
        if tokens.weights and e["value"] not in tokens.weights:
            findings.append(f"weight {e['value']} on {on(e)}: not a token weight")
    fams = inv["type"]["families"]
    rows.append(("Families", budget["families"], len(fams)))
    for e in fams:
        if tokens.families and first_family(e["value"]) not in tokens.families:
            findings.append(f"family {e['value']} on {on(e)}: not a token family")

    off_grid = [e for e in inv["spacing"] if not on_grid(to_px(e["value"]) or 0)]
    rows.append(("Spacing values off the 4 grid", 0, len(off_grid)))
    for e in off_grid[:15]:
        findings.append(f"spacing {e['value']} on {on(e)}: snap to a multiple of 4")

    off_palette = 0
    for group in ("text", "background", "border"):
        for e in inv["colour"][group]:
            if tokens.colours and tokens.colour_match(e["value"]) is None:
                off_palette += 1
                findings.append(f"{group} colour {e['value']} on {on(e)}: nearest token {tokens.nearest_colour(e['value'])}")
    rows.append(("Colours off the palette", 0, off_palette))

    radii = inv["radius"]
    rows.append(("Radius values", budget["radii"], len(radii)))
    for e in radii:
        px = to_px(e["value"].split()[0])
        if px is not None and tokens.radii and not tokens.radius_ok(px):
            findings.append(f"radius {e['value']} on {on(e)}: not a rounded token")
    rows.append(("Shadow recipes", budget["shadows"], len(inv["shadow"])))
    return rows, findings


def unbudgeted(rows):
    return [metric for metric, budget, _ in rows if budget is None]


def share_table(inv, tokens):
    lines = ["| Background colour | Token | Share of area |", "|---|---|---|"]
    for e in inv["colour"]["areaShare"][:8]:
        name = e["colour"] if e["colour"] in ("media", "gradient") else (tokens.colour_match(e["colour"]) or "off palette")
        lines.append(f"| `{e['colour']}` | {name} | {e['share'] * 100:.0f}% |")
    return "\n".join(lines)


def table(title, rows):
    out = [f"### {title}", "", "| Metric | Budget | Found | Status |", "|---|---|---|---|"]
    over = False
    for metric, budget, found in rows:
        if budget is None:  # a count with no budget yet: shown, never failed
            out.append(f"| {metric} | none set | {found} | reported |")
            continue
        ok = found <= budget
        over |= not ok
        out.append(f"| {metric} | {budget} | {found} | {'ok' if ok else 'over'} |")
    return "\n".join(out), over


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("design", help="DESIGN.md, or none to check the counts against the budgets only")
    ap.add_argument("inventories", type=Path, nargs="*")
    ap.add_argument("--platform", choices=BUDGETS, required=True)
    ap.add_argument("--mode", choices=["doing", "selling"], help="which word budget these screens answer to")
    a = ap.parse_args()
    budget = BUDGETS[a.platform]
    failed = False
    if a.design == "none":
        tokens = Tokens({})
        print(f"No DESIGN.md: counts are checked against the {a.platform} budgets only.")
    else:
        design = Path(a.design).read_text()
        tokens = Tokens(frontmatter(design), design)
        rows, findings = check_tokens(tokens, budget)
        text, over = table(f"Tokens in {Path(a.design).name} ({a.platform})", rows)
        print(text)
        failed |= over
        for f in findings:
            print(f"- {f}")
    for path in a.inventories:
        inv = json.loads(path.read_text())
        rows, findings = check_screen(inv, tokens, budget)
        more_rows, more_findings = check_content(inv, tokens, a.mode)
        rows, findings = rows + more_rows, findings + more_findings
        where = inv.get("url", "") if inv.get("source") == "code" else f"{inv.get('url', '')} at {inv['viewport']['w']}px"
        text, over = table(f"{path.name}: {where}", rows)
        print("\n" + text + "\n")
        if inv["colour"]["areaShare"]:
            print(share_table(inv, tokens))
        failed |= over or bool(findings)
        if findings:
            print("\nFindings:")
            for f in findings:
                print(f"- {f}")
        for metric in unbudgeted(rows):
            print(f"\nNo budget for \"{metric}\": measure the pattern reference's screen and write "
                  f"\"Word budget ({a.mode or 'doing or selling'}): <count>\" in DESIGN.md, then pass --mode.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
