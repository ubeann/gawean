#!/usr/bin/env python3
"""Check name candidates against the app stores and the domain registries in one pass.

  namecheck.py <name> [<name> ...] [--countries us,id] [--tlds com,app,id,co.id,ai,io,co,net,org] [--json out.json]

Per name it reads:
  App Store   the iTunes Search API, 50 apps per country: every app whose title holds the name as a word
  Play Store  the public search page per country (10 to 50 apps to a signed-out reader): the same match
  Domains     RDAP for each TLD: a record means taken, none means free; whois is read as a second opinion

Prints two markdown tables and the matches behind them. A cell reads "clear", the match, or
"not checked" with the reason: a lookup that failed is never shown as clear. A name with spaces is
searched as written in the stores and joined for the domains.

Trademark registries need a real browser and are not read here: references/registries.md.
Needs curl; whois when it is installed. Standard library only.
"""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
FREE = re.compile(r"no match|not found|no entries found|no data found|does not exist|no object found|is available|status:\s*free", re.I)


def fetch(url, timeout=25):
    """(status, body). Status 0 means the request itself failed."""
    r = subprocess.run(["curl", "-sL", "-m", str(timeout), "-A", UA, "-w", "\n%{http_code}", url],
                       capture_output=True, text=True, errors="replace")
    body, _, code = r.stdout.rpartition("\n")
    return (int(code) if code.isdigit() else 0), body


def as_word(name, title):
    """The name stands in the title as a word of its own: 'Talo' is no match for 'Detalo'."""
    return re.search(r"(?<![^\W\d_])" + re.escape(name.lower()) + r"(?![^\W\d_])", title.lower()) is not None


def app_store(name, country):
    q = urllib.parse.urlencode({"term": name, "country": country, "entity": "software", "limit": 50})
    for attempt in (1, 2):
        code, body = fetch("https://itunes.apple.com/search?" + q)
        if code == 200:
            break
        if attempt == 1:
            time.sleep(15)  # the API allows about 20 searches a minute
    if code != 200:
        return {"status": "not checked", "why": f"HTTP {code or 'error'}"}
    try:
        apps = json.loads(body).get("results", [])
    except ValueError:
        return {"status": "not checked", "why": "unreadable answer"}
    hits = [f"{a.get('trackName')} ({a.get('primaryGenreName')}, {a.get('sellerName')}, {a.get('userRatingCount', 0)} ratings)"
            for a in apps if as_word(name, a.get("trackName") or "")]
    return {"status": "taken" if hits else "clear", "scanned": len(apps), "hits": hits}


def play_store(name, country):
    q = urllib.parse.urlencode({"q": name, "c": "apps", "hl": "en", "gl": country.upper()})
    code, body = fetch("https://play.google.com/store/search?" + q, timeout=35)
    if code != 200:
        return {"status": "not checked", "why": f"HTTP {code or 'error'}"}
    # Three places a title sits: the result grid, the large card of a top result, and that card's link.
    found = (re.findall(r'<span class="DdYX5">([^<]+)</span>', body) + re.findall(r'<div class="vWM94c">([^<]+)</div>', body)
             + re.findall(r'/store/apps/details\?id=[\w.]+" aria-label="([^"]+)"', body))
    titles = list(dict.fromkeys(html.unescape(t) for t in found))
    if not titles:
        listed = len(set(re.findall(r"/store/apps/details\?id=([\w.]+)", body)))
        if listed:  # the page changed its markup: say so, never report it clear
            return {"status": "not checked", "why": f"{listed} apps listed, titles unreadable"}
        # A consent or captcha page answers 200 too: no app read is no result
        return {"status": "not checked", "why": "page lists no apps"}
    hits = [t for t in titles if as_word(name, t)]
    return {"status": "taken" if hits else "clear", "scanned": len(titles), "hits": hits}


