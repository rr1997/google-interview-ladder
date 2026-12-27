#!/usr/bin/env python3
"""Run every test, one command:

    python3 tests/run_all.py                 smoke + API end-to-end + browser end-to-end   (about 5 minutes)
    python3 tests/run_all.py --full          ... plus every problem validator                (about 25 more minutes)
    python3 tests/run_all.py --only browser --shots docs/images/screens   (refresh the README screenshots)

Stages: smoke (tests/test_smoke.py), api (tests/test_e2e_api.py), browser (tests/e2e_browser.mjs, real headless
Chrome), validators (tests/validators/*.py: hidden tests checked against correct and deliberately wrong solutions).
Every server the tests start uses its own port and a temporary sessions folder; your real sessions are never touched.
"""
import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from helpers import PY, REPO, ROOM, Room  # noqa: E402

OUT = HERE / "out"  # one log per stage and validator (not committed)
LEARN = ["sd_ratelimiter", "sd_lrucache", "sd_aiagent", "sd_recsys", "sd_notification", "sd_ratelimiter_lld"]


def run(name, cmd, cwd=REPO, env=None):
    OUT.mkdir(exist_ok=True)
    log = OUT / f"{name}.log"
    t0 = time.time()
    with open(log, "w") as f:
        code = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    secs = time.time() - t0
    tail = log.read_text().strip().splitlines()[-1:] or [""]
    print(f"{'ok  ' if code == 0 else 'FAIL'}  {name:<26} {secs:6.0f} s   {tail[0][:90]}", flush=True)
    return code == 0


def browser(shots):
    node = shutil.which("node")
    if not node:
        print("skip  browser                    (node is not installed)")
        return True
    with Room() as room:
        cmd = [node, str(HERE / "e2e_browser.mjs")] + (["--shots", str(Path(shots).resolve())] if shots else [])
        return run("browser", cmd, env=room.env)


def validators():
    ok = True
    files = sorted(p for p in (HERE / "validators").glob("validate_*.py") if p.name != "validate_learn.py")
    for f in files:
        ok &= run(f.stem, [PY, str(f)], cwd=ROOM)
    return run("validate_learn", [PY, str(HERE / "validators" / "validate_learn.py"), *LEARN], cwd=ROOM) and ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true", help="also run every problem validator (about 25 minutes)")
    ap.add_argument("--only", help="comma-separated stages: smoke,api,browser,validators")
    ap.add_argument("--shots", help="save the browser test's screenshots to this folder")
    a = ap.parse_args()
    stages = a.only.split(",") if a.only else ["smoke", "api", "browser"] + (["validators"] if a.full else [])
    print(f"Running: {', '.join(stages)}   (logs in {OUT.relative_to(REPO)}/)")
    t0, ok = time.time(), True
    for s in stages:
        if s == "smoke":
            ok &= run("smoke", [PY, str(HERE / "test_smoke.py"), "-v"])
        elif s == "api":
            ok &= run("api", [PY, str(HERE / "test_e2e_api.py"), "-v"])
        elif s == "browser":
            ok &= browser(a.shots)
        elif s == "validators":
            ok &= validators()
        else:
            sys.exit(f"unknown stage {s!r}")
    print(f"\n{'ALL PASSED' if ok else 'SOME TESTS FAILED'} in {(time.time() - t0) / 60:.1f} min")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
