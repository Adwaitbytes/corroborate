"""Find the good take of every script line in a one-take recording, from whisper.cpp word timings.

Pure logic plus the whisper call; face.py does the cutting and compositing. The recording may repeat lines
(retakes), abandon them half way, restart mid-sentence, or skip them. Every spoken word is aligned to a script
position with a Viterbi pass that may step forward, skip ahead or jump back; jumps split the recording into
runs, and each sentence keeps its last complete run.
"""

import difflib
import json
import re
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RATE = 16000
HOP = 0.01
MODEL = Path.home() / ".cache/whisper/ggml-large-v3-turbo.bin"
# Spelling hints only. Numbers are deliberately absent: they must be heard, not suggested.
PROMPT = "Adwait Keshari, Corroborate, HydraDB, SelfGraph, MedEvidence, Cochrane, McNemar, Minoxidil."
# Proper nouns whisper misspells: captions use the script's spelling, and the report says what was heard.
NAMES = {"adwait", "keshari", "corroborate", "hydra", "db", "self", "graph", "med", "evidence", "cochrane", "mc", "nemar", "minoxidil"}
FILLERS = {"um", "uh", "uhm", "erm", "hmm", "mm", "ah", "er"}
STOPWORDS = {"a", "an", "the", "and", "of", "to", "it", "is", "in", "on", "i", "this", "that", "for", "from", "by", "at", "so"}
UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
NUMERIC_WORDS = {"minus", "plus", "percent"}


@dataclass(frozen=True)
class Token:
    """One comparable unit of speech, covering words[first..last] of its word list."""

    text: str
    first: int
    last: int

    @property
    def is_number(self) -> bool:
        return self.text[0].isdigit()


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    text: str


def _split(word: str) -> list[str]:
    word = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", word).lower().replace("’", "'").replace("−", "-")
    word = re.sub(r"(?<=\d),(?=\d{3})", "", word)
    word = re.sub(r"\$(\d+(?:\.\d+)?)", r"\1 dollars", word)
    word = re.sub(r"^[^\w.+-]*-(?=[\d.]*\d)", "minus ", word)
    word = re.sub(r"^[^\w.+-]*\+(?=[\d.]*\d)", "plus ", word)
    word = word.replace("%", " percent").replace("'m", " am").replace("'ll", " will").replace("'", "")
    return re.findall(r"\d+(?:\.\d+)?|\.\d+|[a-z]+", word)


def _number(text: str) -> str:
    return f"{float(text):g}" if float(text) < 1e5 else text


def tokenize(words: list[str], vocabulary: frozenset[str] = frozenset()) -> list[Token]:
    """Normalise words so that '56.7%', 'fifty-six point seven percent' and '56.7 percent' compare equal.

    Neighbours that join into a vocabulary word become one token ('pre registered' -> 'preregistered')."""
    parts = [(p, i) for i, w in enumerate(words) for p in _split(w)]
    out: list[Token] = []
    k = 0
    while k < len(parts):
        text, first = parts[k]
        if text == "ms" and k and parts[k - 1][0][0].isdigit():
            text = "milliseconds"
        if text == "per" and k + 1 < len(parts) and parts[k + 1][0] == "cent":
            out.append(Token("percent", first, parts[k + 1][1]))
            k += 2
            continue
        if k + 1 < len(parts) and text + parts[k + 1][0] in vocabulary and text not in vocabulary:
            out.append(Token(text + parts[k + 1][0], first, parts[k + 1][1]))
            k += 2
            continue
        value: float | None = None
        j = k
        if text[0].isdigit() or text[0] == ".":
            value, j = float(text), k + 1
        elif text in TENS:
            value, j = TENS[text], k + 1
            if j < len(parts) and 0 < UNITS.get(parts[j][0], 0) < 10:
                value, j = value + UNITS[parts[j][0]], j + 1
        elif text in UNITS:
            value, j = UNITS[text], k + 1
        if value is None:
            out.append(Token(text, first, first))
            k += 1
            continue
        spoken_digits = ""
        if j < len(parts) and parts[j][0] == "point":
            m = j + 1
            while m < len(parts) and (UNITS.get(parts[m][0], 10) < 10 or (parts[m][0].isdigit() and len(parts[m][0]) < 4)):
                spoken_digits += str(UNITS.get(parts[m][0], parts[m][0]))
                m += 1
            if spoken_digits:
                value, j = float(f"{int(value)}.{spoken_digits}"), m
        while j < len(parts) and parts[j][0] in ("hundred", "thousand"):
            value, j = value * (100 if parts[j][0] == "hundred" else 1000), j + 1
        out.append(Token(_number(str(value)), first, parts[j - 1][1]))
        k = j
    return out


# ---------------------------------------------------------------- script


