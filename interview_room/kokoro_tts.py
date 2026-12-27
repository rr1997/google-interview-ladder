"""Kokoro voice for the interview room: free, natural, and it runs on this Mac.

sherpa-onnx's own Kokoro front end silently skips every word missing from its lexicon (Redis, Kafka, API...), so the
text -> phoneme step happens here, and no word is ever dropped:
  1. symbols, numbers, units and code identifiers become words (10^6 -> "ten to the six", unordered_map -> "unordered
     map", 50ms -> "fifty milliseconds");
  2. each word: the hand-tuned list below (tech words, names), then Kokoro's US lexicon, letters for acronyms (API ->
     A P I), compounds of two lexicon words (hashmap), and espeak-ng for anything else (converted to Kokoro's phoneme
     set the way Kokoro's own G2P, misaki, does it).
A persistent worker (tools/kokoro_worker, sherpa-onnx C API) keeps the model loaded and turns phonemes into 24 kHz
16-bit mono PCM, the format the room plays. Rahil picked the af_heart voice.
"""
import json
import os
import re
import select
import shutil
import struct
import subprocess
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / "tools"
MODEL_DIR = TOOLS / "kokoro-multi-lang-v1_0"
WORKER = TOOLS / "kokoro_worker"
ESPEAK = shutil.which("espeak-ng") or "/opt/homebrew/bin/espeak-ng"
LOG = Path(os.environ.get("ROOM_SESSIONS") or HERE / "sessions") / "kokoro_worker.log"
CACHE = TOOLS / "kokoro_espeak_cache.json"
THREADS = 8  # 8 is ~18% faster than 4 on this Mac (4 performance + 6 efficiency cores)
VOICES = {"af_heart": 3, "af_bella": 2, "af_nicole": 6, "am_michael": 16, "am_fenrir": 14, "bf_emma": 21,
          "bm_george": 26}
MAX_PHONEMES = 380  # Kokoro reads at most ~510 tokens at a time; longer text is spoken in pieces

LETTERS = {"a": "ˈA", "b": "bˈi", "c": "sˈi", "d": "dˈi", "e": "ˈi", "f": "ˈɛf", "g": "ʤˈi", "h": "ˈAʧ", "i": "ˈI",
           "j": "ʤˈA", "k": "kˈA", "l": "ˈɛl", "m": "ˈɛm", "n": "ˈɛn", "o": "ˈO", "p": "pˈi", "q": "kjˈu",
           "r": "ˈɑɹ", "s": "ˈɛs", "t": "tˈi", "u": "jˈu", "v": "vˈi", "w": "dˈʌbᵊljˌu", "x": "ˈɛks", "y": "wˈI",
           "z": "zˈi"}
