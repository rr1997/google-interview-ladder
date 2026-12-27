# Google Interview Ladder

**A 30-day plan to get ready for Google L4/L5 (and other big-tech) interviews.** Real interview questions sorted from
easy to hard, printable sheets, and a voice interview room that runs on your Mac. In the room, an AI interviewer talks
with you, draws diagrams while it explains, runs hidden tests on your C++ code, and grades you the way Google does.

This is the public copy of my own prep setup: the code, the ladders and the sheets, without my practice sessions or
progress.

<p align="center">
  <img src="docs/images/screens/live-board.png" width="920" alt="A system design session: the mentor explains while the live board shows the diagram">
  <br><sub>A system design session. The live board on top shows a diagram while the mentor talks; the doc below is shared by you and the mentor.</sub>
</p>

## In one minute

- **Every day is one coding mock plus one system design session.** The planner (`daily.py`) picks the next one, and
  the GitHub Copilot CLI starts the interviewer and opens it in Chrome.
- **Everything comes from real interviews:** 3,659 Google interview posts and 1,288 big-tech and AI posts from
  LeetCode Discuss, sorted from easy to hard.
- **The interviewer is Claude Opus 5.5 (max), running in GitHub Copilot.** It speaks with a free, natural voice that
  runs on your Mac and draws diagrams on a live board while it explains.
- **Every session ends with a result.** A coding mock gives hidden C++ tests and a Google-style verdict, from Strong
  No Hire to Strong Hire. A design session gives study notes with every diagram.
- **It is tested end to end,** including a real Chrome that plays a whole session. One command runs every test.

## The sheets (PDF)

<table>
<tr>
<td width="50%"><a href="sheets/30_Day_Interview_Plan.pdf"><img src="docs/images/sheets/30_Day_Interview_Plan_p1.png" alt="30-day interview plan"></a></td>
<td width="50%"><a href="sheets/Google_30_Day_Interview_Sheet.pdf"><img src="docs/images/sheets/Google_30_Day_Interview_Sheet_p2.png" alt="30-day coding sheet calendar"></a></td>
</tr>
<tr>
<td><b><a href="sheets/30_Day_Interview_Plan.pdf">30-day interview plan</a></b> (2 pages). What to do each day: the coding pattern, the design topic, and how much you lead the session that week.</td>
<td><b><a href="sheets/Google_30_Day_Interview_Sheet.pdf">30-day coding sheet</a></b> (21 pages). 188 questions in 30 days, 84 of them original Google questions, with a calendar and a progress log.</td>
</tr>
<tr>
<td><a href="sheets/System_Design_AI_Ladder.pdf"><img src="docs/images/sheets/System_Design_AI_Ladder_p2.png" alt="System design and AI ladder"></a></td>
<td><a href="sheets/Google_L4_L5_LeetCode_Ladder.pdf"><img src="docs/images/sheets/Google_L4_L5_LeetCode_Ladder_p3.png" alt="Google L4/L5 LeetCode ladder"></a></td>
</tr>
<tr>
<td><b><a href="sheets/System_Design_AI_Ladder.pdf">System design + AI ladder</a></b> (23 pages). 30 sessions built from 448 real design questions from big-tech and AI interviews: where each was asked, what interviewers probed, the real follow-ups.</td>
<td><b><a href="sheets/Google_L4_L5_LeetCode_Ladder.pdf">Google L4/L5 LeetCode ladder</a></b> (118 pages). 2,201 Google problems, grouped into 25 patterns and 7 rungs from warm-up to stretch.</td>
</tr>
</table>

