#!/usr/bin/env python3
"""One local page over every T3 Code project: which threads wait on you, what runs,
which pull requests are open, and how much quota each account has left.

It only reads. Threads and quota come from the `t3` command. That command has no
project list, so the projects come from T3 Code's own database, opened read-only.
Name them with --project if a T3 Code update ever changes that database.

  python3 scripts/t3_board.py                    # http://127.0.0.1:4317
  python3 scripts/t3_board.py --open             # and open it in T3 Code's browser
  python3 scripts/t3_board.py --project ~/app --project ~/site
"""
import argparse
import contextlib
import json
import re
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

T3 = Path.home() / ".t3/bin/t3"
T3_DB = Path.home() / ".t3/userdata/statev2.sqlite"
T3_TIMEOUT = 15
CACHE_SECONDS = 5
ANSWER_SECONDS = 5
LOW_PERCENT = 10
ACTIVE = {"preparing", "queued", "starting", "running", "waiting"}
EMAIL = re.compile(r"[^\s@<>()\"']+@[^\s@<>()\"']+")


def projects_from_t3(db=T3_DB):
    with contextlib.closing(sqlite3.connect(f"file:{quote(str(db))}?mode=ro", uri=True)) as con:
        return con.execute(
            "SELECT title, workspace_root FROM projection_projects"
            " WHERE deleted_at IS NULL AND archived_at IS NULL ORDER BY title COLLATE NOCASE"
        ).fetchall()


