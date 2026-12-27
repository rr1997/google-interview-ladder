"""Shared helpers for the room's end-to-end tests: an isolated server, the helper CLI (agent.py) and page turns.

Every test server runs on its own port with its own temporary sessions folder, so tests never touch your real
sessions or a room that is running.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOM = REPO / "interview_room"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
PY = sys.executable or "python3"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Room:
    """A room server on a free port with a temporary sessions folder. Use as a context manager."""

    def __init__(self):
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.tmp = tempfile.TemporaryDirectory(prefix="room-test-")
        self.sessions = Path(self.tmp.name)
        self.env = dict(os.environ, INTERVIEW_PORT=str(self.port), INTERVIEW_URL=self.url, ROOM_URL=self.url,
                        ROOM_SESSIONS=str(self.sessions), PYTHONDONTWRITEBYTECODE="1")
        self.proc = None

    def __enter__(self):
        self.log = open(self.sessions / "server.log", "w")
        self.proc = subprocess.Popen([PY, "server.py"], cwd=ROOM, env=self.env, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(150):
            try:
                self.get("/api/problems", timeout=2)
                return self
            except OSError:
                if self.proc.poll() is not None:
                    raise RuntimeError("the test server exited: " + (self.sessions / "server.log").read_text()[-2000:])
                time.sleep(0.1)
        raise RuntimeError("the test server did not start")

    def __exit__(self, *exc):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.log.close()
        self.tmp.cleanup()

    # ------------------------------------------------------------------ HTTP
    def get(self, path, timeout=30):
        with urllib.request.urlopen(self.url + path, timeout=timeout) as r:
            return json.load(r)

    def post(self, path, body, timeout=300):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)

    def session(self, problem, level="L4"):
        return self.post("/api/session", {"level": level, "problem": problem, "engine": "agent"})

    def page_turn(self, sid, text, kind="candidate", doc=""):
        """What the page does after each thing he says: POST /api/turn and read the streamed reply (a thread)."""
        return PageTurn(self, sid, text, kind, doc)

    # ------------------------------------------------------------------ the helper CLI
    def agent(self, *args, timeout=300, check=True):
        p = subprocess.run([PY, "agent.py", *map(str, args)], cwd=ROOM, env=self.env, capture_output=True, text=True,
                           timeout=timeout)
        if check and p.returncode != 0:
            raise AssertionError(f"agent.py {' '.join(map(str, args))} failed ({p.returncode}):\n{p.stdout}\n{p.stderr}")
        return p.stdout + p.stderr

    def agent_bg(self, *args):
        """Start agent.py without waiting (say/next block until his next turn). Returns a Popen."""
        return subprocess.Popen([PY, "agent.py", *map(str, args)], cwd=ROOM, env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)


class PageTurn(threading.Thread):
    """One page turn in the background: the events streamed back (text, actions) end up in .events."""

    def __init__(self, room, sid, text, kind, doc):
        super().__init__(daemon=True)
        self.room, self.events, self.error = room, [], None
        self.body = {"session_id": sid, "mode": "interview", "kind": kind, "text": text, "doc": doc, "elapsed_sec": 1}
        self.start()

    def run(self):
        req = urllib.request.Request(self.room.url + "/api/turn", data=json.dumps(self.body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                for line in r:
                    if line.strip():
                        ev = json.loads(line)
                        if ev.get("t") != "ping":
                            self.events.append(ev)
        except Exception as e:  # noqa: BLE001 - reported by the test
            self.error = e

    def finish(self, timeout=60):
        self.join(timeout)
        if self.is_alive():
            raise AssertionError("the page turn got no reply")
        if self.error:
            raise self.error
        return self

    def text(self):
        return "".join(e.get("d", "") for e in self.events if e.get("t") == "text")

    def actions(self, name=None):
        return [e for e in self.events if e.get("t") == "action" and (name is None or e.get("name") == name)]


class Background(threading.Thread):
    """Run a blocking call (e.g. /api/evaluate, which waits for the helper's notes) in a thread."""

    def __init__(self, fn, *args):
        super().__init__(daemon=True)
        self.fn, self.args, self.result, self.error = fn, args, None, None
        self.start()

    def run(self):
        try:
            self.result = self.fn(*self.args)
        except Exception as e:  # noqa: BLE001 - reported by the test
            self.error = e

    def finish(self, timeout=300):
        self.join(timeout)
        if self.is_alive():
            raise AssertionError("the background call did not finish")
        if self.error:
            raise self.error
        return self.result


def wait_until(cond, timeout=30, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return False


BUG_LINE = "if (left + 1 == right) break;"  # the planted bug in fixtures/day1_doc.txt


def day1_code(fixed):
    """A sample Day 1 solution with one planted bug; fixed=True removes the buggy line."""
    doc = (FIXTURES / "day1_doc.txt").read_text()
    if fixed:
        doc = "\n".join(l for l in doc.split("\n") if BUG_LINE not in l)
    return doc
