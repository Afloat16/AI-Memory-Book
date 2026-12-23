"""Search one dated conversation snapshot using question text only."""
from collections import Counter, defaultdict
import json
from math import log1p, sqrt
import re

from benchmarks.omni_halu.continuation import Continuation, words
from benchmarks.thread_context import _turns
from .inputs import compact

_REPLY = re.compile(r"\b(?:assistant|you|your|we|told|discussed|advice|advised|recommended|"
                    r"suggested|suggestions|recommendations|responses?|tips|explain|provided)\b", re.I)
_OVERVIEW = re.compile(r"\b(?:summari[sz]e|summary|overview|outline|recap|main points|"
                       r"key points|discussed|advice|suggestions|recommendations|"
                       r"explained|approaches|walk me through|proposed)\b", re.I)


def size(s):
    return len(s.encode())


class ThreadWindows:
    """Use 'exchanges' for long replies, 'updates' for many short, dated sessions."""

    def __init__(self, sessions, dates, mode):
        if mode not in ("exchanges", "updates"):
            raise ValueError("unknown mode")
        if not all(isinstance(d, str) for d in dates):
            raise ValueError("dates must be strings")
        self.mode = mode
        self.a = a = Continuation(dates, [_turns(s) for s in sessions])
        self.positions = defaultdict(list)
        self.parent = {}
        self.lengths = {}
        for key, (role, text) in a.rows.items():
            sid, pos = key
            if not text.strip():
                continue
            self.lengths[key] = 1 + size(compact([pos + 1, role, text]))
            if role == "U":
                self.positions[sid].append(key)
            elif self.positions[sid]:
                parent = self.positions[sid][-1]
                self.parent[key] = parent
        self.prefix = defaultdict(list)
        for k, tokens in a.keys.items():
            if k in self.lengths:
                for token in {w[:6] for w in tokens}:
                    self.prefix[token].append(k)
        self.idf = {w: log1p(len(self.lengths) / len(v)) for w, v in self.prefix.items()}
        self.offset = {k: j for keys in self.positions.values() for j, k in enumerate(keys)}
        self._last = None

    def scores(self, question):
        query = words(question)
        direct, hits = Counter(), Counter()
        for w in sorted({term[:6] for term in query}):
            for k in self.prefix.get(w, ()):
                direct[k] += self.idf[w] ** 1.35
                hits[k] += 1
        for key in direct:
            scale = 900 if key in self.a.users else 2600
            direct[key] *= (1 + .14 * min(5, hits[key] - 1)) / sqrt(1 + self.lengths[key] / scale)
        # Transfer support across a matched exchange without changing speaker attribution.
        user, nearby = Counter(), Counter()
        for key, score in direct.items():
            if key in self.a.users:
                user[key] += score
            elif key in self.parent:
                user[self.parent[key]] += .45 * score
        # Connect later statements about the same uncommon subjects.
        anchors = Counter()
        for k, weight in user.most_common(16):
            for t in sorted(self.a.keys[k] - query):
                if 2 <= len(self.a.by_term[t]) <= 36:
                    anchors[t] += self.a.idf[t] * sqrt(weight)
        for t, score in anchors.most_common(22):
            for k in self.a.by_term[t]:
                if k in self.a.users:
                    nearby[k] += min(2.0, .075 * score)
        for k, weight in user.items():
            j = self.offset[k]
            keys = self.positions[k[0]]
            for neighbor in keys[max(0, j-2):j+3]:
                if neighbor != k:
                    nearby[neighbor] += weight * (.24 if abs(j - self.offset[neighbor]) == 1 else .09)
        combined = {k: user[k] + nearby[k] for k in sorted(user.keys() | nearby.keys())}
        return direct, combined

    def search(self, question, max_bytes, top_k=200, *, archive=None, retain_all=False):
        """Keep complete legacy exchanges when provided with the same snapshot's prior result."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("empty query")
        if any(type(v) is not int or v < 1 for v in (max_bytes, top_k)):
            raise ValueError("invalid limits")
        if self._last is None or self._last[0] != question:
            self._last = (question, self.scores(question))
        direct, rank = self._last[1]
        if not rank and not archive:
            return []
        a = self.a
        chosen = defaultdict(set)
        used = 0

        def add(k, limit):
            nonlocal used
            sid, pos = k
            present = chosen.get(sid, ())
            if pos in present:
                return True
            if not present and len(chosen) >= top_k:
                return False
            bundle = [k]
            if k in self.parent and self.parent[k][1] not in present:
                bundle.append(self.parent[k])
            delta = sum(self.lengths[p] for p in bundle)
            if not present:
                delta += a.overhead[sid] + bool(chosen)
            if used + delta > limit:
                return False
            chosen[sid].update(p[1] for p in bundle)
            used += delta
            return True

        if archive is not None and self.mode == "exchanges":
            if len(set(a.dates)) != len(a.dates):
                raise ValueError("incompatible archive")
            # Translate the previous result to source positions, verifying each full
            # turn against this snapshot. Excerpts are replaced with whole replies.
            for line in archive.split("\n"):
                block = json.loads(line)
                sid = a.dates.index(block["date"])
                for number, role, text in block["turns"]:
                    if role == "assistant_excerpt":
                        continue
                    key = (sid, number - 1)
                    code = {"user": "U", "assistant": "A"}[role]
                    if a.rows.get(key) != (code, text) or (code == "A" and key not in self.parent):
                        raise ValueError("archive mismatch")
                    if not add(key, max_bytes):
                        raise ValueError("cannot retain all complete turns")
        if self.mode == "exchanges":
            replies = sorted(self.parent, key=lambda k: (
                -(direct[k] + 1.25 * rank.get(self.parent[k], 0)) / (1 + self.lengths[k] / 12500), k))
            users = sorted(a.users, key=lambda k: (-rank.get(k, 0), k))
            # Keep a wider set of complete answers for questions about prior discussions.
            share = .55 if _OVERVIEW.search(question) else .70 if _REPLY.search(question) else .84
            for k in users:
                add(k, int(max_bytes * share))
            for k in replies:
                if k in direct or self.parent[k] in rank:
                    add(k, max_bytes)
            for k in users:
                add(k, max_bytes)
        else:
            def priority(k):
                recency = .90 + .3 * a.chron[k[0]]
                return rank[k] * recency * (1.25 if k in a.change else 1)

            if archive is not None:
                if len(set(a.dates)) != len(a.dates):
                    raise ValueError("ambiguous history")
                # Keep the best original mention per date at the original limit.
                # At the wider limit retain every original turn, including advice.
                for line in archive.split("\n"):
                    day, *old = json.loads(line)
                    sid = a.dates.index(day)
                    selected = []
                    j = 0
                    for code, value in old:
                        while (sid, j) in a.rows and a.rows[sid, j] != (code, value):
                            j += 1
                        if (sid, j) not in self.lengths:
                            raise ValueError("archive mismatch")
                        if code == "U" or retain_all:
                            selected.append((sid, j))
                        j += 1
                    if not retain_all and selected:
                        selected = [max(selected, key=lambda k: priority(k) if k in rank else 0)]
                    for k in selected:
                        if not add(k, max_bytes):
                            raise ValueError("cannot retain earlier history")

            by_date = defaultdict(list)
            for k in rank:
                by_date[k[0]].append(k)
            for row in by_date.values():
                row.sort(key=lambda k: (-priority(k), k))
            ordered = sorted(by_date, key=lambda sid: (
                -sum(priority(k) / (j+1) for j, k in enumerate(by_date[sid][:6])), sid))
            # Cover distinct mentions first. Keep enough space for connected updates.
            for sid in ordered:
                add(by_date[sid][0], max_bytes * 3 // 8)
            candidates = sorted(((-priority(k) / (j+1)**.5, k)
                                 for row in by_date.values() for j, k in enumerate(row)))
            for _, k in candidates:
                add(k, max_bytes * 2 // 3)
            if _REPLY.search(question):
                advice = sorted(self.parent.keys() & direct.keys(), key=lambda k: (
                    -(direct[k] + .8 * rank.get(self.parent[k], 0)) / (1 + self.lengths[k] / 11000), k))
                for k in advice:
                    add(k, max_bytes * 3 // 4)
            # A full high-scoring episode can resolve a pronoun, quantity or retraction.
            if retain_all:
                for _, k in candidates:
                    if k in a.change:
                        add(k, max_bytes * 3 // 4)
            for sid in ordered:
                missing = [k for k in self.positions[sid] if k[1] not in chosen.get(sid, ())]
                cost = sum(self.lengths[k] for k in missing)
                if sid not in chosen:
                    cost += a.overhead[sid] + bool(chosen)
                if used + cost <= max_bytes:
                    for k in missing:
                        add(k, max_bytes)
            for _, k in candidates:
                add(k, max_bytes)
        rows = [compact([a.dates[sid], *[[p+1, *a.rows[sid, p]] for p in sorted(chosen[sid])]])
                for sid in a.order if sid in chosen]
        if size("\n".join(rows)) != used or used > max_bytes:
            raise RuntimeError("incorrect context accounting")
        return rows

def budget(track, question, expanded):
    if track == "beam":
        if not expanded:
            return 70000
        return 164000 if _OVERVIEW.search(question) else 96000
    if track == "halu":
        return 36900 if expanded else 24600
    raise ValueError("unknown track")
