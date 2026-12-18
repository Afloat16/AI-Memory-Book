"""Long-archive retrieval for one authorized history. No external models or services.

Use one instance per immutable history, from the thread that constructed
it. Session dates come from the caller. Rows carry the original one-based
position within a session. Ellipses mark truncated text.
"""
from __future__ import annotations

from collections import defaultdict, Counter
from math import log1p
from datetime import datetime
import json
import re
import sqlite3

from memory_book.document_index import Document, DocumentIndex
from memory_book.text import excerpt, query_terms


FIRST_BYTES = 38000
SECOND_BYTES = 98000
MAX_BYTES = 104000
_CHANGE = re.compile(
    r"\b(?:actually|now|instead|finally|revised|changed|update|switched|no longer|"
    r"decided|confirmed|since|started|stopped|recently|finished|realized)\b", re.I,
)
_ALIAS = re.compile(r"\b(?:alias|aka|nickname|named|name is|also known as|goes by|refer to|call(?:ed)?|stands for)\b", re.I)
_ACTION = re.compile(r"\b(?:I|we)\b(?:\s+[\w'’-]+){0,4}\s+(?:\w+ed|did|took|made|got|went|wrote|met|sent|bought|left|won|saw|had|built|ran|put|chose)\b", re.I)
_CONDITIONAL = re.compile(r"\b(?:if|would|could|might|suppose|assuming|hypothetical|perhaps|planning|considering)\b", re.I)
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

    compact = True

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
        self.lexicon = None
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
        self.lexicon = None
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

    def _expand(self, query, users, replies, chosen, add, used):
        """Prioritize distinct first-hand evidence linked to a query or its aliases."""
        if not self.users:
            return
        query_words = [t for t in query_terms(query) if t not in _COMMON]
        if not query_words:
            return
        if self.lexicon is None:
            postings, duplicates = defaultdict(list), Counter()
            for i in self.users:
                body = self.rows[i][3]
                duplicates[body] += 1
                for word in query_terms(body):
                    postings[word].append(i)
            self.lexicon = postings, duplicates
        postings, duplicates = self.lexicon
        n = len(self.users)

        def idf(word):
            return log1p(n / (1 + len(postings.get(word, ()))))

        support = defaultdict(float)
        for word in query_words:
            for i in postings.get(word, ()):
                support[i] += idf(word)
        # A local self-identification can connect a name to a nickname or
        # short description. Restrict feedback to a single hop and bounded terms.
        links = [i for i in support if _ALIAS.search(self.rows[i][3])]
        links.sort(key=lambda i: (-support[i], i))
        linked = {}
        if links:
            for i in links[:4]:
                if support[i] < 0.7 * support[links[0]]:
                    break
                for t in query_terms(self.rows[i][3]):
                    if t not in query_words and 1 < len(postings[t]) < n / 6:
                        linked[t] = idf(t)
        for word in sorted(linked, key=lambda t: (-linked[t], t))[:12]:
            for i in postings[word]:
                support[i] += 0.72 * linked[word]

        # De-emphasize recurring templates and conditional statements. Never
        # drop a baseline hit, even when duplicated or couched as a hypothetical.
        strengths, adjacent = {}, defaultdict(float)

        def quality(i):
            body = self.rows[i][3]
            factor = 1.0 + 0.4 * (i in self.personal) + 0.6 * bool(_ACTION.search(body))
            if _CONDITIONAL.search(body):
                factor *= 0.65
            return factor / duplicates[body] ** 0.55

        for i in support.keys() | users.keys():
            strengths[i] = (support[i] + 1.5 * users.get(i, 0.0)) * quality(i)

        for i in sorted(strengths, key=lambda j: (-strengths[j], j))[:240]:
            sid = self.rows[i][0]
            for step in (1, -1):
                near, distance = i + step, 0
                while 0 <= near < len(self.rows) and self.rows[near][0] == sid and distance < 2:
                    if self.rows[near][2] == "user":
                        distance += 1
                        influence = strengths[i] * (0.65 if step > 0 else 0.38) / distance
                        adjacent[near] = max(adjacent[near], influence * quality(near))
                    near += step
        for i, value in adjacent.items():
            strengths[i] = strengths.get(i, 0) + value

        order = sorted(strengths, key=lambda i: (-strengths[i], i))
        earliest = {}
        for i in order[:200]:
            sid = self.rows[i][0]
            if sid not in chosen:
                earliest.setdefault(sid, i)
        for i in list(earliest.values())[:30]:
            add(i, FIRST_BYTES + 14000)

        wants_reply = bool(_REPLY.search(query))
        reserve = SECOND_BYTES - (20000 if wants_reply else 6500)
        for i in order:
            add(i, reserve)
            if reserve - used() < 100:
                break

        # A reply can enter only together with its already selected user lead.
        scores = {}
        for i, parent in self.parents.items():
            sid, pos, _, _ = self.rows[parent]
            if pos in chosen.get(sid, {}) and (i in replies or parent in strengths):
                scores[i] = replies.get(i, 0) + 0.08 * strengths.get(parent, 0)
        for i in sorted(scores, key=lambda j: (-scores[j], j)):
            add(i, SECOND_BYTES)
            if SECOND_BYTES - used() < 160:
                break
        for i in order:
            add(i, SECOND_BYTES)
            if SECOND_BYTES - used() < 100:
                break

    def _bridge(self, query, users, replies, chosen, add, used):
        """Look for a rare shared anchor or an update outside a direct lexical match."""
        if not users or not self.lexicon:
            return
        postings, duplicates = self.lexicon
        words = set(query_terms(query)) - _COMMON
        n = len(self.users)
        if not words or n < 2:
            return

        def rank(scores):
            return sorted(scores, key=lambda i: (-scores[i], i))

        def rarity(term):
            return log1p(n / (1 + len(postings.get(term, ()))))

        # Connect a rare subject mentioned in a strong user match to other
        # independent reports with the same phrase. Do not recursively expand.
        links = defaultdict(float)
        centers = rank(users)[:60]
        for place, idx in enumerate(centers):
            text = self.rows[idx][3]
            terms = set(query_terms(text))
            shared = terms & words
            if not shared:
                continue
            strength = (sum(rarity(t) for t in sorted(shared)) / (8 + place)
                        / duplicates[text])
            for t in sorted(terms - words - _COMMON):
                if 2 <= len(postings[t]) <= 1 + n // 35 and len(t) >= 3 and not t.isdigit():
                    links[t] += strength * rarity(t)

        scores = defaultdict(float)
        for term in rank(links)[:24]:
            for i in postings[term]:
                scores[i] += links[term]
        # Short updates often omit the original subject. Keep a few local
        # neighbors around strong matches, stopping at date boundaries.
        for place, idx in enumerate(centers):
            for delta in (-4, -2, 2, 4, 6, 8):
                neighbor = idx + delta
                if not 0 <= neighbor < len(self.rows):
                    continue
                sid, _, role, body = self.rows[neighbor]
                if role != "user" or sid != self.rows[idx][0]:
                    continue
                scores[neighbor] += (6 if _CHANGE.search(body) else 1) / (
                    (1 + place / 8) * abs(delta))
        for idx in scores:
            body = self.rows[idx][3]
            scores[idx] *= ((1 + int(bool(_CHANGE.search(body))) + int(bool(_ACTION.search(body))))
                            / duplicates[body])
            if _CONDITIONAL.search(body):
                scores[idx] *= 0.6

        # Give each rare literal a chance to surface both its earliest
        # and latest known statement. Never use the question category.
        by_time = lambda i: (self.times[self.rows[i][0]] or datetime.max, i)
        for word in sorted(words, key=lambda t: (-rarity(t), t))[:8]:
            hits = postings.get(word, ())
            if 1 <= len(hits) <= max(20, n // 18):
                for i in (min(hits, key=by_time), max(hits, key=by_time)):
                    add(i, MAX_BYTES)

        floor = MAX_BYTES - (6300 if _REPLY.search(query) else 1900)
        for idx in rank(scores):
            add(idx, floor)
            if used() >= floor - 120:
                break
        # Some replies mention a subject that does not appear in the
        # antecedent. Keep the request with the cited assistant passage.
        for idx in rank(replies):
            if idx in self.parents:
                add(idx, MAX_BYTES)
            if MAX_BYTES - used() < 150:
                break
        for idx in rank(scores):
            add(idx, MAX_BYTES)
            if MAX_BYTES - used() < 100:
                break

    def search(self, query):
        return self._search(query)

    def _search(self, query, snapshot=None):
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

        packed = False

        def render(idx):
            if idx not in cached:
                _, pos, role, body = self.rows[idx]
                limit = max_user if role == "user" else max_reply
                text = body if len(body) <= limit else excerpt(body, query, limit)[0]
                cached[idx] = (_line([pos, role, text]) if packed else
                               _line(dict(turn=pos, role=role, content=text)))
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
        allowance = int(FIRST_BYTES * (0.64 if wants_reply else 0.84))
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
            add(idx, FIRST_BYTES)
            if FIRST_BYTES - used < 180:
                break
        for idx in ranked_users:
            add(idx, FIRST_BYTES)
            if FIRST_BYTES - used < 100:
                break
        def render_result(limit):
            result = []
            for sid in sorted(chosen, key=lambda i: (self.times[i] or datetime.max, i)):
                rows = chosen[sid]
                result.append('{"date":' + _line(self.dates[sid]) + ',"turns":[' +
                              ",".join(rows[pos] for pos in sorted(rows)) + "]}")
            if len("\n".join(result).encode()) != used or used > limit:
                raise RuntimeError("unexpected retrieval bytes")
            if snapshot is not None:
                snapshot(result, {(sid, p - 1): row for sid in chosen for p, row in chosen[sid].items()})
            return result

        if snapshot is not None:
            render_result(FIRST_BYTES)
        # First-stage strings are immutable. Only fresh additions receive
        # compact windows, each a contiguous excerpt from the original.
        cached.clear()
        if self.compact:
            max_user, max_reply = 345, 420
        self._expand(query, users, replies, chosen, add, lambda: used)
        # Preserve every chosen span and its origin. Removing repeated
        # per-turn JSON field names frees space for bridging statements.
        if snapshot is not None:
            render_result(SECOND_BYTES)
        packed = True
        cached.clear()
        for block in chosen.values():
            for pos, raw in block.items():
                row = json.loads(raw)
                block[pos] = _line([pos, row["role"], row["content"]])
                used += len(block[pos].encode()) - len(raw.encode())
        self._bridge(query, users, replies, chosen, add, lambda: used)
        return render_result(MAX_BYTES)
