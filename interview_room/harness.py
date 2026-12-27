"""Run the candidate's Python code against a problem's hidden tests, in its own process.

    python3 -I harness.py <problem_id> <code_file>   ->  prints one JSON object
"""
import contextlib
import io
import json
import signal
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


class Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise Timeout()


def main():
    from problems import get
    from problems.common import EntryNotFound, short

    pid, code_file = sys.argv[1], sys.argv[2]
    prob = get(pid)
    out = {"language": "python", "compiled": False, "entry": None, "error": None, "warning": None, "results": []}
    code = Path(code_file).read_text()
    try:
        compiled = compile(code, "candidate.py", "exec")
    except SyntaxError as e:
        out["error"] = f"SyntaxError on line {e.lineno}: {e.msg}"
        print(json.dumps(out))
        return
    out["compiled"] = True
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (300, 310))
    except (ImportError, ValueError, OSError):
        pass
    signal.signal(signal.SIGALRM, _alarm)
    ns = {"__name__": "candidate"}
    signal.alarm(10)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            exec(compiled, ns)
    except Timeout:
        out["warning"] = "top-level code ran for over 10 s and was stopped"
    except BaseException as e:  # noqa: BLE001 - candidate code may raise anything, including SystemExit
        out["warning"] = f"top-level code raised {type(e).__name__}: {short(str(e), 120)}"
    finally:
        signal.alarm(0)
    try:
        run = prob.entry(ns)
        out["entry"] = getattr(run, "label", None)
    except EntryNotFound as e:
        out["error"] = f"could not find the entry point: {e}"
        print(json.dumps(out))
        return
    timeouts, started = 0, time.perf_counter()
    for t in prob.hidden_tests():
        res = {"label": t["label"], "scope": t["scope"]}
        if timeouts >= 3 or time.perf_counter() - started > 180:
            res.update(passed=False, skipped=True, detail="not run: stopped after repeated timeouts", ms=0)
            out["results"].append(res)
            continue
        limit = int(t.get("timeout", 10))
        t0 = time.perf_counter()
        signal.alarm(limit)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                got = run(t)
            signal.alarm(0)
            try:
                ok, detail = prob.check(got, t)
            except Exception as e:  # noqa: BLE001
                ok, detail = False, f"output could not be checked: {type(e).__name__}: {short(str(e), 100)}"
            res.update(passed=bool(ok), detail=detail)
        except Timeout:
            timeouts += 1
            res.update(passed=False, detail=f"timed out after {limit} s")
        except RecursionError:
            res.update(passed=False, detail="RecursionError: maximum recursion depth exceeded")
        except MemoryError:
            res.update(passed=False, detail="MemoryError")
        except BaseException as e:  # noqa: BLE001
            frames = traceback.extract_tb(e.__traceback__)
            line = next((f.lineno for f in reversed(frames) if f.filename == "candidate.py"), None)
            res.update(passed=False, detail=f"{type(e).__name__}: {short(str(e), 120)}" + (f" (code line {line})" if line else ""))
        finally:
            signal.alarm(0)
        res["ms"] = round((time.perf_counter() - t0) * 1000)
        out["results"].append(res)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