def ask_t3(run, args, parse):
    try:
        done = run([str(T3), *args], capture_output=True, text=True, timeout=T3_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"t3 did not answer within {T3_TIMEOUT} seconds."
    except OSError as e:
        return None, f"Could not run {T3} ({e.strerror})."
    if done.returncode:
        return None, EMAIL.sub("[email]", done.stderr.strip())[:300] or f"t3 failed with exit code {done.returncode}."
    try:
        return parse(json.loads(done.stdout)), None
    except (ValueError, LookupError, TypeError, AttributeError) as e:
        return None, f"t3 answered in a form this page does not know ({type(e).__name__}: {e})."


def is_running(thread):
    return thread["status"] in ACTIVE or bool(thread.get("pendingBackgroundTasks")) or bool(thread.get("blockedOnThreadWait"))


def app_link(link):
    return link.replace("https://app.t3.codes/threads/", "t3code://threads/", 1)


def by_parent(threads):
    by_id = {t["threadId"]: t for t in threads}
    families = {}
    for thread in threads:
        top = thread
        while top["relationshipToParent"] == "subagent" and top["parentThreadId"] in by_id:
            top = by_id[top["parentThreadId"]]
        children = families.setdefault(top["threadId"], (top, []))[1]
        if top is not thread:
            children.append(thread)
    return list(families.values())


def sort_threads(threads):
    lists = {"waiting": [], "running": [], "finished": []}
    for thread, children in by_parent(threads):
        family = [thread, *children]
        waiting = [t["updatedAt"] for t in family if t["waitingForInput"]]
        tasks = [t for t in thread.get("pendingBackgroundTasks") or [] if t["kind"] == "subagent"]
        row = {
            "title": thread["title"],
            "link": app_link(thread["link"]),
            "status": thread["status"],
            "snoozed": thread["snoozed"],
            "since": min(waiting) if waiting else thread["updatedAt"],
            "subagents": sum(map(is_running, children)) or len(tasks),
        }
        if waiting:
            lists["waiting"].append(row)
        elif any(map(is_running, family)):
            lists["running"].append(row)
        elif not thread["settled"]:
            lists["finished"].append(row)

    pull_requests = {}
    for thread in sorted(threads, key=lambda t: t["updatedAt"]):
        for pr in thread["pullRequests"]:
            if pr["state"] == "open":
                pull_requests[pr["url"]] = {
                    "number": pr["number"],
                    "url": pr["url"],
                    "repository": pr["repository"],
                    "thread": {"title": thread["title"], "link": app_link(thread["link"])},
                }
    return {
        "waiting": sorted(lists["waiting"], key=lambda row: row["since"]),
        "running": sorted(lists["running"], key=lambda row: row["since"], reverse=True),
        "finished": sorted(lists["finished"], key=lambda row: row["since"], reverse=True),
        "pullRequests": sorted(pull_requests.values(), key=lambda pr: pr["number"], reverse=True),
    }


def read_project(run, name, folder):
    lists, error = ask_t3(run, ["thread", "list", "--project", folder, "--json"], sort_threads)
    return {"name": name, "error": error, **(lists or sort_threads([]))}


def accounts(usage):
    """Built field by field, so the email t3 reports is never copied."""
    return [
        {
            "name": EMAIL.sub("", account.get("displayName") or "").strip() or account["driver"],
            "plan": EMAIL.sub("", account.get("plan") or "").strip(),
            "checkedAt": (account.get("limits") or {}).get("checkedAt"),
            "windows": [
                {
                    "label": EMAIL.sub("", window["label"]).strip(),
                    "remainingPercent": window["remainingPercent"],
                    "resetsAt": window.get("resetsAt"),
                    "low": window["remainingPercent"] < LOW_PERCENT,
                }
                for window in (account.get("limits") or {}).get("windows", [])
            ],
        }
        for account in usage["accounts"]
    ]


def read_board(list_projects, run=subprocess.run):
    errors = []
    try:
        named = list_projects()
    except sqlite3.Error as e:
        named = []
        errors.append(f"Could not read the project list from {T3_DB} ({e}). Start the board with --project <folder> to name the projects yourself.")

    with ThreadPoolExecutor(max_workers=len(named) + 1) as pool:
        quota = pool.submit(ask_t3, run, ["usage", "limits"], accounts)
        projects = list(pool.map(lambda project: read_project(run, *project), named))
    account_list, quota_error = quota.result()

    if quota_error and all(p["error"] for p in projects):
        reason = projects[0]["error"] if projects else quota_error
        errors.insert(0, f"T3 Code is not answering. {reason}")
        projects, quota_error = [], None
    return {
        "readAt": datetime.now(timezone.utc).isoformat(),
        "errors": errors,
        "projects": projects,
        "accounts": account_list or [],
        "quotaError": quota_error,
    }


class Cache:
    def __init__(self, load):
        self._load = load
        self._lock = threading.Lock()
        self._board = {"readAt": None, "errors": [], "projects": [], "accounts": [], "quotaError": None}
        self._read_at = None
        self._reading = None

    def get(self):
        with self._lock:
            stale = self._read_at is None or time.monotonic() - self._read_at > CACHE_SECONDS
            if stale and self._reading is None:
                self._reading = threading.Event()
                threading.Thread(target=self._read, args=(self._reading,), daemon=True).start()
            reading = self._reading
        if reading:
            reading.wait(ANSWER_SECONDS)
        with self._lock:
            return {**self._board, "refreshing": self._reading is not None}

    def _read(self, done):
        try:
            board = self._load()
            with self._lock:
                self._board, self._read_at = board, time.monotonic()
        finally:
            with self._lock:
                self._reading = None
            done.set()


def make_server(port, load):
    cache = Cache(load)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Another website can point its own domain at 127.0.0.1. The board names client work, so answer only as this machine.
            if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
                self.send_error(403)
            elif self.path == "/":
                self.answer("text/html; charset=utf-8", PAGE)
            elif self.path == "/data.json":
                self.answer("application/json", json.dumps(cache.get()))
            else:
                self.send_error(404)

        def answer(self, content_type, text):
            body = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'",
            )
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def open_page(url):
    try:
        opened = subprocess.run([str(T3), "browser", "open", url], capture_output=True, timeout=T3_TIMEOUT).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        opened = False
    if not opened:
        webbrowser.open(url)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>T3 board</title>