# Words interviews use that the lexicon lacks or espeak gets wrong (Kokoro/misaki US phonemes).
WORDS = {
    "rahil": "ɹəhˈil", "bengaluru": "bˈɛŋɡəlˌuɹu", "hyderabad": "hˈIdəɹəbˌæd", "leetcode": "lˈitkˌOd",
    "redis": "ɹˈɛdɪs", "kafka": "kˈɑfkə", "kubernetes": "kˌubəɹnˈɛɾiz", "k8s": "kˌubəɹnˈɛɾiz",
    "nginx": "ˈɛnʤɪnˌɛks", "postgres": "pˈOstɡɹɛs", "postgresql": "pˈOstɡɹɛs", "mysql": "mˌI sˈikwᵊl",
    "nosql": "nˌO sˈikwᵊl", "sql": "sˈikwᵊl", "json": "ʤˈAsᵊn", "yaml": "jˈæmᵊl", "graphql": "ɡɹˈæf kjˌu ˈɛl",
    "grpc": "ʤˌi ˌɑɹ pˌi sˈi", "dynamodb": "dˈInəmˌO dˌi bˈi", "mongodb": "mˈɑŋɡO dˌi bˈi",
    "memcached": "mˈɛmkˌæʃt", "elasticsearch": "əlˈæstɪk sˈɜɹʧ", "oauth": "ˈO ˌɔθ", "jwt": "ʤˌi dˌʌbᵊlju tˈi",
    "deque": "dˈɛk", "enum": "ˈinəm", "bool": "bˈul", "int": "ˈɪnt", "ints": "ˈɪnts", "struct": "stɹˈʌkt",
    "nullptr": "nˈʌl pˈYntəɹ", "std": "ˌɛs tˌi dˈi", "async": "ˈAsɪŋk", "dedup": "dˈidˌʌp",
    "dedupe": "dˈidˌup", "upsert": "ˈʌpsˌɜɹt", "config": "kˈɑnfɪɡ", "configs": "kˈɑnfɪɡz", "params": "pəɹˈæmz",
    "idempotent": "ˌIdəmpˈOtᵊnt", "idempotency": "ˌIdəmpˈOtᵊnsi", "microservice": "mˈIkɹOsˌɜɹvɪs",
    "microservices": "mˈIkɹOsˌɜɹvɪsᵻz", "localhost": "lˈOkᵊlhˌOst", "gemini": "ʤˈɛmənˌI",
    "llm": "ˌɛl ˌɛl ˈɛm", "llms": "ˌɛl ˌɛl ˈɛmz", "genai": "ʤˌɛn ˌA ˈI", "lld": "ˌɛl ˌɛl dˈi",
    "hld": "ˌAʧ ˌɛl dˈi", "mlsd": "ˌɛm ˌɛl ˌɛs dˈi", "faang": "fˈæŋ", "maang": "mˈæŋ",
}
# All-caps words said as words, not letters.
CAPS_WORDS = {"cap", "ram", "rom", "crud", "rest", "nasa", "saas", "paas", "iaas", "lifo", "fifo", "acid", "base",
              "solid", "dry", "kiss", "yagni", "rag", "lan", "wan", "gif", "ajax", "ascii", "scrum", "json", "sql",
              "yaml", "oauth", "faang", "maang", "ok", "okay", "go", "no", "yes", "hi", "so", "and", "or", "not",
              "now", "all", "one", "two", "the", "is", "it", "a", "i", "we", "you", "this", "that", "why", "how",
              "what", "when", "very", "good", "great", "nice", "wait", "stop", "note", "tip", "hint"}

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"))
ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}
UNITS = {"ms": "milliseconds", "us": "microseconds", "ns": "nanoseconds", "s": "seconds", "sec": "seconds",
         "secs": "seconds", "min": "minutes", "mins": "minutes", "h": "hours", "hr": "hours", "hrs": "hours",
         "kb": "kilobytes", "mb": "megabytes", "gb": "gigabytes", "tb": "terabytes", "pb": "petabytes",
         "kbps": "kilobits per second", "mbps": "megabits per second", "gbps": "gigabits per second",
         "k": "thousand", "m": "million", "b": "billion", "x": "times", "qps": "queries per second",
         "rps": "requests per second", "tps": "transactions per second"}
PER = {"s": "second", "sec": "second", "second": "second", "min": "minute", "minute": "minute", "h": "hour",
       "hr": "hour", "hour": "hour", "day": "day", "d": "day", "month": "month", "user": "user", "req": "request",
       "request": "request"}
PUNCT = ".,!?;:—…"

_lex = None
_valid = None
_lock = threading.Lock()
_cache = None


def available():
    return WORKER.exists() and (MODEL_DIR / "model.onnx").exists()


# ---------------------------------------------------------------- numbers and symbols
def number_words(n):
    if n < 0:
        return "minus " + number_words(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + number_words(n % 100))
    for size, name in SCALES:
        if n >= size:
            head, rest = divmod(n, size)
            return number_words(head) + " " + name + ("" if rest == 0 else " " + number_words(rest))
    return " ".join(ONES[int(d)] for d in str(n))


def ordinal_words(n):
    words = number_words(n).split()
    last = words[-1]
    words[-1] = ORDINAL.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return " ".join(words)


def _num(m):
    whole, frac = m.group(1).replace(",", ""), m.group(2)
    if len(whole) > 15:
        return " ".join(ONES[int(d)] for d in whole)
    out = number_words(int(whole))
    if frac:
        out += " point " + " ".join(ONES[int(d)] for d in frac)
    return " " + out + " "