@dataclass
class Sentence:
    first: int  # script token range, inclusive
    last: int
    paragraph: int
    text: str


@dataclass
class Script:
    words: list[str]
    tokens: list[Token]
    sentences: list[Sentence]

    @property
    def vocabulary(self) -> frozenset[str]:
        return frozenset(t.text for t in self.tokens if t.text.isalpha() and len(t.text) > 4)


def load_script(text: str) -> Script:
    words: list[str] = []
    spans: list[tuple[int, int, int]] = []
    for p, para in enumerate(x for x in text.splitlines() if x.strip()):
        start = len(words)
        for w in para.split():
            words.append(w)
            if w.endswith((".", "?", "!")):
                spans.append((start, len(words) - 1, p))
                start = len(words)
        if start < len(words):
            spans.append((start, len(words) - 1, p))
    tokens = tokenize(words)
    sentences = []
    for a, b, p in spans:
        idx = [i for i, t in enumerate(tokens) if a <= t.first <= b]
        sentences.append(Sentence(idx[0], idx[-1], p, " ".join(words[a : b + 1])))
    return Script(words, tokens, sentences)


# ---------------------------------------------------------------- whisper


def load_wav(path: Path, chain: str = "anull") -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af", chain, "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def quiet_intervals(audio: np.ndarray, min_len: float = 0.08) -> list[tuple[float, float]]:
    """Stretches well below speech level, in seconds. The level adapts to the room's noise floor."""
    n = int(RATE * HOP)
    frames = audio[: len(audio) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((frames**2).mean(axis=1)) + 1e-6)
    db = np.convolve(db, np.ones(3) / 3, mode="same")
    floor, speech = np.percentile(db, 5), np.percentile(db, 95)
    level = min(max(floor + 8, speech - 35), speech - 15)
    quiet = db < level
    edges = np.flatnonzero(np.diff(np.concatenate([[0], quiet.astype(np.int8), [0]])))
    spans = [[a * HOP, b * HOP] for a, b in edges.reshape(-1, 2)]
    merged: list[list[float]] = []
    for s in spans:
        # A click shorter than 40 ms does not end a silence.
        if merged and s[0] - merged[-1][1] < 0.04:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return [(a, b) for a, b in merged if b - a >= min_len]


def chunk_spans(length: float, quiet: list[tuple[float, float]], target: float = 5.0, longest: float = 24.0) -> list[tuple[float, float]]:
    """Cut at pauses into pieces of about `target` seconds: one whisper window each, so it cannot loop."""
    cuts = [0.0]
    for a, b in quiet:
        mid = (a + b) / 2
        # Always cut at a real pause: whisper merges a line and its retake when both are in one window.
        if b - a >= 0.3 and mid - cuts[-1] >= target or b - a >= 0.7 and mid - cuts[-1] >= 1.0:
            cuts.append(mid)
    cuts.append(length)
    out: list[tuple[float, float]] = []
    for a, b in zip(cuts, cuts[1:]):
        while b - a > longest:
            inner = [((x + y) / 2, y - x) for x, y in quiet if a + 4 < (x + y) / 2 < a + longest]
            cut = max(inner, key=lambda c: c[1])[0] if inner else a + longest
            out.append((a, cut))
            a = cut
        out.append((a, b))
    return out


def _listen(audio: np.ndarray, spans: list[tuple[float, float]], work: Path) -> list[list[Word]]:
    """One whisper window per span."""
    work.mkdir(parents=True, exist_ok=True)
    args = []
    for i, (a, b) in enumerate(spans):
        path = work / f"chunk-{i:03d}.wav"
        pcm = (np.clip(audio[int(a * RATE) : int(b * RATE)], -1, 1) * 32767).astype("<i2").tobytes()
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(RATE)
            f.writeframes(pcm)
        args += ["-f", str(path), "-of", str(path.with_suffix(""))]
    if not spans:
        return []
    done = subprocess.run(["whisper-cli", "-m", str(MODEL), "-l", "en", "-ml", "1", "-sow", "-oj", "-sns", "--prompt", PROMPT, *args],
                          capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"whisper-cli failed:\n{done.stderr[-2000:]}")
    out = []
    for i, (a, b) in enumerate(spans):
        data = json.loads((work / f"chunk-{i:03d}.json").read_text(errors="replace"))
        words = []
        for seg in data["transcription"]:
            text = seg["text"].strip()
            if re.search(r"\w", text) and not text.startswith(("[", "(", "*")):
                words.append(Word(min(b, a + seg["offsets"]["from"] / 1000), min(b, a + seg["offsets"]["to"] / 1000), text))
        out.append(words)
    return out


def _letters(words: list[Word]) -> int:
    """Rough length of the speech in letters; a digit takes about five letters to say."""
    return sum(5 if c.isdigit() else 1 for w in words for c in w.text if c.isalnum())