<style>
:root {
  color-scheme: light dark;
  --page: #ffffff; --ink: #191919; --ink-2: #666666; --line: #e7e7e7;
  --accent: #257de0; --accent-track: #cce3fd;
  --critical: #dc3c3d; --critical-track: #f8d5d5;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #0b0b0b; --ink: #efefef; --ink-2: #9c9c9c; --line: #303030;
    --accent: #338ced; --accent-track: #17304d;
    --critical: #dc3c3d; --critical-track: #4a1d1e;
  }
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--page); color: var(--ink);
  font: 13px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
  padding: 16px; max-width: 1080px; margin: 0 auto;
}
ul { list-style: none; }
h1, h2, h3 { font-size: inherit; font-weight: 600; }
h2 { font-size: 15px; margin-bottom: 8px; }
a { color: inherit; text-decoration: none; overflow-wrap: anywhere; }
a:hover { text-decoration: underline; text-underline-offset: 2px; }
a:focus-visible, button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 2px; }
time, .muted { color: var(--ink-2); }
[hidden] { display: none !important; }

header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.alert { display: flex; gap: 8px; align-items: baseline; margin-top: 8px; overflow-wrap: anywhere; }
.icon { width: 11px; height: 11px; flex: none; fill: var(--critical); }

#summary {
  display: grid; grid-template-columns: repeat(4, 1fr) minmax(0, 2fr); gap: 12px;
  margin-top: 12px; padding: 12px 0; border-block: 1px solid var(--line);
}
#summary a { display: block; }
#summary span { display: block; font-size: 12px; color: var(--ink-2); }
#summary strong { font-size: 22px; line-height: 1.2; font-weight: 600; }
#summary small { font-size: 12px; margin-left: 6px; }

section { margin-top: 24px; }
section > div > * + * { margin-top: 16px; }
.head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.row {
  display: grid; grid-template-columns: 88px minmax(0, 1fr) auto; gap: 12px; align-items: baseline;
  padding: 5px 0; border-top: 1px solid var(--line);
}
.head + ul { margin-top: 4px; }
.row time { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.state { color: var(--ink-2); font-variant-numeric: tabular-nums; }
.state.on { color: var(--ink); font-weight: 600; }
.state .icon { margin-right: 5px; }
a.state { color: var(--ink); text-decoration: underline; text-decoration-color: var(--ink-2); text-underline-offset: 2px; }
.note { display: block; color: var(--ink-2); font-size: 12px; }
#needs .row { grid-template-columns: minmax(0, 1fr) auto; padding: 8px 0; }
#needs .row a { font-size: 14px; font-weight: 600; }
#needs .row time { color: var(--ink); }
button {
  font: inherit; color: var(--ink-2); background: none; border: 0; cursor: pointer;
  padding: 5px 0; margin-left: 100px;
}
button:hover { color: var(--ink); }

#quota .head { flex-wrap: wrap; gap: 0 8px; }
#quota .head h3 { flex: 1; white-space: nowrap; }
#quota .head h3 span { font-weight: 400; }
#quota .head time { font-size: 12px; }
.window { display: grid; grid-template-columns: minmax(0, 1fr) auto 38px; column-gap: 10px; align-items: center; padding: 4px 0; }
.window .meter { grid-column: 1 / -1; grid-row: 2; margin-top: 3px; }
.window .left { grid-column: 3; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
.window .reset { grid-column: 2; grid-row: 1; color: var(--ink-2); font-size: 12px; font-variant-numeric: tabular-nums; }
.window .badge { font-weight: 600; white-space: nowrap; margin-left: 6px; }
.meter { height: 6px; border-radius: 3px; background: var(--accent-track); overflow: hidden; }
.meter i { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
.meter.low { background: var(--critical-track); }
.meter.low i { background: var(--critical); }

@media (min-width: 480px) and (max-width: 819px) {
  .window { grid-template-columns: 158px minmax(0, 1fr) 38px 124px; }
  .window .meter { grid-column: 2; grid-row: 1; margin-top: 0; }
  .window .reset { grid-column: 4; }
}
@media (min-width: 820px) {
  #board { display: grid; grid-template-columns: minmax(0, 1fr) 340px; grid-template-rows: auto 1fr; column-gap: 32px; }
  #quota { grid-column: 2; grid-row: 1 / span 2; }
  #needs, #projects { grid-column: 1; }
}
@media (forced-colors: active) {
  .meter { border: 1px solid CanvasText; }
  .meter i { background: CanvasText !important; forced-color-adjust: none; }
}
</style>
</head>
<body>
<header><h1>T3 board</h1><p id="age" class="muted">Reading T3 Code</p></header>
<div id="errors" role="status"></div>
<nav id="summary" aria-label="Summary" hidden></nav>
<main id="board" hidden>
  <section id="needs"><h2>Needs you</h2><div></div></section>
  <section id="projects"><h2>Projects</h2><div></div></section>
  <section id="quota"><h2>Quota left</h2><div></div></section>
</main>
<script>
const REFRESH_MS = 30000, RETRY_MS = 2000, SHOWN = 5;
const expanded = new Set();
let board = null, serverGone = false, drawn = "", timer;

const $ = selector => document.querySelector(selector);

function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) if (value !== null) node.setAttribute(name, value);
  node.append(...children.flat().filter(child => child !== null));
  return node;
}

function icon() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 12 12");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M6 .5 12 11.5H0zM5.3 4.5v3.6h1.4V4.5zM5.3 8.9v1.3h1.4V8.9z");
  path.setAttribute("fill-rule", "evenodd");
  svg.append(path);
  return svg;
}