def domain(fqdn):
    code, body = fetch("https://rdap.org/domain/" + fqdn, timeout=20)
    if code == 200:
        try:
            d = json.loads(body)
        except ValueError:
            return {"status": "not checked", "why": "RDAP answer is not JSON"}
        dates = {e.get("eventAction"): (e.get("eventDate") or "")[:10] for e in d.get("events", [])}
        registrar = ""
        for e in d.get("entities", []):
            if "registrar" in e.get("roles", []):
                registrar = next((x[3] for x in (e.get("vcardArray") or [None, []])[1] if x[0] == "fn"), "")
        detail = f"since {dates.get('registration') or '?'}, expires {dates.get('expiration') or '?'}"
        return {"status": "taken", "detail": detail + (f", {registrar}" if registrar else "")}
    if code != 404:
        return {"status": "not checked", "why": f"RDAP HTTP {code or 'error'}"}
    out = ""
    if shutil.which("whois"):
        try:
            out = subprocess.run(["whois", fqdn], capture_output=True, text=True, errors="replace", timeout=25).stdout
        except subprocess.TimeoutExpired:
            pass
    # Many registries answer whois with their own details and no word on the domain, so only a line
    # naming this domain counts as a record.
    if re.search(r"^\s*domain(?: name)?:\s*" + re.escape(fqdn) + r"\s*$", out, re.I | re.M):
        return {"status": "taken", "detail": "no RDAP record, but whois has one"}
    return {"status": "free", "detail": "no RDAP record" + (", whois: not found" if FREE.search(out) else "")}


def cell(r):
    if r["status"] == "not checked":
        return f"not checked ({r['why']})"
    if r["status"] == "taken":
        return f"{len(r['hits'])} match{'es' if len(r['hits']) > 1 else ''}" if "hits" in r else "taken"
    return f"clear ({r['scanned']} read)" if "scanned" in r else "free"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="+")
    ap.add_argument("--countries", default="us,id", help="store countries, two-letter codes (default us,id)")
    ap.add_argument("--tlds", default="com,app,id,co.id,ai,io,co,net,org")
    ap.add_argument("--json", help="also write every result here")
    a = ap.parse_args()
    countries = [c.strip().lower() for c in a.countries.split(",") if c.strip()]
    tlds = [t.strip().lstrip(".").lower() for t in a.tlds.split(",") if t.strip()]
    results = {}
    for name in a.names:
        r = results[name] = {"app_store": {}, "play_store": {}, "domains": {}}
        for c in countries:
            r["app_store"][c] = app_store(name, c)
            r["play_store"][c] = play_store(name, c)
            time.sleep(1)
        label = r["label"] = re.sub(r"[^a-z0-9-]", "", name.lower().replace(" ", ""))
        for t in tlds:
            r["domains"][t] = domain(f"{label}.{t}") if label else {"status": "not checked", "why": "no letters to register"}
            time.sleep(0.4)
        print(f"read {name}", file=sys.stderr)

    stores = [("App Store", "app_store"), ("Play Store", "play_store")]
    print("| Name | " + " | ".join(f"{s} {c.upper()}" for s, _ in stores for c in countries) + " |")
    print("|---|" + "---|" * (len(stores) * len(countries)))
    for name, r in results.items():
        print(f"| {name} | " + " | ".join(cell(r[k][c]) for _, k in stores for c in countries) + " |")
    print("\n| Name | " + " | ".join("." + t for t in tlds) + " |")
    print("|---|" + "---|" * len(tlds))
    for name, r in results.items():
        print(f"| {name} | " + " | ".join(cell(r["domains"][t]) for t in tlds) + " |")
    notes = []
    for name, r in results.items():
        for s, k in stores:
            for c in countries:
                notes += [f"{name}, {s} {c.upper()}: {h}" for h in r[k][c].get("hits", [])]
        notes += [f"{r['label']}.{t}: {d['detail']}" for t, d in r["domains"].items() if d["status"] == "taken"]
    if notes:
        print("\n" + "\n".join(f"- {n}" for n in notes))
    print("\nA store cell is clear for the apps it read, not for the whole store. A free domain has no RDAP "
          "record today and can still be priced as premium at checkout. Trademarks are not read here.")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