def transcribe(audio: np.ndarray, work: Path, target: float = 5.0) -> list[Word]:
    quiet = quiet_intervals(audio)

    def voiced(a: float, b: float) -> float:
        return b - a - sum(max(0.0, min(b, y) - max(a, x)) for x, y in quiet)

    # Nothing said: skip, because whisper invents words on silence.
    spans = [(float(a), float(b)) for a, b in chunk_spans(len(audio) / RATE, quiet, target) if voiced(a, b) >= 0.1]
    heard = _listen(audio, spans, work)
    # Too few letters for the time spent speaking means whisper skipped something: listen again in smaller pieces.
    thin = [i for i, (a, b) in enumerate(spans) if voiced(a, b) > 1.5 and _letters(heard[i]) / voiced(a, b) < 9]
    finer: list[tuple[int, tuple[float, float]]] = []
    for i in thin:
        a, b = spans[i]
        cuts = [a, *(float(x + y) / 2 for x, y in quiet if y - x >= 0.2 and a + 0.5 < (x + y) / 2 < b - 0.5), b]
        finer += [(i, (x, y)) for x, y in zip(cuts, cuts[1:]) if voiced(x, y) >= 0.1]
    retry: dict[int, list[Word]] = {}
    for (i, _), words in zip(finer, _listen(audio, [s for _, s in finer], work / "finer")):
        retry.setdefault(i, []).extend(words)
    for i, words in retry.items():
        if _letters(words) > 1.15 * _letters(heard[i]):
            heard[i] = words
    return [w for words in heard for w in words]


# ---------------------------------------------------------------- alignment


def similarity(a: Token, b: Token) -> float:
    """1 same, 0.5 close spelling, 0 different. Numbers are never 'close'."""
    if a.text == b.text:
        return 1.0
    if a.is_number or b.is_number or min(len(a.text), len(b.text)) < 3:
        return 0.0
    return 0.5 if difflib.SequenceMatcher(a=a.text, b=b.text, autojunk=False).ratio() >= 0.7 else 0.0


def align(spoken: list[Token], script: Script) -> list[int]:
    """Script token index for each spoken token, or -1 for speech that is not in the script."""
    n = len(script.tokens)
    starts = {s.first for s in script.sentences}
    cache: dict[tuple[str, str], float] = {}

    def gain(a: Token, b: Token) -> float:
        key = (a.text, b.text)
        if key not in cache:
            sim = similarity(a, b)
            cache[key] = -0.5 if sim == 0 else sim * (1.0 if a.text in STOPWORDS else 2.0)
        return cache[key]

    at = np.arange(n)
    opens = np.isin(at, list(starts))
    ahead = at[None, :] - at[:, None]  # script distance from q (row) to p (column)
    # Cost of going from q to p: skipping forward, or jumping back for a retake (cheapest to a line's start).
    move = np.where(ahead > 0, np.minimum(0.7 * (ahead - 1), np.where(opens, 4.0, 6.0)), np.where(opens, 1.5, 3.0) - 0.004 * ahead)
    entry = np.array([min(0.7 * p, 4.0 if p in starts else 6.0) for p in range(n)])
    score: np.ndarray | None = None
    back: list[tuple[np.ndarray, np.ndarray]] = []
    for tok in spoken:
        g = np.array([gain(tok, s) for s in script.tokens])
        if score is None:
            score, source, junk = g - entry, np.full(n, -1), np.zeros(n, bool)
        else:
            reach = score[:, None] - move
            source = reach.argmax(axis=0)
            hit = reach[source, np.arange(n)] + g
            stay = score - 0.7
            junk = stay > hit
            score = np.where(junk, stay, hit)
        back.append((source, junk))
    if score is None:
        return []
    out = [-1] * len(spoken)
    p = int(score.argmax())
    for k in range(len(spoken) - 1, -1, -1):
        source, junk = back[k]
        if not junk[p]:
            out[k] = p
            p = int(source[p])
    return out


# ---------------------------------------------------------------- takes


@dataclass
class Take:
    """One attempt at a sentence: spoken-token ranges (inclusive), normally one, more after a mid-line restart."""

    parts: list[tuple[int, int]]
    coverage: float
    complete: bool
    wrong_numbers: list[str] = field(default_factory=list)


def _numbers(tokens: list[Token]) -> list[str]:
    return [t.text for t in tokens if t.is_number or t.text in NUMERIC_WORDS]


