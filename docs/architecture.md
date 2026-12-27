# Architecture

How the pieces fit, in more detail than the README. Diagrams are written in [D2](https://d2lang.com) in
`docs/diagrams/` and rebuilt with `python3 scripts/build_docs_images.py`.

![Inside the interview room](images/room-architecture.png)

## The parts

| Part | Files | Job |
|---|---|---|
| Planner | `daily.py`, `daily.json` | The 30-day plan (one coding mock and one design session per day) and progress. `start` checks the room and writes the helper's instructions; `done` records a session. Design days can take several sessions: their minutes add up, and `start` continues from the last session's notes. |
| Room server | `interview_room/server.py` | Stdlib HTTP server on port 8777: sessions, the page's API, the bridge to the Copilot helper, grading, notes, the voice and the live board. |
| Page | `interview_room/static/` | One Chrome tab: speech recognition, the shared doc, the live board, captions, voice playback, the end screen. |
| Bridge | `interview_room/agent_bridge.py` | Holds each page turn until the helper answers. A reply is dropped as stale if the candidate said something newer meanwhile. |
| Helper CLI | `interview_room/agent.py` | What the Copilot helper (Claude Opus 5.5, max) runs: `join`, `prompt`, `say`, `silent`, `next`, `doc`, `grade`, `grade-submit`, `notes-submit`. |
| Questions | `interview_room/problems/` | 19 coding questions and 6 design sessions (see below). |
| Grading | `evaluator.py`, `cpp_runner.py`, `harness.py` | Hidden tests on the candidate's code: C++ is compiled with clang++ and run per test with time limits; Python runs in a separate process. |
| Voice | `kokoro_tts.py`, `tools/kokoro_worker.cpp` | Text -> phonemes (own front end) -> Kokoro-82M through sherpa-onnx -> 24 kHz audio. Falls back to the Mac's own voice. |
| Live board | `server.render_d2`, `app.js` (`boardShow`) | The helper writes a D2 file; the server renders it to SVG with `d2` and streams it to the page. Every board is saved. |
| Ladders | `dsa_ladder/`, `sysdesign/` | Build the sheets from LeetCode data (see the README's pipeline diagrams). |

## One turn

![One turn](images/one-turn.png)

1. Chrome's speech recognition turns the candidate's words into text. The page waits for a short pause, then posts
   `/api/turn` with the words and the shared doc.
2. The server queues the turn in the bridge. The helper, waiting in `agent.py next` (or `say`), prints it.
3. The helper replies with `agent.py say "words" [--board file.d2] [--case ID] [--note ...] [--end]`.
4. The reply streams back to the page: actions first (board, test case, end), then the text.
5. The page speaks the text sentence by sentence through `/api/tts` and shows it as captions.

The page filters echo (the microphone hearing the voice) and handles barge-in (the candidate talking over the voice).

## HTTP API

| Endpoint | Used by | What it does |
|---|---|---|
| `GET /api/problems` | page | The question list for the lobby |
| `POST /api/session` | page | Creates a session: level, question, persona, kind (coding or learn) |
| `GET /api/problem` | page | The statement to paste into the doc |
| `GET /api/case` | page | A test case (coding) or a prepared board (design) |
| `GET /api/doc` | page | An earlier session's doc (`?prefill=` continues a session) |
| `POST /api/turn` | page | One turn: waits for the helper's reply and streams it (NDJSON) |
| `POST /api/tts` | page | One sentence of speech (base64 PCM, 24 kHz mono) |
| `POST /api/save` | page | Saves the transcript, doc and events |
| `POST /api/evaluate` | page | Grades a coding mock (hidden tests + helper's verdict) or gets a design session's notes |
| `GET /api/agent/join` | helper | Waits for the newest session no helper has joined (`resume=1` takes over a crashed helper's) |
| `GET /api/agent/prompt` | helper | The interviewer or mentor brief |
| `GET /api/agent/next` | helper | Turns the helper has not seen yet |
| `POST /api/agent/reply` | helper | The helper's words and actions (a D2 board is rendered here) |
| `GET /api/agent/grade_prompt` | helper | After the call: the grading or notes brief (with test results) |
| `POST /api/agent/feedback` / `notes` | helper | The verdict JSON or the study notes |

`/api/token` and `/api/feedback` belong to the older paid engines (Gemini Live and the Claude API, chosen with
`INTERVIEW_ENGINE`). The lobby and `daily.py` always use the free Copilot helper above.

## Question modules

Every module in `interview_room/problems/` is a Python file; the contract is in `problems/__init__.py`.

- **Coding** (`KIND` absent): `STATEMENT` (pasted into the doc), `SPEC` (the interviewer's private notes: solution,
  bugs, hint ladder, follow-ups, calibration), `CASES` (test cases to paste), `hidden_tests()`, `check(got, test)`,
  `entry(ns)` for Python, and `CPP` plus `cpp_args(test)` for C++.
- **Design** (`KIND = "learn"`): `TRACK` (HLD, LLD, GenAI, MLSD), `DURATION_MIN`, `SOURCES` (the real interview
  reports), `STATEMENT`, `SPEC` (the mentor's notes and phase plan) and `CASES` (prepared boards).

New days are built by helpers from instructions that `daily.py builder dsa|design DAY` prints; each must pass its
validator before it is registered in `problems/__init__.py`.

## Sessions

Each session leaves files in `interview_room/sessions/` named after its id (`YYYYMMDD-HHMMSS-xxxxxx`):

| File | What |
|---|---|
| `<id>_meta.json` | Level, question, persona, kind |
| `<id>.json` | Transcript, doc snapshots, events (notes, boards, test cases) |
| `<id>_doc.txt` | The final shared doc |
| `<id>_board_NN.src` / `.svg` | Every live-board diagram |
| `<id>_grade_prompt.txt` | The brief the helper graded from |
| `<id>_feedback.json` / `.md` | The verdict (coding) or `{"kind": "learn", "notes": ...}` (design) |
| `<id>_notes.md` | Study notes (design) |

## The voice

Kokoro's own front end in sherpa-onnx silently skips every word missing from its lexicon (Redis, Kafka, API...), so
`kokoro_tts.py` does the text-to-phoneme step itself:

1. Normalise: `O(n log n)` -> "O of n log n", `10^6` -> "ten to the six", `50ms` -> "fifty milliseconds",
   `unordered_map<string, int>` -> "unordered map of string, int", `100k req/sec` -> "one hundred thousand requests per
   second".
2. Each word: a hand-tuned list (tech words, names), then Kokoro's 178k-word US lexicon, letters for acronyms (API),
   word endings (returns, cached), compounds (hashmap), and espeak-ng for anything else.
3. A persistent worker (`tools/kokoro_worker`, sherpa-onnx C API, 8 threads) keeps the model loaded and makes about
   five seconds of speech per second.

## Tests

See the README's [Tests](../README.md#tests) section. In short: `python3 tests/run_all.py` (smoke, API end to end,
browser end to end) and `--full` (plus every validator). Test servers use their own port and a temporary sessions
folder (`INTERVIEW_PORT`, `ROOM_SESSIONS`), and `daily.py` tests use a copy of the plan (`DAILY_PLAN`).
