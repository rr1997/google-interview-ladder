"""Helpers shared by problem modules: locating the candidate's code entry point and comparing outputs."""
import inspect


class EntryNotFound(Exception):
    pass


def _accepts(fn, n):
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    ps = list(sig.parameters.values())
    pos = [p for p in ps if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    required = [p for p in pos if p.default is p.empty]
    var = any(p.kind == p.VAR_POSITIONAL for p in ps)
    return len(required) <= n and (len(pos) >= n or var)


def _norm(name):
    return name.split(".")[-1].lower().replace("_", "")


def _candidates(ns):
    out = []
    for name, obj in list(ns.items()):
        if getattr(obj, "__module__", None) != "candidate":
            continue
        if inspect.isfunction(obj):
            out.append((name, obj))
        elif inspect.isclass(obj):
            try:
                inst = obj()
            except Exception:
                continue
            for mname in dir(inst):
                if mname.startswith("_"):
                    continue
                m = getattr(inst, mname, None)
                if inspect.ismethod(m):
                    out.append((f"{name}.{mname}", m))
    return out


def find_function(ns, names, arity, keywords=()):
    """Return (callable, label) for the candidate's main function (also finds methods of a LeetCode-style class)."""
    cands = _candidates(ns)
    wanted = {_norm(n) for n in names}
    for label, fn in cands:
        if _norm(label) in wanted and _accepts(fn, arity):
            return fn, label
    for label, fn in reversed(cands):
        if any(k in _norm(label) for k in keywords) and _accepts(fn, arity):
            return fn, label
    fitting = [(label, fn) for label, fn in cands if _accepts(fn, arity)]
    if fitting:
        return fitting[-1][1], fitting[-1][0]
    raise EntryNotFound(f"no function taking {arity} arguments found (expected something like {names[0]})")


def find_class(ns, methods):
    """methods: {role: (keyword, ...)}. Return (class, {role: method_name}) for a class that has all roles."""
    classes = [(n, o) for n, o in ns.items() if inspect.isclass(o) and getattr(o, "__module__", None) == "candidate"]
    for name, cls in reversed(classes):
        names = [m for m in dir(cls) if not m.startswith("_") and callable(getattr(cls, m, None))]
        mapping = {}
        for role, keys in methods.items():
            hit = [m for m in names if any(k in m.lower().replace("_", "") for k in keys)]
            if not hit:
                break
            mapping[role] = sorted(hit, key=len)[0]
        else:
            return cls, mapping
    raise EntryNotFound("no class with methods " + ", ".join(k[0] for k in methods.values()))


def short(x, n=160):
    s = repr(x)
    return s if len(s) <= n else s[:n] + "…"


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)