def find_takes(spoken: list[Token], where: list[int], script: Script, index: int) -> list[Take]:
    """Every attempt at one sentence, in the order they were spoken."""
    sent = script.sentences[index]
    # Runs of strictly increasing script positions inside this sentence, unbroken by words of another sentence.
    runs: list[list[int]] = []
    previous = None
    for k, p in enumerate(where):
        if p < 0:
            continue
        if sent.first <= p <= sent.last:
            if previous is not None and runs and sent.first <= previous < p:
                runs[-1].append(k)
            else:
                runs.append([k])
        previous = p
    takes: list[Take] = []
    size = sent.last - sent.first + 1
    for r, run in enumerate(runs):
        parts = [run]
        sounds_right = [k for k in run if similarity(spoken[k], script.tokens[where[k]]) > 0]
        begin = where[(sounds_right or run)[0]]
        # Restarted mid-sentence: keep the opening words from the attempt just before, up to the restart point.
        for earlier in reversed(runs[:r]):
            if begin <= sent.first + 1:
                break
            head = [k for k in earlier if where[k] < begin]
            if not head or run[0] - earlier[-1] > 4:
                break
            if len(parts) == 1:
                parts = [[k for k in run if where[k] >= begin]]
            parts.insert(0, head)
            begin = where[head[0]]
        kept = [k for part in parts for k in part]
        good = {where[k] for k in kept if similarity(spoken[k], script.tokens[where[k]]) > 0}
        ranges = [(part[0], part[-1]) for part in parts]
        said = [spoken[k] for a, b in ranges for k in range(a, b + 1)]
        wanted = script.tokens[sent.first : sent.last + 1]
        extra = len(said) - len(kept)
        finished = {where[k] for k in kept}
        complete = (
            size - len(good) <= max(size >= 3, 0.3 * size)
            and sent.last in finished | ({sent.last} if sent.last - 1 in good and size > 3 else set())
            and extra <= max(2, size // 4)
        )
        wrong = [] if _numbers(said) == _numbers(wanted) else [f"said {_numbers(said)}, script has {_numbers(wanted)}"]
        takes.append(Take(ranges, len(good) / size, complete, wrong))
    return takes


def choose(takes: list[Take]) -> Take | None:
    """The last complete take with the right numbers; failing that the last complete one; failing that the fullest."""
    for pool in ([t for t in takes if t.complete and not t.wrong_numbers], [t for t in takes if t.complete]):
        if pool:
            return pool[-1]
    best = max(takes, key=lambda t: t.coverage, default=None)
    return best if best and best.coverage >= 0.5 else None


@dataclass
class Reading:
    """A transcript matched to the script: one chosen take (or None) and all attempts per sentence."""

    words: list[Word]
    spoken: list[Token]
    where: list[int]
    options: list[list[Take]]
    chosen: list[Take | None]

    def weak(self) -> list[int]:
        return [i for i, t in enumerate(self.chosen) if t is None or not t.complete or t.wrong_numbers or t.coverage < 0.8]

    def matched(self) -> float:
        return sum(t.coverage for t in self.chosen if t)

    def span(self, i: int) -> tuple[float, float] | None:
        t = self.chosen[i]
        return (self.words[self.spoken[t.parts[0][0]].first].start, self.words[self.spoken[t.parts[-1][1]].last].end) if t else None


def read(words: list[Word], script: Script) -> Reading:
    spoken = tokenize([w.text for w in words], script.vocabulary)
    where = align(spoken, script)
    options = [find_takes(spoken, where, script, i) for i in range(len(script.sentences))]
    return Reading(words, spoken, where, options, [choose(o) for o in options])


def relisten(first: Reading, audio: np.ndarray, script: Script, work: Path) -> Reading:
    """Give doubtful lines a second hearing with their neighbours as context; keep it only where it fits better."""
    quiet = quiet_intervals(audio)
    pauses = [(a + b) / 2 for a, b in quiet if b - a >= 0.25]
    spans: list[tuple[float, float]] = []
    for i in first.weak():
        around = [s for s in (first.span(j) for j in range(max(0, i - 1), min(len(first.chosen), i + 2))) if s]
        if not around:
            continue
        lo, hi = min(s[0] for s in around), max(s[1] for s in around)
        lo = max((p for p in pauses if p <= lo + 0.1), default=0.0)
        hi = min((p for p in pauses if p >= hi - 0.1), default=len(audio) / RATE)
        if hi - lo <= 28 and (lo, hi) not in spans:
            spans.append((lo, hi))
    best = first
    for (lo, hi), heard in zip(spans, _listen(audio, spans, work)):
        kept = [w for w in best.words if not lo <= (w.start + w.end) / 2 <= hi]
        trial = read(sorted([*kept, *heard], key=lambda w: w.start), script)
        # A wrong number must survive a second hearing: only a fuller match of the whole script replaces the first.
        if len(trial.weak()) <= len(best.weak()) and trial.matched() > best.matched() + 0.05:
            best = trial
    return best
