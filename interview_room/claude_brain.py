"""Claude as the interviewer. The Claude API has no live voice mode, so the room chains three pieces:

    Chrome's speech recognition (in the page)  ->  this module: the conversation with the Claude API (streamed, with the
    room's tools)  ->  macOS `say` with the Mac's built-in voices, one sentence at a time.

Credentials (never sent to the browser), first match wins: ANTHROPIC_API_KEY, an API key in the macOS Keychain item
"anthropic-interview-room", ANTHROPIC_AUTH_TOKEN, or the `ant auth login` sign-in (a short-lived token that
`ant auth print-credentials` renews). Only the standard library is used (PyPI is blocked on this Mac).
"""
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave

API = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/") + "/v1"
API_VERSION = "2023-06-01"
KEYCHAIN_SERVICE = "anthropic-interview-room"
ANT = shutil.which("ant") or "/opt/homebrew/bin/ant"
NO_CREDENTIALS = ("no Claude sign-in found; run `ant auth login` in Terminal "
                  "(or store an API key in the Keychain item 'anthropic-interview-room')")
INTERVIEWER_MODELS = ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"]
GRADER_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5"]
MAX_TOOL_ROUNDS = 4
_cache = {}
_cache_lock = threading.Lock()


class ClaudeError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------- key, HTTP, models
def _keychain_key():
    if not _cache.get("key"):
        try:
            p = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
                               capture_output=True, text=True, timeout=10)
            _cache["key"] = p.stdout.strip() if p.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            _cache["key"] = ""
    return _cache["key"]


def _ant_token(refresh=False):
    """Token from the `ant auth login` sign-in; `print-credentials` renews it when it is expired or near expiry."""
    now = time.time()
    tok, at = _cache.get("ant_token", ""), _cache.get("ant_at", 0)
    if not refresh and now - at < (240 if tok else 5):
        return tok
    tok = ""
    if os.path.exists(ANT):
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
        try:
            p = subprocess.run([ANT, "auth", "print-credentials", "--access-token"], capture_output=True, text=True,
                               timeout=30, env=env)
            out = p.stdout.strip()
            if p.returncode == 0 and out and not re.search(r"\s", out):
                tok = out
        except (OSError, subprocess.TimeoutExpired):
            pass
    _cache["ant_token"], _cache["ant_at"] = tok, now
    return tok


def credentials(refresh=False):
    """(auth headers, source). An API key wins; otherwise a bearer token from the sign-in."""
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip() or _keychain_key()
    if key:
        return {"x-api-key": key}, "key"
    tok = os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip() or _ant_token(refresh)
    if tok:
        return {"authorization": f"Bearer {tok}"}, "signin"
    return None, None


def available():
    return credentials()[0] is not None


def _explain(code, body, source="key"):
    try:
        msg = (json.loads(body).get("error") or {}).get("message") or ""
    except ValueError:
        msg = body[:200]
    if code == 401:
        return ("your Claude sign-in has expired or was revoked; run `ant auth login` again" if source == "signin"
                else "the Claude API key was rejected; create a new key in the Claude Console and store it again")
    if "credit balance" in msg.lower():
        return "your Claude API credit balance is too low; add credit in the Claude Console under Billing"
    if code == 429:
        return f"Claude API rate limit reached; wait a minute ({msg[:160]})"
    if code in (500, 502, 503, 504, 529):
        return f"the Claude API is busy right now (HTTP {code}); try again in a minute"
    return f"Claude API error {code}: {msg[:240]}"


