"""Long-archive retrieval for one authorized history. No external models or services.

Use one instance per immutable history, from the thread that constructed
it. Session dates come from the caller. Rows carry the original one-based
position within a session. Ellipses mark truncated text.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import json
import re
import sqlite3

from memory_book.document_index import Document, DocumentIndex
from memory_book.text import excerpt, query_terms


MAX_BYTES = 38000
_SPLIT = re.compile(r"[,;?!\n]|\b(?:and|versus|vs|then|compared to|as well as|rather than)\b", re.I)
_REPLY = re.compile(
    r"\b(?:you (?:said|told|recommend|mention|advis|suggest|explain)|your (?:prior|previous|"
    r"original|advice|recommendation)|assistant|summary|summarize|solution|explained)\w*", re.I
)
_PERSONAL = re.compile(
    r"\b(?:my|mine|I|we|our|ours|actually|instead|correction|remember|prefer|"
    r"always|avoid|never|now|changed|decided|updated|make sure)\b", re.I
)
_SEQUENCE = re.compile(
    r"\b(?:chronolog\w*|timeline|earliest|latest|sequence|order|changes?|before|after|"
    r"during|previously|previous|how long|how many days|first|last|between)\b", re.I
)
_COMMON = frozenset(
    "have has had being am its itself myself yourself ourselves themselves about "
    "past conversation conversations discussed discussion talk talked according "
    "specific specifically provide explain mentioned mention earlier chat chats "
    "information recall previous list give recent based answer question timeline".split()
)


def _line(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _date(raw):
    try:
        return datetime.strptime(raw, "%Y/%m/%d (%a) %H:%M")
    except ValueError:
        return None


def _query_parts(question):
    main = [t for t in query_terms(question) if t not in _COMMON]
    if not main:
        main = query_terms(question)
    if not main:
        return []
    parts = [main]
    for part in _SPLIT.split(question):
        tokens = [t for t in query_terms(part) if t in main]
        if tokens and tokens not in parts and len(tokens) < len(main):
            parts.append(tokens)
        if len(parts) >= 7:
            break
    return parts


class Selector:
    """Build a user DocumentIndex and a supplementary reply index once."""

    def __init__(self, sessions, dates):
        if len(sessions) != len(dates) or not all(isinstance(d, str) for d in dates):
            raise ValueError("expected one date string per session")
        self.dates = list(dates)
        self.times = [_date(d) for d in dates]
        self.rows = []
        self.users = []
        self.parents = {}
        self.children = {}
        self.personal = set()
        self.user_index = None
        self.db = sqlite3.connect(":memory:")
        try:
            self.db.execute(
                "CREATE VIRTUAL TABLE replies USING fts5(body, content='', tokenize='porter unicode61')"
            )
            docs = []
            with self.db:
                for sid, session in enumerate(sessions):
                    prior = None
                    day = self.times[sid]
                    for pos, message in enumerate(session, 1):
                        role, body = message["role"], message["content"]
                        if role not in {"user", "assistant"} or not isinstance(body, str):
                            raise ValueError("expected text from user or assistant")
                        if not body.replace("\x00", "").strip():
                            continue
                        idx = len(self.rows)
                        self.rows.append((sid, pos, role, body))
                        if role == "user":
                            prior = idx
                            self.users.append(idx)
                            if _PERSONAL.search(body):
                                self.personal.add(idx)
                            docs.append(Document(str(idx), body.replace("\x00", " "),
                                                 day.date() if day is not None else None))
                        else:
                            if prior is not None:
                                self.parents[idx] = prior
                                self.children.setdefault(prior, idx)
                            self.db.execute("INSERT INTO replies(rowid, body) VALUES(?,?)", (idx, body))
            self.user_index = DocumentIndex(docs)
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.user_index is not None:
            self.user_index.close()
            self.user_index = None
        self.db.close()
        self.rows.clear()
        self.users.clear()
        self.personal.clear()
        self.parents.clear()
        self.children.clear()

    def _score(self, parts):
        users, replies = defaultdict(float), defaultdict(float)
        for n, tokens in enumerate(parts):
            factor = 1.0 if n == 0 else 0.5
            hits = self.user_index.search(" ".join(tokens), limit=280 if n == 0 else 40)
            for rank, hit in enumerate(hits, 1):
                idx = int(hit.document.key)
                users[idx] += factor * (hit.score + 8 / (8 + rank))
            expr = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)
            rows = self.db.execute(
                "SELECT rowid FROM replies WHERE replies MATCH ? ORDER BY bm25(replies), rowid LIMIT ?",
                (expr, 180 if n == 0 else 32),
            )
            for rank, (idx,) in enumerate(rows, 1):
                score = factor * 14 / (8 + rank)
                replies[idx] += score
                if idx in self.parents:
                    users[self.parents[idx]] += score * 0.65
        for idx in list(users):
            if idx in self.personal:
                users[idx] *= 1.2
            if idx in self.children:
                replies[self.children[idx]] += users[idx] * 0.6
        # Broaden the context around strong matches without crossing session boundaries.
        for idx, score in sorted(users.items(), key=lambda x: (-x[1], x[0]))[:18]:
            for near in (idx - 2, idx + 2):
                if 0 <= near < len(self.rows) and self.rows[near][0] == self.rows[idx][0]:
                    if self.rows[near][2] == "user":
                        users[near] = max(users[near], score * 0.20)
        return users, replies

    def search(self, query):
        """Return chronologically grouped JSON lines with a hard joint UTF-8 bound."""
        if self.user_index is None:
            raise RuntimeError("archive closed")
        if not isinstance(query, str) or not query.strip() or "\x00" in query:
            raise ValueError("expected a nonempty question")
        parts = _query_parts(query)
        users, replies = self._score(parts)
        if not users and not replies:
            users.update({i: 0 for i in self.users[-30:]})
        chosen = defaultdict(dict)
        cached, used = {}, 0
        sequence = bool(_SEQUENCE.search(query))
        wants_reply = bool(_REPLY.search(query))
        max_user = 800 if sequence else 1100
        max_reply = 1050 if wants_reply else 680

        def render(idx):
            if idx not in cached:
                _, pos, role, body = self.rows[idx]
                limit = max_user if role == "user" else max_reply
                text = body if len(body) <= limit else excerpt(body, query, limit)[0]
                cached[idx] = _line(dict(turn=pos, role=role, content=text))
            return cached[idx]

        def add(idx, bound):
            nonlocal used
            sid = self.rows[idx][0]
            present = chosen.get(sid, {})
            wanted = ([self.parents[idx]] if idx in self.parents else []) + [idx]
            fresh = [j for j in wanted if self.rows[j][1] not in present]
            if not fresh:
                return
            extra = sum(len(render(i).encode()) + 1 for i in fresh)
            if not present:
                extra += len(_line({"date": self.dates[sid], "turns": []}).encode()) - 1 + int(bool(chosen))
            if used + extra <= bound:
                for j in fresh:
                    chosen[sid][self.rows[j][1]] = render(j)
                used += extra

        def ranked(scores):
            seen = set()
            for idx in sorted(scores, key=lambda i: (-scores[i], -i)):
                sid, _, _, body = self.rows[idx]
                if (sid, body) not in seen:
                    seen.add((sid, body))
                    yield idx

        ranked_users = list(ranked(users))
        allowance = int(MAX_BYTES * (0.64 if wants_reply else 0.84))
        if sequence:
            # Prefer coverage across the strongest matching sessions.
            best = {}
            for idx in ranked_users[:60]:
                best.setdefault(self.rows[idx][0], idx)
            for idx in list(best.values())[:12]:
                add(idx, allowance)
        for idx in ranked_users:
            add(idx, allowance)
            if allowance - used < 128:
                break
        for idx in ranked(replies):
            add(idx, MAX_BYTES)
            if MAX_BYTES - used < 180:
                break
        for idx in ranked_users:
            add(idx, MAX_BYTES)
            if MAX_BYTES - used < 100:
                break
        result = []
        for sid in sorted(chosen, key=lambda i: (self.times[i] or datetime.max, i)):
            rows = chosen[sid]
            result.append('{"date":' + _line(self.dates[sid]) + ',"turns":[' +
                          ",".join(rows[pos] for pos in sorted(rows)) + "]}")
        if len("\n".join(result).encode()) != used or used > MAX_BYTES:
            raise RuntimeError("unexpected retrieval bytes")
        return result
