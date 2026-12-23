import http.client
import json
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from helpers import ROOT, load

board = load(ROOT / "scripts/t3_board.py")

APP = "/work/app"
SITE = "/work/site"


def thread(id, **fields):
    return {
        "threadId": id,
        "title": f"Title of {id}",
        "link": f"https://app.t3.codes/threads/env/{id}",
        "status": "completed",
        "pullRequests": [],
        "settled": False,
        "snoozed": False,
        "blockedOnThreadWait": False,
        "pendingBackgroundTasks": [],
        "waitingForInput": False,
        "parentThreadId": None,
        "relationshipToParent": None,
        "updatedAt": "2026-12-23T08:00:00.000Z",
        **fields,
    }


def pull_request(number, state="open"):
    return {"number": number, "state": state, "repository": "acme/app", "url": f"https://github.com/acme/app/pull/{number}"}


def account(**fields):
    return {"id": "env:codex", "driver": "codex", "displayName": "Guava", "email": "owner@example.com", "plan": "Team", "limits": None, **fields}


def window(remaining, **fields):
    return {"id": "w", "kind": "weekly", "label": "Weekly", "usedPercent": 100 - remaining, "remainingPercent": remaining, **fields}


class FakeT3:
    def __init__(self, threads=None, usage=None):
        self.threads = threads or {}
        self.usage = {"accounts": []} if usage is None else usage

    def __call__(self, cmd, **kwargs):
        answer = self.usage if cmd[1] == "usage" else self.threads[cmd[cmd.index("--project") + 1]]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, tuple):
            return subprocess.CompletedProcess(cmd, answer[0], "", answer[1])
        return subprocess.CompletedProcess(cmd, 0, json.dumps(answer), "")


def read(threads=None, usage=None):
    t3 = FakeT3(threads, usage)
    return board.read_board(lambda: [(folder.split("/")[-1], folder) for folder in t3.threads], t3)


def titles(rows):
    return [row["title"] for row in rows]


class ThreadsTest(unittest.TestCase):
    def project(self, *threads):
        (project,) = read({APP: list(threads)})["projects"]
        self.assertIsNone(project["error"])
        return project

    def test_a_thread_lands_in_the_list_its_state_calls_for(self):
        project = self.project(
            thread("asks", status="running", waitingForInput=True, updatedAt="2026-12-23T07:10:00.000Z"),
            thread("works", status="running"),
            thread("background", pendingBackgroundTasks=[{"kind": "command"}]),
            thread("done"),
            thread("broke", status="failed", updatedAt="2026-12-23T07:00:00.000Z"),
            thread("settled", settled=True),
        )
        self.assertEqual(titles(project["waiting"]), ["Title of asks"])
        self.assertEqual(project["waiting"][0]["since"], "2026-12-23T07:10:00.000Z")
        self.assertEqual(titles(project["running"]), ["Title of works", "Title of background"])
        self.assertEqual(titles(project["finished"]), ["Title of done", "Title of broke"])

    def test_a_link_opens_the_thread_in_the_app(self):
        project = self.project(thread("mcp%3Aa1"))
        self.assertEqual(project["finished"][0]["link"], "t3code://threads/env/mcp%3Aa1")

    def test_subagents_count_under_their_parent(self):
        def child(id, parent, **fields):
            return thread(id, parentThreadId=parent, relationshipToParent="subagent", **fields)

        project = self.project(
            thread("parent"),
            child("busy", "parent", status="running"),
            child("nested", "busy", status="running"),
            child("over", "parent"),
        )
        self.assertEqual(titles(project["running"]), ["Title of parent"])
        self.assertEqual(project["running"][0]["subagents"], 2)
        self.assertEqual(project["finished"], [])

    def test_a_waiting_subagent_makes_its_parent_wait(self):
        project = self.project(
            thread("parent", status="running"),
            thread("child", parentThreadId="parent", relationshipToParent="subagent", status="running", waitingForInput=True),
        )
        self.assertEqual(titles(project["waiting"]), ["Title of parent"])
        self.assertEqual(project["running"], [])

    def test_a_fork_is_a_thread_of_its_own(self):
        project = self.project(
            thread("origin", settled=True),
            thread("fork", parentThreadId="origin", relationshipToParent="fork", waitingForInput=True),
        )
        self.assertEqual(titles(project["waiting"]), ["Title of fork"])

    def test_an_open_pull_request_shows_once_even_from_settled_threads(self):
        project = self.project(
            thread("old", settled=True, pullRequests=[pull_request(7), pull_request(5, "merged")], updatedAt="2026-12-01T00:00:00.000Z"),
            thread("new", settled=True, pullRequests=[pull_request(7), pull_request(9)]),
        )
        self.assertEqual([pr["number"] for pr in project["pullRequests"]], [9, 7])
        self.assertEqual(project["pullRequests"][1]["thread"]["title"], "Title of new")
        self.assertEqual(project["finished"], [])


class QuotaTest(unittest.TestCase):
    def test_flags_a_window_under_ten_percent(self):
        usage = {"accounts": [account(limits={"checkedAt": "2026-12-23T08:00:00.000Z", "windows": [window(10), window(9.5), window(0)]})]}
        (shown,) = read(usage=usage)["accounts"]
        self.assertEqual([w["low"] for w in shown["windows"]], [False, True, True])
        self.assertEqual((shown["name"], shown["plan"]), ("Guava", "Team"))

    def test_a_window_that_has_not_started_has_no_reset(self):
        usage = {"accounts": [account(limits={"checkedAt": "2026-12-23T08:00:00.000Z", "windows": [window(100)]})]}
        self.assertIsNone(read(usage=usage)["accounts"][0]["windows"][0]["resetsAt"])

    def test_an_account_without_limits_is_still_listed(self):
        (shown,) = read(usage={"accounts": [account()]})["accounts"]
        self.assertEqual(shown["windows"], [])