def _open(path, body=None, timeout=60):
    data = None if body is None else json.dumps(body).encode()
    for attempt in range(2):
        auth, source = credentials(refresh=attempt > 0)
        if not auth:
            raise ClaudeError(NO_CREDENTIALS)
        req = urllib.request.Request(API + path, data=data, method="GET" if body is None else "POST",
                                     headers={"content-type": "application/json", "anthropic-version": API_VERSION, **auth})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code == 401 and source == "signin" and attempt == 0:
                continue  # the cached sign-in token may have just expired; get a fresh one and retry once
            raise ClaudeError(_explain(e.code, text, source), e.code) from None
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            raise ClaudeError(f"cannot reach the Claude API ({getattr(e, 'reason', e)})") from None
    raise ClaudeError(NO_CREDENTIALS)


def models():
    with _cache_lock:
        if "models" not in _cache:
            with _open("/models?limit=100", timeout=20) as r:
                _cache["models"] = [m["id"] for m in json.load(r).get("data", [])]
        return _cache["models"]


def pick_model(prefs, env):
    """The first preferred model this key can use (the Models API lists newest first)."""
    if os.environ.get(env):
        return os.environ[env]
    try:
        have = models()
    except ClaudeError:
        return prefs[0]
    for m in prefs:
        if m in have:
            return m
    for family in ("sonnet", "opus", "haiku"):
        for m in have:
            if family in m:
                return m
    return prefs[0]


def preflight():
    """A one-token request before an interview starts: catches a bad key, no credit or no model access early."""
    model = pick_model(INTERVIEWER_MODELS, "INTERVIEW_CLAUDE_MODEL")
    with _open("/messages", {"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "Hi"}]},
               timeout=30) as r:
        r.read()


# ---------------------------------------------------------------- streaming
def _shutdown(resp):
    """Interrupt a streaming read that another thread is blocked in."""
    try:
        resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)
    except Exception:  # noqa: BLE001 - best effort; the reader also checks cancelled() on every event
        pass


def stream_message(body, on_text, cancelled, holder=None):
    """Stream POST /v1/messages. Returns (content_blocks, stop_reason, usage). stop_reason is "cancelled" when
    cancelled() became true or the stream was shut down from another thread."""
    resp = _open("/messages", dict(body, stream=True), timeout=60)
    if holder is not None:
        holder.resp = resp
    blocks, stop, usage, cur = [], None, {}, None
    try:
        for raw in resp:
            if cancelled():
                stop = "cancelled"
                break
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            ev = json.loads(line[5:])
            kind = ev.get("type")
            if kind == "message_start":
                usage.update((ev.get("message") or {}).get("usage") or {})
            elif kind == "content_block_start":
                cur = dict(ev["content_block"])
                if cur["type"] == "text":
                    cur["text"] = ""
                elif cur["type"] == "tool_use":
                    cur["_json"] = ""
                blocks.append(cur)
            elif kind == "content_block_delta" and cur is not None:
                d = ev.get("delta") or {}
                if d.get("type") == "text_delta":
                    cur["text"] += d["text"]
                    on_text(d["text"])
                elif d.get("type") == "input_json_delta":
                    cur["_json"] += d.get("partial_json", "")
            elif kind == "content_block_stop" and cur is not None:
                if cur["type"] == "tool_use":
                    raw_json = cur.pop("_json")
                    cur["input"] = json.loads(raw_json) if raw_json.strip() else {}
                cur = None
            elif kind == "message_delta":
                stop = (ev.get("delta") or {}).get("stop_reason") or stop
                usage.update(ev.get("usage") or {})
            elif kind == "error":
                raise ClaudeError("Claude API stream error: " + str((ev.get("error") or {}).get("message", ""))[:200])
    except (OSError, ValueError, AttributeError) as e:
        if not cancelled():
            raise ClaudeError(f"the Claude API stream broke ({type(e).__name__})") from None
        stop = "cancelled"
    finally:
        if holder is not None:
            holder.resp = None
        try:
            resp.close()
        except Exception:  # noqa: BLE001
            pass
    return blocks, stop, usage


