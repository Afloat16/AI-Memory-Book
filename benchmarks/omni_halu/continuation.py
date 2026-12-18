"""Append intact later evidence to an already retrieved conversation snapshot."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from benchmarks.session_retrieval import timestamp
import json
from math import log, sqrt
import re

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_REMOVE = frozenset(
    (
        "and the that this you your what when where was were from into can for "
        "how did had been am are who why has about she his hers their have does "
        "they them these those any then which with would should could some much "
        "currently current latest before after prior next you now previous previously "
        "give tell always please only else said mention mentioned also based "
        "information does specific time very first last get will just more than each"
    ).split()
)
_CHANGE = re.compile(
    r"\b(?:no longer|instead|switched|moved|updated?|changed?|actually|now|used to|new|"
    r"rescheduled|replaced|decided|correction|changed my mind|gave up|stopped|started|finally|"
    r"recently|ended|cancel(?:led|ed)|since|became|from now on)\b",
    re.I,
)


def words(text):
    out = set()
    for token in _WORD.findall(text.casefold()):
        if (len(token) < 3 and not token.isnumeric()) or token in _REMOVE:
            continue
        for ending in ("ing", "ed", "s"):
            if len(token) > 3 + len(ending) and token.endswith(ending) and not token.endswith("ss"):
                token = token[: -len(ending)]
                break
        out.add(token)
    return out


def line(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Continuation:
    """One immutable user snapshot. No reference labels enter this object."""

    def __init__(self, dates, sessions):
        if len(dates) != len(sessions):
            raise ValueError("one date per session required")
        self.dates = list(dates)

        def key(i):
            stamp = datetime.fromisoformat(timestamp(dates[i], i))
            return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)

        self.order = sorted(range(len(dates)), key=key)
        self.chron = {sid: (rank + 1) / len(self.order) for rank, sid in enumerate(self.order)}
        self.rows = {}
        self.by_term, self.keys = defaultdict(list), {}
        self.change, self.users, self.sizes = set(), set(), {}
        self.overhead = {i: len(line([date]).encode()) for i, date in enumerate(dates)}
        for sid, session in enumerate(sessions):
            for pos, turn in enumerate(session):
                role, text = turn["role"], turn["content"]
                if role not in ("user", "assistant") or not isinstance(text, str):
                    raise ValueError("unexpected role or message")
                k = (sid, pos)
                self.rows[k] = ("U" if role == "user" else "A", text)
                self.sizes[k] = 1 + len(line(self.rows[k]).encode())
                self.keys[k] = words(text)
                if role == "user" and text.strip():
                    self.users.add(k)
                    if _CHANGE.search(text):
                        self.change.add(k)
                for term in self.keys[k]:
                    self.by_term[term].append(k)
        self.idf = {
            t: log((1 + len(self.rows)) / (1 + len(postings))) for t, postings in self.by_term.items()
        }

    def render(self, selected):
        grouped = defaultdict(list)
        for key in sorted(selected):
            grouped[key[0]].append(self.rows[key])
        return [line([self.dates[sid], *grouped[sid]]) for sid in self.order if sid in grouped]

    def extend(self, question, original, limit=24600):
        """Add intact user turns without resolving ambiguous text back to IDs."""
        if type(limit) is not int or limit < 0:
            raise ValueError("expected a nonnegative byte cap")
        if not original:
            return []
        initial = self.render(original)
        before = len("\n".join(initial).encode())
        allowance = limit - before
        if allowance < 0:
            raise ValueError("input exceeds byte budget")
        if not allowance:
            return initial
        q = words(question)
        direct = Counter()
        for term in sorted(q):
            for k in self.by_term.get(term, ()):
                direct[k] += self.idf[term]
        # Related terms come only from already retained user statements that
        # overlap the question. Suppress generic terms and one-off details.
        anchors = Counter()
        for k in sorted(original & self.users):
            if direct[k]:
                for term in sorted(self.keys[k] - q):
                    if 2 <= len(self.by_term[term]) <= 36:
                        anchors[term] += self.idf[term] * sqrt(direct[k])
        links = Counter()
        for term, weight in anchors.most_common(24):
            for k in self.by_term[term]:
                links[k] += min(2.0, weight * 0.12)
        scores = Counter()
        for k in sorted(direct.keys() | links.keys()):
            sid, pos = k
            if k in self.users:
                scores[k] += direct[k] + links[k]
                for p in (pos - 2, pos + 2):
                    if (sid, p) in self.users:
                        scores[sid, p] += 0.24 * direct[k]
            else:
                for p in (pos - 1, pos + 1):
                    if (sid, p) in self.users:
                        scores[sid, p] += 0.36 * direct[k]
        candidates = []
        for k, match in scores.items():
            if match <= 0 or k in original:
                continue
            recency = 0.8 + 0.65 * self.chron[k[0]]
            score = match * recency * (1.5 if k in self.change else 1.0)
            candidates.append((-score, -self.chron[k[0]], -k[1], k))
        candidates.sort()
        kept = set(original)
        present = {sid for sid, pos in original}
        used = 0

        def add(key, bound):
            nonlocal used
            sid, _ = key
            if key in kept:
                return
            extra = self.sizes[key] + (self.overhead[sid] + 1 if sid not in present else 0)
            if used + extra <= bound:
                kept.add(key)
                present.add(sid)
                used += extra

        # Avoid filling all extra space with one heavily repeated thread.
        seen = set()
        for _, _, _, key in candidates:
            if key[0] not in seen:
                add(key, allowance // 2)
                seen.add(key[0])
        for _, _, _, key in candidates:
            add(key, allowance)
        result = self.render(kept)
        if len("\n".join(result).encode()) - before != used:
            raise RuntimeError("extra byte accounting mismatch")
        return result