def normalize(text):
    t = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "—")
    t = t.replace("[WAIT]", " ").replace("[[", " ").replace("]]", " ")             # stage markers, never spoken
    t = t.replace("...", "…").replace("\n", ". ")
    t = re.sub(r"\bO\(\s*([^()]*?)\s*\)", r"O of \1", t)                     # O(n log n) -> O of n log n
    t = re.sub(r"(\w)\s*\^\s*(\w+)", r"\1 to the \2", t)                       # 10^6 -> 10 to the 6
    t = re.sub(r"\b(\d+)e(\d+)\b", r"\1 times ten to the \2", t)             # 1e6
    t = re.sub(r"~\s*(?=\d)", "about ", t)
    t = re.sub(r"(?<=\d)\s*%", " percent", t)
    t = re.sub(r"\$\s*(\d[\d,]*(?:\.\d+)?)", r"\1 dollars", t)
    for _ in range(3):                                                          # map<string, int> -> map of ...
        t = re.sub(r"(\w)<([\w\s,:*&]+)>", r"\1 of \2", t)
    t = re.sub(r"(?<=\w)\s*/\s*([A-Za-z]+)\b", lambda m: " per " + PER[m.group(1).lower()]
               if m.group(1).lower() in PER else " slash " + m.group(1), t)
    for sym, word in (("<=", " less than or equal to "), (">=", " greater than or equal to "), ("!=", " not equal to "),
                      ("==", " equals "), ("->", " to "), ("=>", " to "), ("&&", " and "), ("||", " or "),
                      ("::", " "), ("+", " plus "), ("=", " equals "), ("<", " less than "), (">", " greater than "),
                      ("&", " and "), ("@", " at ")):
        t = t.replace(sym, word)
    t = re.sub(r"(?<=\w)\s*\*\s*(?=\w)", " times ", t)
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", lambda m: " " + ordinal_words(int(m.group(1))) + " ", t)
    t = re.sub(r"\b(\d[\d,]*)(?:\.(\d+))?\s*([A-Za-z]+)\b",                   # 50ms, 100k, 2GB, 10x
               lambda m: m.group(0) if m.group(3).lower() not in UNITS else
               f"{m.group(1)}{'.' + m.group(2) if m.group(2) else ''} {UNITS[m.group(3).lower()]}", t)
    t = re.sub(r"\b(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\b", _num, t)
    t = re.sub(r"[()\[\]{}]", ", ", t)
    t = re.sub(r"[\"`*_#>|~\\]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------- words -> phonemes
def _load():
    global _lex, _valid, _cache
    with _lock:
        if _lex is None:
            lex = {}
            with open(MODEL_DIR / "lexicon-us-en.txt", encoding="utf-8") as f:
                for line in f:
                    parts = line.rstrip("\n").split(" ")
                    if len(parts) > 1 and parts[0] not in lex:
                        lex[parts[0]] = "".join(parts[1:])
            valid = set()
            with open(MODEL_DIR / "tokens.txt", encoding="utf-8") as f:
                for line in f:
                    line = line.rstrip("\n")
                    valid.add(line[:line.rfind(" ")])
            try:
                _cache = json.loads(CACHE.read_text())
            except (OSError, ValueError):
                _cache = {}
            _lex, _valid = lex, valid
    return _lex


E2M = sorted({"ʔˌn\u0329": "tᵊn", "ʔn\u0329": "tᵊn", "ʔn": "tᵊn", "ʔ": "t", "a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ",
              "e^ɪ": "A", "e": "A", "t^ʃ": "ʧ", "ɔ^ɪ": "Y", "o^ʊ": "O", "ə^l": "ᵊl", "ɚ": "əɹ", "r": "ɹ", "x": "k",
              "ç": "k", "ɐ": "ə", "ɬ": "l", "ɫ": "l", "ʲ": ""}.items(), key=lambda kv: -len(kv[0]))


def espeak_phonemes(word):
    """espeak-ng's US pronunciation, converted to Kokoro's phoneme set (as misaki's espeak fallback does)."""
    _load()
    key = word.lower()
    if key in _cache:
        return _cache[key]
    try:
        p = subprocess.run([ESPEAK, "-q", "-v", "en-us", "--ipa", "--tie=^", word], capture_output=True, text=True,
                           timeout=10)
        ps = p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        ps = ""
    for old, new in E2M:
        ps = ps.replace(old, new)
    ps = re.sub(r"(\S)\u0329", r"ᵊ\1", ps).replace("\u0329", "")
    ps = ps.replace("ɜːɹ", "ɜɹ").replace("ɜː", "ɜɹ").replace("ɪə", "iə").replace("ː", "").replace("o", "ɔ")
    ps = "".join(ch for ch in ps.replace("^", "") if ch in _valid or ch == " ")
    ps = re.sub(r"\s+", " ", ps).strip()
    if not ps:  # espeak gave nothing usable: spell it
        ps = " ".join(LETTERS[c] for c in key if c in LETTERS)
    with _lock:
        _cache[key] = ps
        try:
            CACHE.write_text(json.dumps(_cache, ensure_ascii=False, indent=0))
        except OSError:
            pass
    return ps


def _spell(word):
    return " ".join(LETTERS[c] for c in word.lower() if c in LETTERS) or ""


def _plural(ps):
    last = ps.rstrip()[-1:] if ps else ""
    if last in "szʃʒʧʤ":
        return ps + "ᵻz"
    return ps + ("s" if last in "ptkfθ" else "z")


def _compound(w, lex):
    best = None
    for i in range(3, len(w) - 2):
        a, b = w[:i], w[i:]
        if a in lex and b in lex and (best is None or min(len(a), len(b)) > min(len(best[0]), len(best[1]))):
            best = (a, b)
    if not best:
        return None
    return lex[best[0]] + lex[best[1]].replace("ˈ", "ˌ")


VOWELS = set("AIOWYQæɑɐəɛɜɪʊʌɔiuᵊᵻ")


def _past(ps):
    last = ps.rstrip()[-1:] if ps else ""
    return ps + ("ᵻd" if last in "td" else "t" if last in "pkfsʃʧθ" else "d")


def _morph(low, lex):
    """returns -> return + z, used -> use + d, caching -> cache + ɪŋ, when the stem is a lexicon word."""
    def stem(*cands):
        return next((lex[c] for c in cands if c and c in lex), None)
    if low.endswith("ies") and (st := stem(low[:-3] + "y")):
        return st[:-1] + "iz" if st.endswith("i") else st + "z"
    if low.endswith("es") and (st := stem(low[:-2])) and st[-1:] in "szʃʒʧʤ":
        return st + "ᵻz"
    if low.endswith("s") and not low.endswith("ss") and (st := stem(low[:-1])):
        return _plural(st)
    if low.endswith("ed") and (st := stem(low[:-2], low[:-1], low[:-3] if low[-3:-2] == low[-4:-3] else None)):
        return _past(st)
    if low.endswith("ing") and (st := stem(low[:-3], low[:-3] + "e",
                                           low[:-4] if low[-4:-3] == low[-5:-4] else None)):
        return st + "ɪŋ"
    if low.endswith("ly") and (st := stem(low[:-2])):
        return st + "li"
    return None


def word_phonemes(w):
    """One word -> (Kokoro phonemes, how they were found)."""
    lex = _load()
    low = w.lower()
    if low in WORDS:
        return WORDS[low], "list"
    if w.isupper() and len(w) >= 2 and low not in CAPS_WORDS:
        if len(w) >= 3 and w.endswith("S") and low[:-1] in WORDS:
            return _plural(WORDS[low[:-1]]), "list"
        return _spell(w), "letters"                                             # API -> A P I
    if re.fullmatch(r"[A-Z]{2,}s", w):                                          # APIs -> A P Is
        letters = _spell(w[:-1]).split(" ")
        return " ".join(letters[:-1] + [_plural(letters[-1])]), "letters"
    if len(w) == 1:
        return (lex.get(low), "lex") if low in ("a", "i") else (LETTERS.get(low, ""), "letters")
    if low in lex:
        return lex[low], "lex"
    if low.endswith("'s") and low[:-2]:
        return _plural(word_phonemes(w[:-2])[0]), "lex"
    if low.endswith("s") and low[:-1] in WORDS:
        return _plural(WORDS[low[:-1]]), "list"
    m = _morph(low, lex)
    if m:
        return m, "morph"
    if len(low) >= 6 and "'" not in low:
        c = _compound(low, lex)
        if c:
            return c, "compound"
    return espeak_phonemes(w), "espeak"


def _weak_forms(words):
    """Context forms Kokoro was trained with (misaki): a -> ɐ, the -> ðə / ði, to -> tə / tʊ, an -> ən."""
    out = []
    for i, (tok, ps) in enumerate(words):
        nxt = next((p for _, p in words[i + 1:i + 2]), "")
        ends = ps[-1:] in PUNCT
        core = ps.rstrip(PUNCT)
        vowel = nxt.lstrip("ˈˌ")[:1] in VOWELS
        prev = words[i - 1][1] if i else ""
        if tok == "a" or (tok == "A" and nxt and not ends and (not prev or prev[-1:] in ".!?")):
            core = "ɐ"
        elif tok.lower() == "the":
            core = "ði" if vowel else "ðə"
        elif tok.lower() == "an":
            core = "ən"
        elif tok.lower() == "to" and nxt and not ends:
            core = "tʊ" if vowel else "tə"
        out.append(core + ps[len(ps.rstrip(PUNCT)):])
    return out


def _split_identifier(tok):
    """unorderedMap -> unordered Map, HTTPServer -> HTTP Server, p99 -> p 99, snake_case -> snake case."""
    if tok.lower() in WORDS:
        return [tok]
    tok = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tok)
    tok = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z]{2,})", " ", tok)
    tok = re.sub(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", tok)
    return tok.replace("_", " ").replace("-", " ").split()


def phonemize(text):
    """Text -> Kokoro phoneme string. Returns (phonemes, [words that needed espeak])."""
    t = normalize(text)
    words, fallback = [], []
    for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9_'\-]*|[" + PUNCT + "]", t):
        if tok in PUNCT:
            if words and words[-1][1][-1:] not in PUNCT:
                words[-1] = (words[-1][0], words[-1][1] + tok)
            continue
        for part in _split_identifier(tok.strip("'-_")):
            if part.isdigit():
                words.extend((x, word_phonemes(x)[0]) for x in number_words(int(part)).split())
                continue
            ps, how = word_phonemes(part)
            if how == "espeak":
                fallback.append(part)
            if ps:
                words.append((part, ps))
    return " ".join(_weak_forms(words)).strip(), fallback


def _chunks(ps):
    """Split a long phoneme string at punctuation (then spaces) into pieces Kokoro can read at once."""
    if len(ps) <= MAX_PHONEMES:
        return [ps]
    pieces, cur = [], ""
    for part in re.split(r"(?<=[.,!?;:—…]) ", ps):
        while len(part) > MAX_PHONEMES:
            cut = part.rfind(" ", 0, MAX_PHONEMES)
            cut = cut if cut > 0 else MAX_PHONEMES
            pieces.append(part[:cut])
            part = part[cut:].strip()
        if cur and len(cur) + 1 + len(part) > MAX_PHONEMES:
            pieces.append(cur)
            cur = part
        else:
            cur = (cur + " " + part).strip()
    if cur:
        pieces.append(cur)
    return pieces


# ---------------------------------------------------------------- the worker
class _Worker:
    def __init__(self):
        self.proc = None
        self.rate = 24000
        self.lock = threading.Lock()

    def _read(self, n, timeout):
        buf, end = b"", time.time() + timeout
        fd = self.proc.stdout.fileno()
        while len(buf) < n:
            left = end - time.time()
            if left <= 0 or not select.select([fd], [], [], left)[0]:
                raise TimeoutError("the Kokoro worker did not answer in time")
            chunk = os.read(fd, n - len(buf))
            if not chunk:
                raise RuntimeError("the Kokoro worker stopped")
            buf += chunk
        return buf

    def _start(self):
        LOG.parent.mkdir(parents=True, exist_ok=True)
        log = open(LOG, "ab")
        self.proc = subprocess.Popen([str(WORKER), str(MODEL_DIR), str(THREADS)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=log)
        log.close()
        self.rate = struct.unpack("<I", self._read(4, 60))[0]

    def stop(self):
        if self.proc:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(5)
            for pipe in (self.proc.stdin, self.proc.stdout):
                try:
                    pipe.close()
                except OSError:
                    pass
        self.proc = None

    def synth(self, phonemes, sid, speed=1.0):
        with self.lock:
            for attempt in (1, 2):
                try:
                    if self.proc is None or self.proc.poll() is not None:
                        self._start()
                    self.proc.stdin.write(f"{sid} {speed} {phonemes}\n".encode("utf-8"))
                    self.proc.stdin.flush()
                    n = struct.unpack("<I", self._read(4, 60))[0]
                    return self._read(n, 30) if n else b""
                except (OSError, RuntimeError, TimeoutError, struct.error):
                    self.stop()
                    if attempt == 2:
                        raise
        return b""


_worker = _Worker()


def warm():
    """Load the lexicon and the model ahead of the first sentence (call in a background thread)."""
    try:
        _load()
        _worker.synth(word_phonemes("ready")[0], VOICES["af_heart"])
    except Exception as e:  # noqa: BLE001 - the room falls back to the Mac voice
        print(f"kokoro warm-up failed: {e}")


def tts(text, voice="af_heart", speed=1.0):
    """Speak text with Kokoro. Returns raw 16-bit mono PCM at 24 kHz (the format the room plays)."""
    ps, _ = phonemize(text)
    if not ps:
        return b""
    sid = VOICES.get(voice, VOICES["af_heart"])
    gap = b"\x00\x00" * int(_worker.rate * 0.12)
    return gap.join(_worker.synth(p, sid, speed) for p in _chunks(ps))
