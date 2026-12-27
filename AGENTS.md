# Instructions for coding agents

A 30-day Google L4/L5 interview plan with a local voice interview room. See README.md for the full picture.

## Starting a session

- **"start google interview"** (a coding mock): run `python3 daily.py start dsa` and follow the steps it prints.
- **"start system design interview"** (a design learning session): run `python3 daily.py start design` and follow
  the steps it prints.

If the room is not running, start it first with `scripts/run_room.sh`. After the session, record it with
`python3 daily.py done dsa SESSION_ID` (or `design`).

## Rules

- Practice sessions stay on this machine: `interview_room/sessions/` is git-ignored. Do not commit transcripts,
  code or verdicts from it.
- Install nothing from PyPI or npm: the repository runs on the Python standard library, Homebrew and GitHub downloads.
- After changing the room, the planner or a problem module, run `python3 tests/run_all.py`.