Also: [Google_30_Day_Sheet.pdf](sheets/Google_30_Day_Sheet.pdf), a 30-day sheet built from LeetCode's Google tag
instead of interview reports. Every sheet is also attached to the [latest release](https://github.com/rr1997/google-interview-ladder/releases/latest).

## How a day works

<p align="center"><img src="docs/images/daily-routine.png" width="820" alt="Daily routine: a coding mock, a design session and practice"></p>

1. **Coding mock (about 60 minutes).** A real Google question for today's pattern, hidden until the interview starts.
   You think out loud, write C++ in the shared doc, and get pushed on edge cases, complexity and follow-ups. At the
   end, hidden tests run on your code and you get a verdict with scores for algorithms, coding, communication and
   problem solving.
2. **Design session (2 hours).** A real design question (high-level design, low-level design with patterns, GenAI or
   ML system design). The mentor gives you a real-world scenario first, lets you try, then shows the real answer on the
   live board with simple examples. You lead more each week; from day 22 the first hour is a real design interview.
3. **Practice (about 2 hours).** The same day of the 30-day coding sheet. Plan day N is sheet day N.

If a session is cut short, the next "start" continues it from where it stopped.

## What you study

**Coding: 25 patterns in 4 weeks, easy to hard.** Each box shows how many sheet problems use that pattern.

<p align="center"><img src="docs/images/dsa-topics.png" width="920" alt="25 coding patterns, week by week"></p>

**System design + AI: 30 sessions.** The colour is the track. LLD days also teach design patterns, with C++ code.

<p align="center"><img src="docs/images/design-topics.png" width="920" alt="30 design sessions by week and track"></p>

## Inside the interview room

<table>
<tr>
<td width="50%"><img src="docs/images/screens/lobby.png" alt="The lobby"><br><b>The lobby.</b> Pick a coding mock or a design session.</td>
<td width="50%"><img src="docs/images/screens/coding.png" alt="A coding mock"><br><b>A coding mock.</b> The question and the candidate's code in the shared doc, like Google's interview doc.</td>
</tr>
<tr>
<td><img src="docs/images/screens/feedback.png" alt="The verdict"><br><b>The verdict.</b> Hidden tests on a sample solution with one planted bug (140 of 171 passed) and the interviewer's notes.</td>
<td><img src="docs/images/screens/notes.png" alt="Study notes"><br><b>Study notes.</b> After a design session: what was covered, strong and weak points, flashcards and every diagram.</td>
</tr>
</table>

These screenshots come from the browser test, which plays a sample session in a real Chrome (see [Tests](#tests)).

## How it works

<p align="center"><img src="docs/images/big-picture.png" width="920" alt="How everything fits together"></p>

**The big picture.** Real interview posts become two ladders (coding and design). The ladders become the sheets and
the 30-day plan. `daily.py` knows the next day and opens it in the interview room, where a Copilot helper interviews
you. The result goes back into the plan.

<p align="center"><img src="docs/images/room-architecture.png" width="560" alt="Inside the interview room"></p>

**Inside the room.** Chrome turns your speech into text and sends it, with your code, to the room server. The server
holds your turn until the Copilot helper (Claude Opus) replies. The reply is spoken by the Kokoro voice, and any
diagram the helper writes is drawn by d2 on the live board. At the end of a coding mock, hidden tests run on your code.

<p align="center"><img src="docs/images/one-turn.png" width="760" alt="One turn of the conversation"></p>

**One turn, step by step.** A typical answer starts playing within a few seconds; the voice makes about five seconds
of speech per second of work, sentence by sentence.

More detail (every file, the HTTP API, the helper's commands, how grading works):
[docs/architecture.md](docs/architecture.md).

### How the ladders were built

<p align="center"><img src="docs/images/dsa-pipeline.png" width="820" alt="How the coding sheets were built"></p>
<p align="center"><img src="docs/images/design-pipeline.png" width="460" alt="How the design ladder was built"></p>

## Set up (once)

You need a Mac with Apple Silicon, [Homebrew](https://brew.sh), Python 3, Google Chrome, the Xcode command-line tools
(`xcode-select --install`) and the [GitHub Copilot CLI](https://docs.github.com/copilot).

```sh
git clone https://github.com/rr1997/google-interview-ladder.git
cd google-interview-ladder
scripts/setup.sh          # d2, espeak-ng and poppler from Homebrew, the Kokoro voice (about 370 MB), the voice worker
scripts/run_room.sh       # starts the room on http://127.0.0.1:8777 and opens Chrome
```

Nothing is installed from PyPI or npm: everything runs on the Python standard library, Homebrew and GitHub downloads.
No API key is needed: the interviewer runs inside your Copilot CLI session.

## Every day

In the Copilot CLI, ask: **"run `python3 daily.py start dsa` and follow its steps"** (or `start design` for system
design). It prints the helper's prompt file, the link and the steps; Copilot starts the interviewer or mentor (Claude
Opus 5.5, max) and opens Chrome. Click **Join**. Tip: add a line to your Copilot custom instructions so that "start
google interview" and "start system design interview" do this for you.

The planner by hand:

| Command | What it does |
|---|---|
| `python3 daily.py status` | All 30 days: done, ready, or still to build |
| `python3 daily.py next dsa` / `next design` | The next session and its link |
| `python3 daily.py start dsa` / `start design` | Checks the room, writes the helper's instructions |
| `python3 daily.py done dsa SESSION_ID` | Records a finished session (design days add up their sessions) |
| `python3 daily.py queue 3` | The next questions that still need building |
| `python3 daily.py builder dsa 7` | Instructions for a helper that builds day 7's question |
| `python3 daily.py pdf` | Rebuilds `sheets/30_Day_Interview_Plan.pdf` |

### Rebuild the sheets

The PDFs in `sheets/` are ready to print. To rebuild them, first download the Google problem lists (they are not
stored here, see [Data, privacy and credits](#data-privacy-and-credits)):

```sh
python3 scripts/fetch_data.py csv                     # the 20 Oct 2026 lists the sheets use (--ref main: the latest)
python3 dsa_ladder/model.py && python3 dsa_ladder/render.py          # the ladder PDF
python3 dsa_ladder/month_plan.py --source interview                   # the 30-day coding sheet
python3 dsa_ladder/month_plan.py --source company                     # the tag-based 30-day sheet
python3 daily.py pdf                                                  # the 30-day plan
python3 scripts/build_docs_images.py                                  # the images in this README
```

## Tests

```sh
python3 tests/run_all.py            # smoke + API end to end + browser end to end, about 5 minutes
python3 tests/run_all.py --full     # plus every problem validator, about 30 minutes
```

The tests use the voice, so run `scripts/setup.sh` first.

| Stage | What it checks |
|---|---|
| **smoke** (`tests/test_smoke.py`) | Every file compiles; all 19 coding questions grade C++ and Python and have repeatable hidden tests (3,953 in total) whose own answers pass; all 6 design sessions are well formed; the sheets and the plan agree; `daily.py` works on a copy of the plan; the voice speaks every word (Redis, API, `O(n log n)`, `unordered_map<string, int>`); diagrams render |
| **api** (`tests/test_e2e_api.py`) | A full design session through the server: greeting with a diagram, a question, the voice, the goodbye, study notes. A full coding mock: a sample solution passes all 171 main hidden C++ tests; with its one planted bug it fails some. A second helper cannot take over a joined session |
| **browser** (`tests/e2e_browser.mjs`) | A real headless Chrome plays a design session (live board, board history, notes with both diagrams) and a coding mock (question, code, hidden tests, verdict), and takes the screenshots above |
| **validators** (`tests/validators/`) | Each question's hidden tests against correct and deliberately wrong solutions, in C++ and Python (wrong ones must fail, slow ones must time out) |

Every test server uses its own port and a temporary sessions folder, so tests never touch your sessions.

## Folder map

```
daily.py, daily.json      the 30-day plan and your progress (start here)
sheets/                   all PDF sheets
interview_room/           the voice interview room
  server.py               HTTP server, sessions, grading, the bridge to the Copilot helper
  agent.py                the helper's commands (join, say, next, grade, notes-submit...)
  static/                 the page: speech, shared doc, live board, voice playback
  problems/               19 coding questions + 6 design sessions (brief, solution, hints, hidden tests)
  cpp_runner.py           compiles and runs hidden tests on C++ code
  kokoro_tts.py           the voice: text -> phonemes -> Kokoro audio
  sessions/               your sessions, kept out of git: transcript, doc, notes, verdict, diagrams
dsa_ladder/               builds the coding ladder and sheets from LeetCode data
sysdesign/                builds the design ladder from LeetCode Discuss
tests/                    run_all.py, smoke, API and browser end-to-end tests, validators, fixtures
scripts/                  setup.sh, run_room.sh, fetch_data.py, build_docs_images.py
tools/                    the voice worker (kokoro_worker.cpp); the model is downloaded by setup.sh
docs/                     architecture notes, diagrams (D2 sources) and images
```

## Known gaps

- **Timing cannot catch every slow solution.** For a few questions (for example "Range updates"), a simple O(n·q)
  loop in C++ runs fast enough to pass the hidden tests, so the interviewer judges complexity from the code, as in a
  real interview.
- **Speech recognition** is Chrome's, which sends audio to Google. The voice itself runs on your Mac.
- **macOS only** for now (Chrome path, Homebrew, the Apple Silicon voice build).
- **The prompts and question notes call the candidate Rahil** (the author). To use your own name, replace it in
  `daily.py` and `interview_room/` (`grep -rl Rahil daily.py interview_room` lists the files).

## Data, privacy and credits

- **Your sessions stay on your Mac.** `interview_room/sessions/` is kept out of git, and the problem data in this
  repository carries no solved status.
- **LeetCode Discuss posts belong to their authors.** This repository keeps only short summaries of the questions, each
  with a link to its post. `scripts/fetch_data.py` downloads full texts for your own use.
- **The Google problem lists** come from
  [liquidslr/leetcode-company-wise-problems](https://github.com/liquidslr/leetcode-company-wise-problems), which has no
  licence, so `scripts/fetch_data.py csv` downloads them instead of copying them here.
- **No API keys** are stored anywhere: the helpers run inside the Copilot CLI.

Built with: [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) and
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache-2.0) for the voice,
[espeak-ng](https://github.com/espeak-ng/espeak-ng) for rare words, [D2](https://d2lang.com) for diagrams,
[zerotrac's ratings](https://github.com/zerotrac/leetcode_problem_rating) for difficulty, the
[NeetCode roadmap](https://github.com/neetcode-gh/leetcode) for patterns, and LeetCode for the questions. Details and
licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The code and docs are under the [MIT licence](LICENSE).