class FailureTest(unittest.TestCase):
    def test_one_failing_project_leaves_the_others_readable(self):
        data = read({APP: subprocess.TimeoutExpired("t3", 15), SITE: [thread("fine")]})
        app, site = data["projects"]
        self.assertIn("did not answer", app["error"])
        self.assertEqual(app["finished"], [])
        self.assertIsNone(site["error"])
        self.assertEqual(titles(site["finished"]), ["Title of fine"])
        self.assertEqual(data["errors"], [])

    def test_an_unknown_answer_is_a_project_error(self):
        for answer in ([{"id": "renamed fields"}], {"threads": "not a list"}, None):
            with self.subTest(answer=answer):
                (project,) = read({APP: answer})["projects"]
                self.assertTrue(project["error"])

    def test_a_quota_failure_stays_in_the_quota_section(self):
        data = read({APP: [thread("fine")]}, usage=(1, "Usage broke."))
        self.assertEqual(data["quotaError"], "Usage broke.")
        self.assertEqual(data["errors"], [])
        self.assertEqual(titles(data["projects"][0]["finished"]), ["Title of fine"])

    def test_says_once_that_t3_is_down(self):
        down = (1, "No running T3 Code server.")
        data = read({APP: down, SITE: down}, usage=down)
        (error,) = data["errors"]
        self.assertIn("T3 Code is not answering", error)
        self.assertIn("No running T3 Code server.", error)
        self.assertEqual(data["projects"], [])

    def test_a_missing_t3_command_is_an_error_not_a_crash(self):
        missing = FileNotFoundError(2, "No such file or directory")
        self.assertIn("Could not run", read({APP: missing}, usage=missing)["errors"][0])

    def test_an_unreadable_project_list_names_the_way_out(self):
        for problem in ("missing file", "changed table"):
            with self.subTest(problem=problem):
                db = ROOT / "no-such-dir/state.sqlite" if problem == "missing file" else ":memory:"
                data = board.read_board(lambda db=db: board.projects_from_t3(db), FakeT3(usage={"accounts": [account()]}))
                self.assertIn("--project", data["errors"][0])
                self.assertEqual(len(data["accounts"]), 1)


class ServerTest(unittest.TestCase):
    def serve(self, load):
        server = board.make_server(0, load)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_port

    def get(self, port, path, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        self.addCleanup(connection.close)
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        return response.status, response.read().decode()

    def test_serves_the_page_and_its_data_without_an_email(self):
        usage = {"accounts": [
            account(limits={"checkedAt": "2026-12-23T08:00:00.000Z", "windows": [window(4, label="Weekly (owner@example.com)")]}),
            account(displayName="owner@example.com", plan="Team (owner@example.com)"),
        ]}
        threads = {APP: [thread("asks", waitingForInput=True)], SITE: (1, "owner@example.com is signed out.")}
        port = self.serve(lambda: read(threads, usage))

        status, page = self.get(port, "/")
        self.assertEqual(status, 200)
        self.assertIn("<title>T3 board</title>", page)

        status, body = self.get(port, "/data.json")
        self.assertEqual(status, 200)
        self.assertNotIn("example.com", body)
        data = json.loads(body)
        self.assertEqual(titles(data["projects"][0]["waiting"]), ["Title of asks"])
        self.assertEqual([a["name"] for a in data["accounts"]], ["Guava", "codex"])
        self.assertTrue(data["accounts"][0]["windows"][0]["low"])
        self.assertIn("signed out", data["projects"][1]["error"])

    def test_answers_only_as_this_machine(self):
        port = self.serve(read)
        self.assertEqual(self.get(port, "/data.json", Host="board.example")[0], 403)
        self.assertEqual(self.get(port, "/data.json", Host=f"localhost:{port}")[0], 200)

    def test_a_slow_read_does_not_hold_the_answer(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.addCleanup(setattr, board, "ANSWER_SECONDS", board.ANSWER_SECONDS)
        board.ANSWER_SECONDS = 0.05

        def load():
            release.wait(10)
            return read({APP: []})

        port = self.serve(load)
        early = json.loads(self.get(port, "/data.json")[1])
        self.assertEqual((early["readAt"], early["refreshing"]), (None, True))
        release.set()
        board.ANSWER_SECONDS = 10
        late = json.loads(self.get(port, "/data.json")[1])
        self.assertIsNotNone(late["readAt"])
        self.assertFalse(late["refreshing"])


class ProjectListTest(unittest.TestCase):
    def test_reads_live_projects_from_the_database(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "state with space.sqlite"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE projection_projects (title TEXT, workspace_root TEXT, deleted_at TEXT, archived_at TEXT)")
            con.executemany(
                "INSERT INTO projection_projects VALUES (?, ?, ?, ?)",
                [("site", SITE, None, None), ("App", APP, None, None), ("gone", "/gone", "2026", None), ("shelved", "/shelved", None, "2026")],
            )
            con.commit()
            con.close()
            self.assertEqual(board.projects_from_t3(db), [("App", APP), ("site", SITE)])


if __name__ == "__main__":
    unittest.main()
