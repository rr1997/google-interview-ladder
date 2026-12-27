"""Copilot as the interviewer (free: no API key). The page sends each turn to /api/turn as usual; for "agent" sessions
the turn waits here until the Copilot CLI session (running agent.py) reads it and posts the interviewer's reply, which
then streams back to the page and is spoken with the Mac's voice.
"""
import threading
import time

WAIT_FOR_AGENT = 900          # how long a page turn waits for a reply before giving up
AGENT_IDLE = 45               # seconds without polling after which the page shows "Waiting for Copilot"


class Channel:
    """The turns of one conversation (the interview or the debrief) between the page and the agent."""

    def __init__(self):
        self.cond = threading.Condition()
        self.turns = []            # {"id", "kind", "text", "elapsed", "heard"}
        self.answered = 0          # highest turn id the agent has answered
        self.next_id = 1
        self.doc = ""
        self.doc_seen = None
        self.reply = None          # {"upto", "text", "actions"}
        self.last_poll = 0.0
        self.ended = False


_channels = {}
_lock = threading.Lock()


def channel(sid, mode):
    with _lock:
        return _channels.setdefault((sid, mode), Channel())


def page_turn(ch, kind, text, elapsed, doc, heard, emit):
    """Called by /api/turn: queue the turn, wait for the agent's reply, stream it to the page."""
    with ch.cond:
        tid = ch.next_id
        ch.next_id += 1
        ch.turns.append({"id": tid, "kind": kind, "text": text, "elapsed": elapsed, "heard": heard})
        if doc is not None:
            ch.doc = doc
        ch.cond.notify_all()
        deadline = time.time() + WAIT_FOR_AGENT
        while True:
            r = ch.reply
            if r and r["upto"] >= tid:
                break
            if ch.next_id - 1 > tid:
                emit({"t": "done", "superseded": True})
                return
            if time.time() > deadline:
                emit({"t": "error", "d": "the interviewer (Copilot) did not answer; check the terminal"})
                emit({"t": "done"})
                return
            ch.cond.wait(timeout=5)
            if not emit({"t": "ping", "waiting": time.time() - ch.last_poll > AGENT_IDLE}):
                return
    for a in r["actions"]:
        if not emit({"t": "action", "name": a["name"], "args": a.get("args") or {}}):
            return
    if r["text"]:
        emit({"t": "text", "d": r["text"]})
    emit({"t": "done"})


def agent_next(ch, timeout, after=0):
    """Called by the agent: wait for unanswered turns newer than `after` (or the end of the conversation). With
    after = 0 every unanswered turn is returned again (used when a reply went stale)."""
    with ch.cond:
        deadline = time.time() + timeout
        while True:
            ch.last_poll = time.time()
            floor = max(ch.answered, after)
            new = [t for t in ch.turns if t["id"] > floor]
            if new or ch.ended or time.time() >= deadline:
                break
            ch.cond.wait(timeout=min(5, max(0.1, deadline - time.time())))
        changed = ch.doc != ch.doc_seen
        ch.doc_seen = ch.doc
        return {"turns": new, "upto": new[-1]["id"] if new else floor, "ended": ch.ended,
                "doc": ch.doc if changed else None}


def agent_reply(ch, upto, text, actions):
    """Called by the agent. A reply is dropped when he has said something newer since the agent read the turns."""
    with ch.cond:
        ch.last_poll = time.time()
        if any(t["id"] > upto for t in ch.turns):
            return {"stale": True}
        ch.answered = max(ch.answered, upto)
        ch.reply = {"upto": upto, "text": text, "actions": actions}
        ch.cond.notify_all()
        return {"ok": True}


def end(sid, mode="interview"):
    ch = channel(sid, mode)
    with ch.cond:
        ch.ended = True
        ch.cond.notify_all()
