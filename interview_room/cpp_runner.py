"""Compile the candidate's C++ and run it against a problem's hidden tests.

A problem opts in with
  CPP = {scope: {"params": [kind, ...], "returns": kind, "names": [...], "require": (...), "exclude": (...),
                 "void_param": index}}             scope is "base" or "followup"
  cpp_args(test) -> the argument values in parameter order
Parameter kinds: "int" (any integer type), "vec" (vector of integers), "grid" (vector of vectors of integers),
"svec" (vector of strings without spaces), "pairs" (vector of pairs of integers: std:: or not, int, long long or another
integer type, any spacing; the value is a list of 2-item lists or tuples), "cgrid" (vector of vectors of char, or of
one-letter strings; the value is a list of rows, each a string or a list of one-letter strings, without spaces).
A parameter's kind may also be a tuple of alternatives, such as ("grid", "pairs") or ("svec", "cgrid"): the function's
parameter may have any of those types, and the value (one that suits them all, e.g. [[a, b], ...] or a list of row
strings) is sent as the kind its type matches.
Return kinds: "int", "bool", "vec", "svec", "grid", "pairs". "grid" and "pairs" are printed by one overloaded helper
(__pgrid) and parsed alike, as a list of integer lists: each item of the returned container becomes one list (a
vector or array as it is, a pair or tuple as its 2 or more values, a lone integer as a 1-item list). So a
vector<pair<int, int>>, a vector<vector<int>>, a vector<array<int, 2>> or a map<int, int> all arrive as [[a, b], ...],
and check() gets lists, never tuples (rows keep the length the code gave them; check() judges it).
If the function returns void, the argument at void_param is printed instead
(for solutions that change a vector in place). Outputs are checked with the problem's own check(got, test).
A scope with void_param may also set "scalar_as_void": True; a function returning an integer or bool (say, a count)
is then treated like a void one and the argument at void_param is printed.
A scope may set "entry": the name of a free function defined in CPP_POSTLUDE (below), which is then called for that
scope instead of one of the candidate's functions ("params" and "returns" describe it; no name matching is done).

Optional module hooks, for problems where the candidate calls an API that the tests provide, or where the tests drive
his class (a module without them runs exactly as before):
  CPP_PRELUDE      C++ code placed after the standard preamble, before the candidate's code (e.g. the API)
  CPP_POSTLUDE     C++ code placed after the candidate's code, before the generated driver, so that an adapter can call
                   his classes or functions (e.g. run a list of operations on his class; make its function a scope's
                   "entry"). A compiler error inside it (his class lacks a method, say) is reported as
                   "where the tests call the code: <message>"
  CPP_SETUP_READ   C++ statements run at the start of every __run_<scope>, before the parameters are read
  cpp_setup(test)  tokens written to stdin after the scope name, before the parameters (read by CPP_SETUP_READ)
  CPP_STRIP        regex for the head of the candidate's own declarations or stubs of what the prelude provides (e.g.
                   "bool isValid(string s)"); each match is removed with its ';' or its { } body before anything else,
                   keeping the line breaks so that compiler line numbers still match his code
"""
import re
import resource
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from problems import get

ROOT = Path(__file__).resolve().parent
SHIM = ROOT / "cpp_shim"
CXX = shutil.which("clang++") or shutil.which("g++")
HEADERS = ("algorithm array bitset cassert cctype cfloat climits cmath complex cstdint cstdio cstdlib cstring deque "
           "functional iomanip iostream iterator limits list map memory numeric optional queue random set sstream stack "
           "string string_view tuple unordered_map unordered_set utility variant vector").split()
PREAMBLE = "#include <bits/stdc++.h>\nusing namespace std;\n"
INT = (r"(?:int|long|long\s+long|long\s+int|short|int64_t|int32_t|unsigned|unsigned\s+int|unsigned\s+long\s+long|"
       r"size_t)")
