"""Dated turn retrieval across changing user preferences and project decisions."""
from collections import Counter, defaultdict
import math
import re

from benchmarks.omni_halu.continuation import Continuation, words
from benchmarks.thread_context import _turns

_ADVICE = re.compile(r"\b(?:you (?:suggested|advised|recommended)|your (?:advice|suggestions?)|assistant)\b", re.I)


class DatedIndex:
    """User-scoped, immutable snapshot. Keep role labels and whole source turns."""

    def __init__(self, sessions, dates):
        records = [[m for m in _turns(s) if m["content"].strip()] for s in sessions]
        self.archive = Continuation(dates, records)
        self.postings = defaultdict(list)
        for key, vocab in self.archive.keys.items():
            # Prefixes allow related inflections without relying on a language model.
            for t in {t[:6] for t in vocab}:
                self.postings[t].append(key)
        self.idf = {t: math.log1p(len(self.archive.rows) / len(keys))
                    for t, keys in self.postings.items()}

    def search(self, question, *, max_bytes=24600, top_k=200):
        if not isinstance(question, str) or not question.strip():
            raise ValueError("empty question")
        if any(type(n) is not int or n < 1 for n in (max_bytes, top_k)):
            raise ValueError("expected positive limits")
        a = self.archive
        terms = words(question)
        direct = Counter()
        for word in sorted({t[:6] for t in terms}):
            for key in self.postings.get(word, ()):
                direct[key] += self.idf[word]
        if not direct:
            return []
        anchors = Counter()
        for key, score in direct.most_common(18):
            if key in a.users:
                for t in sorted(a.keys[key] - terms):
                    if 2 <= len(a.by_term[t]) <= 40:
                        anchors[t] += a.idf[t] * math.sqrt(score)
        linked = Counter()
        for t, weight in anchors.most_common(20):
            for key in a.by_term[t]:
                linked[key] += min(weight * .10, 2)
        # A reply can point to the adjacent prompt. Do not present it as a user assertion.
        support = Counter()
        for (sid, pos), weight in direct.items():
            for step in (-1, 1) if (sid, pos) not in a.users else (-2, 2):
                target = sid, pos + step
                if target in a.users:
                    support[target] = max(support[target], .45 * weight)
        ranked = defaultdict(list)
        for key in a.users & (direct.keys() | linked.keys() | support.keys()):
            sid, pos = key
            weight = direct[key] + linked[key] + support[key]
            if key in a.change:
                weight *= 1.25
            score = weight * (.9 + .3 * a.chron[sid]) / (1 + a.sizes[key] / 1400)
            ranked[sid].append((-score, pos))
        # Diminishing returns within a session prevent a single verbose exchange
        # from crowding out the original statement or a later correction.
        candidates = []
        for sid, items in ranked.items():
            for rank, (neg_score, pos) in enumerate(sorted(items)):
                candidates.append((neg_score / (1 + rank) ** .7, sid, pos))
        if _ADVICE.search(question):
            candidates.extend((-score, sid, pos) for (sid, pos), score in direct.items()
                              if (sid, pos) not in a.users)
        kept, present, used = set(), set(), 0
        for _, sid, pos in sorted(candidates):
            if sid not in present and len(present) >= top_k:
                continue
            new = {(sid, pos)}
            if (sid, pos) not in a.users:
                if (sid, pos - 1) not in a.users:
                    continue
                new.add((sid, pos - 1))
            cost = sum(a.sizes[k] for k in new - kept)
            if sid not in present:
                cost += a.overhead[sid] + bool(present)
            if used + cost <= max_bytes:
                kept.update(new)
                present.add(sid)
                used += cost
        result = a.render(kept)
        if len("\n".join(result).encode()) != used:
            raise RuntimeError("history byte accounting failed")
        return result