def _clean_blocks(blocks, cancelled):
    """Content that is safe to keep in the history: no empty text, and no tool calls that will not get a result."""
    out = []
    for b in blocks:
        b = {k: v for k, v in b.items() if k != "_json"}
        if b["type"] == "text":
            if b["text"].strip():
                out.append(b)
        elif b["type"] == "tool_use":
            if not cancelled and "input" in b:
                out.append(b)
        elif not cancelled:
            out.append(b)
    return out


# ---------------------------------------------------------------- conversations
class Conversation:
    """One Claude conversation (the interview or the debrief), kept in memory and saved next to the session."""

    def __init__(self, path):
        self.path = path
        try:
            self.messages = json.loads(path.read_text())
        except (OSError, ValueError):
            self.messages = []
        self.lock = threading.Lock()
        self.gen = 0
        self.resp = None

    def save(self):
        self.path.write_text(json.dumps(self.messages, indent=1))


_convs = {}
_convs_lock = threading.Lock()


def conversation(path):
    with _convs_lock:
        conv = _convs.get(str(path))
        if conv is None:
            conv = _convs[str(path)] = Conversation(path)
        return conv


def _add_user(messages, blocks):
    if messages and messages[-1]["role"] == "user":
        messages[-1]["content"] = list(messages[-1]["content"]) + blocks
    else:
        messages.append({"role": "user", "content": blocks})


def _mark_heard(message, heard):
    """Rahil cut the reply off: keep only what he actually heard, so the model knows what was said."""
    texts = [b for b in message["content"] if b["type"] == "text"]
    if not texts:
        return
    heard = (heard or "").strip()
    note = (f"{heard} [Rahil interrupted you here and did not hear the rest]" if heard
            else "[Rahil interrupted you before he heard any of this reply]")
    first = texts[0]
    message["content"] = [b for b in message["content"] if b["type"] != "text" or b is first]
    first["text"] = note


def _request_messages(messages, extra_blocks):
    """Copy of the history for one request: a cache breakpoint on the newest stored block, then the uncached extras
    (the current doc), which are never stored."""
    msgs = json.loads(json.dumps(messages))
    last = msgs[-1]
    last["content"][-1]["cache_control"] = {"type": "ephemeral"}
    last["content"] = last["content"] + list(extra_blocks)
    return msgs


def run_turn(conv, *, model, system, tools, user_blocks, extra_blocks, heard, emit, act, max_tokens=400):
    """Run one turn: add the new user content, stream the reply, run tools, repeat until the model stops.
    emit(event) returns False once the browser has gone away. A newer turn on the same conversation cancels this one."""
    conv.gen += 1
    me = conv.gen
    if conv.resp is not None:
        _shutdown(conv.resp)
    with conv.lock:
        if me != conv.gen:
            emit({"t": "done", "superseded": True})
            return
        gone = [False]

        def out(ev):
            if not gone[0] and not emit(ev):
                gone[0] = True

        def cancelled():
            return me != conv.gen or gone[0]

        if heard is not None and conv.messages and conv.messages[-1]["role"] == "assistant":
            _mark_heard(conv.messages[-1], heard)
        _add_user(conv.messages, user_blocks)
        t0, usage_total = time.time(), {}
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                body = {"model": model, "max_tokens": max_tokens, "system": system,
                        "messages": _request_messages(conv.messages, extra_blocks)}
                if tools:
                    body["tools"] = tools
                first = [None]

                def on_text(d):
                    if first[0] is None:
                        first[0] = time.time() - t0
                    out({"t": "text", "d": d})

                blocks, stop, usage = stream_message(body, on_text, cancelled, conv)
                for k, v in usage.items():
                    if isinstance(v, int):
                        usage_total[k] = usage_total.get(k, 0) + v
                blocks = _clean_blocks(blocks, stop == "cancelled")
                if blocks:
                    conv.messages.append({"role": "assistant", "content": blocks})
                if stop != "tool_use":
                    break
                results = [{"type": "tool_result", "tool_use_id": b["id"], "content": act(b["name"], b.get("input") or {}, out)}
                           for b in blocks if b["type"] == "tool_use"]
                conv.messages.append({"role": "user", "content": results})
                if cancelled():
                    break
        except ClaudeError as e:
            out({"t": "error", "d": str(e)})
        finally:
            conv.save()
        out({"t": "done", "ms": round((time.time() - t0) * 1000), "usage": usage_total})