KIND_RE = {
    "int": re.compile(r"^" + INT + r"$"),
    "vec": re.compile(r"^(?:std::)?vector\s*<\s*" + INT + r"\s*>$"),
    "grid": re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?vector\s*<\s*" + INT + r"\s*>\s*>$"),
    "svec": re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?string\s*>$"),
    "pairs": re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?pair\s*<\s*" + INT + r"\s*,\s*" + INT + r"\s*>\s*>$"),
    "cgrid": re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?vector\s*<\s*(?:char|(?:std::)?string)\s*>\s*>$"),
}
FUNC = re.compile(r"\b([A-Za-z_]\w*)\s*\(([^()]*)\)\s*(?:const\s*)?(?:noexcept\s*)?(?:override\s*)?\{")
NOT_FUNCS = {"if", "for", "while", "switch", "catch", "return", "sizeof", "main", "__candidate_main"}
PROSE = re.compile(r"^\s*[A-Za-z][^;{}=<>\[\]#/\"]*$")
SIGNALS = {6: "abort", 8: "arithmetic error", 10: "bus error", 11: "segmentation fault"}


def _shim():
    p = SHIM / "bits" / "stdc++.h"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(f"#include <{h}>\n" for h in HEADERS))


def _split_params(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [p.strip() for p in out if p.strip() and p.strip() != "void"]


def _param_type(p):
    p = re.sub(r"=.*$", "", p).strip()
    m = re.match(r"^(.*?)([A-Za-z_]\w*)\s*$", p)
    t = m.group(1) if m and m.group(1).strip() else p
    t = re.sub(r"\bconst\b|&|\s+(?=[<>])|(?<=[<>])\s+", "", t).strip()
    return re.sub(r"\s+", " ", t)


def _class_ranges(code):
    ranges = []
    for m in re.finditer(r"\b(?:class|struct)\s+([A-Za-z_]\w*)[^;{()]*\{", code):
        depth, i = 0, m.end() - 1
        while i < len(code):
            if code[i] == "{":
                depth += 1
            elif code[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        ranges.append((m.end(), i, m.group(1)))
    return ranges


def find_functions(code):
    classes = _class_ranges(code)
    out = []
    for m in FUNC.finditer(code):
        name = m.group(1)
        if name in NOT_FUNCS:
            continue
        owner = next((c for a, b, c in classes if a <= m.start() < b), None)
        if owner == name:
            continue
        start = max(code.rfind(c, 0, m.start()) for c in "\n;{}") + 1
        out.append({"name": name, "owner": owner, "ret": code[start:m.start()].strip(),
                    "types": [_param_type(p) for p in _split_params(m.group(2))]})
    return out


def _decl_end(code, i):
    """Index just past the ';' or the balanced { } body that follows position i (skipping strings, character
    literals and comments inside the body), or None if neither follows."""
    n = len(code)
    while i < n and code[i].isspace():
        i += 1
    if i < n and code[i] == ";":
        return i + 1
    if i >= n or code[i] != "{":
        return None
    depth = 0
    while i < n:
        if code[i] in "\"'":
            j = i + 1
            while j < n and code[j] not in (code[i], "\n"):
                j += 2 if code[j] == "\\" else 1
            i = j + 1
            continue
        if code.startswith("//", i):
            j = code.find("\n", i)
            i = n if j < 0 else j
            continue
        if code.startswith("/*", i):
            j = code.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _strip(code, pattern):
    """Remove every declaration or definition whose head matches pattern (CPP_STRIP), keeping its line breaks."""
    out, pos = [], 0
    for m in re.finditer(pattern, code):
        if m.start() < pos:
            continue
        end = _decl_end(code, m.end())
        if end is None:
            continue
        out += [code[pos:m.start()], "\n" * code.count("\n", m.start(), end)]
        pos = end
    return "".join(out) + code[pos:]


def _alts(kind):
    """A parameter kind's alternatives: ("grid", "pairs") as it is, "int" as ("int",)."""
    return tuple(kind) if isinstance(kind, (tuple, list)) else (kind,)


def _kinds(params, types):
    """The scope's parameter kinds for a function's parameter types: a tuple of alternatives becomes the one its type
    matches (its first if none does, e.g. for a type a chooser made up); a single kind stays as it is."""
    out = []
    for i, kind in enumerate(params):
        alts, typ = _alts(kind), types[i] if i < len(types) else ""
        out.append(alts[0] if len(alts) == 1 else next((k for k in alts if KIND_RE[k].match(typ)), alts[0]))
    return out


def _resolved(sc, f):
    """The scope with its alternatives resolved for f (the scope itself when it has none)."""
    if not any(isinstance(k, (tuple, list)) for k in sc["params"]):
        return sc
    return dict(sc, params=_kinds(sc["params"], f["types"]))


def _choose(funcs, sc, taken):
    if sc.get("chooser"):  # a problem with its own entry-point rules (dsa04: one string with spaces)
        return sc["chooser"](funcs, sc, taken)
    kinds = [_alts(k) for k in sc["params"]]
    fits = [f for f in funcs if f not in taken and len(f["types"]) == len(kinds)
            and all(any(KIND_RE[k].match(t) for k in alts) for alts, t in zip(kinds, f["types"]))]
    low = lambda f: f["name"].lower()  # noqa: E731
    if sc.get("require"):
        # A follow-up named like the statement asks; otherwise another function with the same signature (e.g. foo2).
        fits = [f for f in fits if any(k in low(f) for k in sc["require"])] or fits
    wanted = {n.lower().replace("_", "") for n in sc.get("names", [])}
    for f in fits:
        if low(f).replace("_", "") in wanted:
            return f
    preferred = [f for f in fits if not any(k in low(f) for k in sc.get("exclude", ()))]
    pool = preferred or fits
    return pool[-1] if pool else None


_choose.takes_chooser = True  # per-scope "chooser" supported natively (modules must not patch _choose)


def _call(f):
    return f"{f['owner']}().{f['name']}" if f["owner"] else f["name"]


def _scalar_return(ret):
    """True for a return type like int, long long, size_t or bool (access labels and specifiers ignored)."""
    t = re.sub(r"\b(?:public|private|protected)\s*:|\b(?:static|inline|virtual|constexpr|friend|const)\b|\[\[\w+\]\]",
               " ", ret)
    t = re.sub(r"\s+", " ", t).strip()
    return bool(KIND_RE["int"].match(t)) or t == "bool"


def _print(kind, var):
    # Keep these helper names: problems may overload them in CPP_PRELUDE (dsa06 overloads __psvec for doubles).
    if kind == "vec":
        return f"__pvec({var});"
    if kind == "svec":
        return f"__psvec({var});"
    if kind in ("grid", "pairs"):
        return f"__pgrid({var});"
    if kind == "bool":
        return f"std::cout << ({var} ? \"true\" : \"false\");"
    return f"__pnum({var});"


def _driver(chosen, setup_read=""):
    # `signed main` and no #undef: competitive-programming code often has `#define int long long`, and the driver's
    # types must expand the same way as the candidate's.
    parts = ["\n",
             "template <class T> static void __pnum(const T& r) {\n"
             "  if constexpr (std::is_floating_point_v<T>) std::cout << std::fixed << std::setprecision(0) << r;\n"
             "  else std::cout << r;\n}\n",
             "template <class T> static void __pvec(const T& v) {\n"
             "  std::cout << v.size(); for (const auto& x : v) { std::cout << ' '; __pnum(x); }\n}\n",
             "template <class T> static void __psvec(const T& v) {\n"
             "  std::cout << v.size(); for (const auto& x : v) std::cout << ' ' << x;\n}\n",
             # "grid" and "pairs" results: the number of rows, then each row as its length and its values.
             "template <class __T> static void __prow(const __T& __r) {\n"
             "  if constexpr (std::is_arithmetic_v<__T>) { std::cout << \"1 \"; __pnum(__r); } else __pvec(__r);\n}\n",
             "template <class __A, class __B> static void __prow(const std::pair<__A, __B>& __r) {\n"
             "  std::cout << \"2 \"; __pnum(__r.first); std::cout << ' '; __pnum(__r.second);\n}\n",
             "template <class... __As> static void __prow(const std::tuple<__As...>& __r) {\n"
             "  std::cout << sizeof...(__As);\n"
             "  std::apply([](const auto&... __x) { ((std::cout << ' ', __pnum(__x)), ...); }, __r);\n}\n",
             "template <class __T> static void __pgrid(const __T& __g) {\n"
             "  std::cout << __g.size(); for (const auto& __r : __g) { std::cout << ' '; __prow(__r); }\n}\n"]
    for scope, (f, sc) in chosen.items():
        lines, args = [f"static void __run_{scope}() {{"], []
        if setup_read:
            lines.append("  " + setup_read)
        kinds = _kinds(sc["params"], f["types"])
        for i, (kind, typ) in enumerate(zip(kinds, f["types"])):
            a = f"__a{i}"
            if kind == "int":
                lines.append(f"  long long __t{i}; std::cin >> __t{i}; {typ} {a} = ({typ})__t{i};")
            elif kind == "vec":
                lines.append(f"  size_t __n{i}; std::cin >> __n{i}; {typ} {a}(__n{i});"
                             f" for (auto& x : {a}) {{ long long t; std::cin >> t; x = t; }}")
            elif kind == "svec":
                lines.append(f"  size_t __n{i}; std::cin >> __n{i}; {typ} {a}(__n{i}); for (auto& x : {a}) std::cin >> x;")
            elif kind == "pairs":
                lines.append(f"  size_t __n{i}; std::cin >> __n{i}; {typ} {a}(__n{i});"
                             f" for (auto& __q : {a}) {{ long long __u, __v; std::cin >> __u >> __v;"
                             f" __q.first = __u; __q.second = __v; }}")
            elif kind == "cgrid":
                lines.append(f"  size_t __m{i}, __c{i}; std::cin >> __m{i} >> __c{i}; {typ} {a}(__m{i});"
                             f" for (auto& __row : {a}) {{ __row.resize(__c{i});"
                             f" for (auto& __x : __row) std::cin >> __x; }}")
            else:
                lines.append(f"  size_t __m{i}, __c{i}; std::cin >> __m{i} >> __c{i}; {typ} {a}(__m{i});"
                             f" for (auto& row : {a}) {{ row.resize(__c{i});"
                             f" for (auto& x : row) {{ long long t; std::cin >> t; x = t; }} }}")
            args.append(a)
        call = f"{_call(f)}({', '.join(args)})"
        if re.search(r"\bvoid\b", f["ret"]) or (sc.get("scalar_as_void") and _scalar_return(f["ret"])):
            vp = sc.get("void_param")
            lines.append(f"  {call};")
            lines.append(_print(kinds[vp], args[vp]) if vp is not None else "std::cout << \"<void>\";")
        else:
            lines.append(f"  auto __r = {call};")
            lines.append("  " + _print(sc["returns"], "__r"))
        lines.append("  std::cout << '\\n';\n}\n")
        parts.append("\n".join(lines))
    parts.append("signed main() {\n  std::ios::sync_with_stdio(false); std::cin.tie(nullptr);\n  std::string k; std::cin >> k;\n"
                 + "".join(f"  if (k == \"{s}\") {{ __run_{s}(); return 0; }}\n" for s in chosen)
                 + "  return 3;\n}\n")
    return "".join(parts)


def _compile(code, chosen, workdir, prelude="", setup_read="", postlude=""):
    """Compile, commenting out prose lines the compiler trips on. Returns (binary, lines_ignored, error).
    postlude (CPP_POSTLUDE, ending with a newline) goes between the candidate's code and the driver."""
    lines = code.split("\n")
    ignored = 0
    for i, line in enumerate(lines):
        if PROSE.match(line) and len(re.findall(r"[A-Za-z]+", line)) >= 4 and not line.rstrip().endswith((")", ":")):
            lines[i], ignored = "// " + line, ignored + 1
    offset = (PREAMBLE + prelude).count("\n")
    src, binary = Path(workdir) / "candidate.cpp", Path(workdir) / "candidate"
    for _ in range(25):
        body = re.sub(r"\b(?:int|signed|void)\s+main\s*\(", "int __candidate_main(", "\n".join(lines))
        src.write_text(PREAMBLE + prelude + body + ("\n" + postlude if postlude else "") + _driver(chosen, setup_read))
        p = subprocess.run([CXX, "-std=c++17", "-O2", "-w", "-I", str(SHIM), "-o", str(binary), str(src)],
                           capture_output=True, text=True, timeout=120)
        if p.returncode == 0:
            return binary, ignored, None
        m = re.search(r"candidate\.cpp:(\d+):\d+: (?:fatal )?error: (.*)", p.stderr)
        if not m:
            return None, ignored, (p.stderr.strip().splitlines() or ["unknown compiler error"])[0][:200]
        ln = int(m.group(1)) - offset - 1
        if 0 <= ln < len(lines) and PROSE.match(lines[ln]) and len(re.findall(r"[A-Za-z]+", lines[ln])) >= 2:
            lines[ln], ignored = "// " + lines[ln], ignored + 1
            continue
        if 0 <= ln < len(lines):
            where = f"code line {ln + 1}: "
        elif postlude and len(lines) <= ln < len(lines) + postlude.count("\n"):
            where = "where the tests call the code: "
        else:
            where = ""
        return None, ignored, f"{where}{m.group(2)[:160]}"
    return None, ignored, "too many lines that are not code"


def _serialize(scope, kinds, args, setup=()):
    parts = [scope] + [str(x) for x in setup]
    for kind, v in zip(kinds, args):
        if kind == "int":
            parts.append(str(int(v)))
        elif kind in ("vec", "svec"):
            parts.append(f"{len(v)}\n" + " ".join(map(str, v)))
        elif kind == "pairs":
            parts.append(f"{len(v)}\n" + " ".join(f"{int(a)} {int(b)}" for a, b in v))
        elif kind == "cgrid":  # one cell per token, so the driver reads a char or a one-letter string alike
            parts.append(f"{len(v)} {len(v[0]) if v else 0}\n" + "\n".join(" ".join(r) for r in v))
        else:
            parts.append(f"{len(v)} {len(v[0]) if v else 0}\n" + "\n".join(" ".join(map(str, r)) for r in v))
    return "\n".join(parts) + "\n"


def _parse(kind, text):
    tok = text.split()
    if not tok:
        raise ValueError("printed nothing")
    if tok[0] == "<void>":
        raise ValueError("the function returns void, so there is no result to check")
    if kind == "bool":
        return tok[0] == "true"
    if kind in ("vec", "svec"):
        n = int(tok[0])
        vals = [x if kind == "svec" else int(x) for x in tok[1:1 + n]]
        if len(vals) != n:
            raise ValueError("output was cut short")
        return vals
    if kind in ("grid", "pairs"):  # __pgrid's output: the number of rows, then each row as its length and its values
        rows, i = [], 1
        for _ in range(int(tok[0])):
            k = int(tok[i]) if i < len(tok) else -1
            if k < 0 or i + 1 + k > len(tok):
                raise ValueError("output was cut short")
            rows.append([int(x) for x in tok[i + 1:i + 1 + k]])
            i += 1 + k
        return rows
    return int(tok[0])


def _limits(sec):
    def f():
        resource.setrlimit(resource.RLIMIT_CPU, (sec + 1, sec + 2))
    return f


def run(problem_id, code):
    mod = get(problem_id)
    spec = getattr(mod, "CPP", None)
    out = {"language": "C++", "compiled": False, "entry": None, "error": None, "warning": None, "results": []}
    if not spec:
        out["error"] = "this problem has no C++ test adapter"
        return out
    if not CXX:
        out["error"] = "no C++ compiler found"
        return out
    _shim()
    if getattr(mod, "CPP_STRIP", None):
        code = _strip(code, mod.CPP_STRIP)
    prelude = getattr(mod, "CPP_PRELUDE", "") or ""
    prelude = prelude if not prelude or prelude.endswith("\n") else prelude + "\n"
    postlude = getattr(mod, "CPP_POSTLUDE", "") or ""
    postlude = postlude if not postlude or postlude.endswith("\n") else postlude + "\n"
    setup_read, setup = getattr(mod, "CPP_SETUP_READ", "") or "", getattr(mod, "cpp_setup", None)
    funcs = find_functions(code)
    adapters = find_functions(postlude) if postlude else []
    chosen, taken = {}, []
    for scope in ("base", "followup"):
        if scope in spec:
            sc = spec[scope]
            if sc.get("entry"):
                f = next((g for g in adapters if g["name"] == sc["entry"] and not g["owner"]), None)
                if not f:
                    out["error"] = f"the C++ test adapter (CPP_POSTLUDE) has no function {sc['entry']}"
                    return out
            else:
                f = _choose(funcs, sc, taken)
            if f:
                chosen[scope] = (f, _resolved(sc, f))
                taken.append(f)
    if not chosen:
        kinds = ", ".join(" or ".join(_alts(k)) for k in spec["base"]["params"])
        out["error"] = (f"could not find the entry point: no function taking ({kinds}) "
                        f"(found: {', '.join(f['name'] for f in funcs) or 'none'})")
        return out
    out["entry"] = " + ".join(_call(f) for f, _ in chosen.values())
    with tempfile.TemporaryDirectory() as wd:
        binary, ignored, err = _compile(code, chosen, wd, prelude, setup_read, postlude)
        out["ignored"] = ignored
        if not binary:
            out["compile_error"] = err
            out["error"] = f"the code does not compile ({err})"
            return out
        out["compiled"] = True
        timeouts, started = 0, time.perf_counter()
        for t in mod.hidden_tests():
            scope = t["scope"]
            res = {"label": t["label"], "scope": scope}
            if scope not in chosen:
                res.update(passed=False, ms=0, detail="no " + ("follow-up" if scope == "followup" else "main")
                           + " function in the code")
                out["results"].append(res)
                continue
            if timeouts >= 3 or time.perf_counter() - started > 180:
                res.update(passed=False, skipped=True, detail="not run: stopped after repeated timeouts", ms=0)
                out["results"].append(res)
                continue
            sc = chosen[scope][1]
            limit = int(t.get("cpp_timeout", 2))
            t0 = time.perf_counter()
            try:
                stdin = _serialize(scope, sc["params"], mod.cpp_args(t), setup(t) if setup else ())
                p = subprocess.run([str(binary)], input=stdin,
                                   capture_output=True, text=True, timeout=limit, preexec_fn=_limits(limit))
                if p.returncode < 0:
                    sig = -p.returncode
                    if sig == 24:
                        timeouts += 1
                        res.update(passed=False, detail=f"timed out after {limit} s")
                    else:
                        res.update(passed=False, detail=f"crashed ({SIGNALS.get(sig, 'signal %d' % sig)})")
                elif p.returncode != 0:
                    res.update(passed=False, detail=f"exited with code {p.returncode}")
                else:
                    try:
                        got = _parse(sc["returns"], p.stdout)
                        ok, detail = mod.check(got, t)
                        res.update(passed=bool(ok), detail=detail)
                    except ValueError as e:
                        res.update(passed=False, detail=str(e))
            except subprocess.TimeoutExpired:
                timeouts += 1
                res.update(passed=False, detail=f"timed out after {limit} s")
            res["ms"] = round((time.perf_counter() - t0) * 1000)
            out["results"].append(res)
    return out