const count = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;

function span(ms, parts) {
  let minutes = Math.floor(ms / 60000);
  const words = [];
  for (const [unit, size] of [["d", 1440], ["h", 60], ["min", 1]]) {
    if (minutes >= size) words.push(`${Math.floor(minutes / size)} ${unit}`);
    minutes %= size;
  }
  return words.slice(0, parts).join(" ");
}
const ago = ms => ms < 60000 ? "just now" : `${span(ms, 1)} ago`;
const CLOCKS = {
  waiting: ms => `waiting ${span(ms, 2) || "under a minute"}`,
  running: ms => `active ${ago(ms)}`,
  finished: ago,
  checked: ms => `checked ${ago(ms)}`,
  resets: ms => ms > 0 ? `reset ${ago(ms)}` : `resets in ${span(-ms, 2) || "under a minute"}`,
};
function clock(kind, iso, className = null) {
  const exact = new Date(iso).toLocaleString([], {weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
  return el("time", {datetime: iso, title: exact, "data-clock": kind, class: className});
}
function tick() {
  for (const node of document.querySelectorAll("[data-clock]")) {
    const text = CLOCKS[node.dataset.clock](Date.now() - Date.parse(node.dateTime));
    if (node.textContent !== text) node.textContent = text;
  }
  if (!board || !board.readAt) return;
  const seconds = Math.floor((Date.now() - Date.parse(board.readAt)) / 1000);
  $("#age").textContent = seconds < 60 ? `Read ${Math.max(0, seconds)} s ago` : `Read ${ago(seconds * 1000)}`;
}

const threadLink = thread => el("a", {href: thread.link, "data-key": thread.link}, thread.title);
function note(thread) {
  const words = [thread.project, thread.subagents ? `${count(thread.subagents, "subagent")} running` : null, thread.snoozed ? "snoozed" : null];
  const text = words.filter(Boolean).join(", ");
  return text ? el("span", {class: "note"}, text) : null;
}

function drawSummary() {
  const total = list => board.projects.reduce((sum, project) => sum + project[list].length, 0);
  const windows = board.accounts.flatMap(account => account.windows.map(w => ({...w, account: account.name})));
  const lowest = windows.sort((a, b) => a.remainingPercent - b.remainingPercent)[0];
  const tile = (label, value, target, detail = null, low = false) => el("a", {href: target},
    el("span", {}, label), el("strong", {}, value), detail && el("small", {class: "muted"}, low ? icon() : null, low ? " " : null, detail));
  $("#summary").replaceChildren(
    tile("Needs you", total("waiting"), "#needs"),
    tile("Running", total("running"), "#projects"),
    tile("Finished", total("finished"), "#projects"),
    tile("Open PRs", total("pullRequests"), "#projects"),
    lowest ? tile("Lowest quota", percent(lowest), "#quota", `${lowest.account}, ${lowest.label}`, lowest.low) : tile("Lowest quota", "?", "#quota"));
}

function drawNeeds() {
  const waiting = board.projects.flatMap(project => project.waiting.map(thread => ({...thread, project: project.name})));
  waiting.sort((a, b) => a.since < b.since ? -1 : 1);
  const unread = board.projects.filter(project => project.error).length;
  const rows = waiting.map(thread => el("li", {class: "row"},
    el("div", {}, threadLink(thread), note(thread)),
    clock("waiting", thread.since)));
  $("#needs > div").replaceChildren(...[
    rows.length ? el("ul", {}, rows) : null,
    unread ? el("p", {class: "muted"}, `${count(unread, "project")} could not be read, so a thread there may be waiting.`) : null,
    !rows.length && !unread ? el("p", {class: "muted"}, "Nothing is waiting on you.") : null,
  ].filter(Boolean));
  document.title = waiting.length ? `(${waiting.length}) T3 board` : "T3 board";
}

const STATES = {completed: "Finished"};
function threadRow(kind, thread) {
  const status = thread.status[0].toUpperCase() + thread.status.slice(1).replace("_", " ");
  const word = kind === "running" ? "Running" : STATES[thread.status] || status;
  return el("li", {class: "row"},
    el("span", {class: kind === "running" ? "state on" : "state"}, thread.status === "failed" && kind !== "running" ? icon() : null, word),
    el("div", {}, threadLink(thread), note(thread)),
    clock(kind, thread.since));
}
function pullRequestRow(pr) {
  return el("li", {class: "row"},
    el("a", {class: "state", href: pr.url, target: "_blank", rel: "noreferrer", "data-key": pr.url, "aria-label": `Pull request ${pr.number}`}, `PR #${pr.number}`),
    threadLink(pr.thread),
    el("span", {class: "muted", title: pr.repository}, pr.repository.split("/").pop()));
}
function capped(key, rows, what) {
  if (rows.length <= SHOWN) return rows;
  const open = expanded.has(key);
  const button = el("button", {type: "button", "data-key": key, "aria-expanded": String(open)},
    open ? `Show fewer ${what}` : `Show ${rows.length - SHOWN} more ${what}`);
  button.addEventListener("click", () => { open ? expanded.delete(key) : expanded.add(key); draw(); });
  return [...(open ? rows : rows.slice(0, SHOWN)), el("li", {}, button)];
}
function drawProject(project) {
  const counts = [
    project.waiting.length ? `${project.waiting.length} waiting` : null,
    project.running.length ? `${project.running.length} running` : null,
    project.finished.length ? `${project.finished.length} finished` : null,
    project.pullRequests.length ? count(project.pullRequests.length, "open PR") : null,
  ].filter(Boolean).join(", ");
  return el("div", {},
    el("div", {class: "head"}, el("h3", {}, project.name), el("span", {class: "muted"}, counts)),
    project.error ? el("p", {class: "alert"}, icon(), project.error) : null,
    el("ul", {},
      project.running.map(thread => threadRow("running", thread)),
      capped(`${project.name}/finished`, project.finished.map(thread => threadRow("finished", thread)), "finished"),
      capped(`${project.name}/prs`, project.pullRequests.map(pullRequestRow), "pull requests")));
}
function drawProjects() {
  const isQuiet = p => !p.error && !p.waiting.length && !p.running.length && !p.finished.length && !p.pullRequests.length;
  const isActive = p => p.waiting.length + p.running.length > 0;
  const open = board.projects.filter(project => !isQuiet(project));
  const quiet = board.projects.filter(isQuiet).map(project => project.name);
  $("#projects > div").replaceChildren(...[
    ...open.filter(isActive).map(drawProject),
    ...open.filter(project => !isActive(project)).map(drawProject),
    quiet.length ? el("p", {class: "muted"}, `Nothing open in ${quiet.join(", ")}.`) : null,
    board.projects.length || board.errors.length ? null : el("p", {class: "muted"}, "T3 Code has no projects yet."),
  ].filter(Boolean));
}

const percent = w => `${Math.floor(w.remainingPercent)}%`;
function drawAccount(account) {
  return el("div", {},
    el("div", {class: "head"},
      el("h3", {}, account.name, " ", el("span", {class: "muted"}, account.plan)),
      account.checkedAt ? clock("checked", account.checkedAt) : null),
    account.windows.length ? null : el("p", {class: "muted"}, "This account reports no limits."),
    account.windows.map(w => el("div", {class: "window"},
      el("span", {}, w.label, w.low ? el("span", {class: "badge"}, icon(), " Low") : null),
      el("div", {
        class: w.low ? "meter low" : "meter", role: "meter", "aria-label": `${account.name}, ${w.label}, percent left`,
        "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.floor(w.remainingPercent),
      }, el("i", {style: `width:${w.remainingPercent}%`})),
      el("span", {class: "left"}, percent(w)),
      w.resetsAt ? clock("resets", w.resetsAt, "reset") : el("span", {class: "reset"}, "not started"))));
}
function drawQuota() {
  $("#quota > div").replaceChildren(...[
    board.quotaError ? el("p", {class: "alert"}, icon(), board.quotaError) : null,
    ...board.accounts.map(drawAccount),
    board.accounts.length || board.quotaError ? null : el("p", {class: "muted"}, "T3 Code reports no accounts with limits."),
  ].filter(Boolean));
}

function draw() {
  const errors = [...(serverGone ? ["The board server has stopped. This is what it last read."] : []), ...(board ? board.errors : [])];
  $("#errors").replaceChildren(...errors.map(error => el("p", {class: "alert"}, icon(), el("span", {}, error))));
  if (!board || !board.readAt) return;
  const focused = document.activeElement && document.activeElement.dataset.key;
  const readable = board.projects.length > 0 || board.accounts.length > 0 || board.errors.length === 0;
  $("#summary").hidden = $("#board").hidden = !readable;
  drawSummary(); drawNeeds(); drawProjects(); drawQuota(); tick();
  if (focused) { const node = $(`[data-key="${CSS.escape(focused)}"]`); if (node) node.focus(); }
}

async function refresh() {
  clearTimeout(timer);
  try {
    const answer = await fetch("/data.json", {cache: "no-store"});
    if (!answer.ok) throw new Error(answer.status);
    board = await answer.json();
    serverGone = false;
  } catch {
    serverGone = true;
  }
  const content = JSON.stringify([serverGone, {...board, readAt: null, refreshing: null}]);
  if (content !== drawn) { draw(); drawn = content; }
  tick();
  timer = setTimeout(() => { if (!document.hidden) refresh(); }, board && board.refreshing && !serverGone ? RETRY_MS : REFRESH_MS);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(tick, 5000);
refresh();
</script>
</body>
</html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=4317)
    parser.add_argument("--open", action="store_true", help="open the page once the server is up")
    parser.add_argument("--project", action="append", type=Path, metavar="FOLDER",
                        help="show this project instead of the ones T3 Code knows; repeat for more")
    args = parser.parse_args(argv)
    if args.project:
        folders = [folder.expanduser().resolve() for folder in args.project]
        named = [(folder.name, str(folder)) for folder in folders]

        def list_projects():
            return named
    else:
        list_projects = projects_from_t3

    try:
        server = make_server(args.port, lambda: read_board(list_projects))
    except OSError as e:
        sys.exit(f"Could not listen on port {args.port} ({e.strerror}). Pass another one with --port.")
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"T3 board at {url} (Ctrl-C stops it)", flush=True)
    if args.open:
        threading.Thread(target=open_page, args=(url,), daemon=True).start()
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