# ---------------------------------------------------------------- one-shot JSON (grading)
def parse_json(text):
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(t)
    except ValueError:
        i, j = t.find("{"), t.rfind("}")
        if i >= 0 and j > i:
            return json.loads(t[i:j + 1])
        raise


def complete_json(prompt, system):
    """Grade with the best available model. Retries overloads, then falls back to the next model; drops adaptive
    thinking if the model does not accept it. Returns (parsed_json, model)."""
    chain = []
    for m in [pick_model(GRADER_MODELS, "INTERVIEW_CLAUDE_EVAL_MODEL")] + GRADER_MODELS:
        if m not in chain:
            chain.append(m)
    errors = []
    for model in chain:
        think = True
        for pause in (0, 10, 25):
            if pause:
                time.sleep(pause)
            body = {"model": model, "max_tokens": 16000, "system": system,
                    "messages": [{"role": "user", "content": prompt}]}
            if think:
                body.update(thinking={"type": "adaptive"}, output_config={"effort": "medium"})
            try:
                with _open("/messages", body, timeout=600) as r:
                    data = json.load(r)
                text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
                return parse_json(text), model
            except ClaudeError as e:
                errors.append(f"{model}: {e}")
                if e.status == 400 and think and re.search(r"thinking|effort|output_config", str(e), re.I):
                    think = False
                    continue
                if e.status not in (429, 500, 502, 503, 504, 529):
                    break
            except ValueError as e:
                errors.append(f"{model}: reply was not valid JSON ({e})")
    raise ClaudeError("grading with Claude failed (" + "; ".join(errors[-4:]) + ")")


# ---------------------------------------------------------------- the Mac's voices
def installed_voices():
    with _cache_lock:
        if "voices" not in _cache:
            p = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=30)
            names = set()
            for line in p.stdout.splitlines():
                m = re.match(r"^(.*?)\s+[a-z]{2,3}_[A-Z0-9]{2,3}\s+#", line)
                if m:
                    names.add(m.group(1).strip())
            _cache["voices"] = names
        return _cache["voices"]


def choose_voice(prefs):
    have = installed_voices()
    return next((v for v in prefs if v in have), "Samantha")


def speakable(text):
    """Safety net for text-to-speech; the prompt already asks for plain spoken English."""
    t = text.replace("[WAIT]", " ")
    t = re.sub(r"\[\[|\]\]", " ", t)
    t = re.sub(r"[`*_#>|~]", " ", t)
    t = re.sub(r"\bO\(\s*([^()]*?)\s*\)", r"O of \1", t)
    t = re.sub(r"(\w)\s*\^\s*(\w)", r"\1 to the \2", t)
    t = re.sub(r"\b([a-z]+)([A-Z])\b", r"\1 \2", t)
    return re.sub(r"\s+", " ", t).strip()[:1500]


def tts(text, voice):
    """Speak text with a Mac voice. Returns raw 16-bit mono PCM at 24 kHz (the format the room plays)."""
    t = speakable(text)
    if not t:
        return b""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "s.wav")
        p = subprocess.run(["say", "-v", voice, "-o", out, "--file-format=WAVE", "--data-format=LEI16@24000", "-f", "-"],
                           input=t, capture_output=True, text=True, timeout=60)
        if p.returncode != 0 or not os.path.exists(out):
            raise ClaudeError("the Mac voice could not speak: " + (p.stderr.strip()[:160] or f"exit {p.returncode}"))
        with wave.open(out) as w:
            return w.readframes(w.getnframes())
