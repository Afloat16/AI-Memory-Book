"""Re-rank timestamped text with explicit time, medium and local event evidence."""

import re
from collections import Counter
from datetime import date

import numpy as np

from memory_book.document_index import Document, DocumentIndex
from memory_book.text import query_terms

STAMP = re.compile(r"^Timestamp: (\d{4}-\d\d-\d\d)", re.M)
CLOCK = re.compile(r"^Timestamp: (\d{4}-\d\d-\d\d) (\d\d):(\d\d)", re.M)
MONTH = {m: n for n, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1
)}


def document(n, text):
    stamp = STAMP.search(text)
    return Document(str(n), text, date.fromisoformat(stamp[1]) if stamp else None)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def pairs(tokens):
    return set(zip(tokens, tokens[1:]))


def lexical(texts, queries):
    """Reproduce the earlier public client in addition to returning its scores."""
    docs = [document(i, t) for i, t in enumerate(texts)]
    tokens = [words(t) for t in texts]
    scores = np.zeros((len(queries), len(docs)), dtype=np.float32)
    control = []
    with DocumentIndex(docs) as index:
        for i, question in enumerate(queries):
            hits = index.search(question, limit=100)
            keywords = set(query_terms(question))
            phrases = pairs(words(question))
            counts = Counter(h.document.recorded_on for h in hits[:10])

            def score(hit):
                doc = hit.document
                body = tokens[int(doc.key)]
                adjacency = len(phrases.intersection(pairs(body)))
                lead = len(keywords.intersection(body[:55]))
                same_day = counts[doc.recorded_on] if doc.recorded_on else 0
                return hit.score + (0.08 * adjacency + 0.08 * lead + 0.03 * same_day)

            values = [(int(h.document.key), score(h)) for h in hits]
            control.append([j for j, _ in sorted(values, key=lambda v: -v[1])][:50])
            for j, value in values:
                scores[i, j] = value
    return scores, control


def intent(texts, queries):
    """Soft clues. A date of writing does not always identify the event date."""
    stamps = [STAMP.search(t) for t in texts]
    days = np.array([date.fromisoformat(m[1]).toordinal() if m else 0 for m in stamps])
    media = np.array([s.startswith("Type: ") for s in texts])
    video = np.array([s.startswith("Type: video") for s in texts])
    result = np.zeros((len(queries), len(texts)), dtype=np.float32)
    for i, question in enumerate(queries):
        q = question.lower()
        match = re.search(r"\btoday is ([a-z]+) (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})\b", q)
        if match and match[1][:3] in MONTH:
            try:
                anchor = date(int(match[3]), MONTH[match[1][:3]], int(match[2])).toordinal()
            except ValueError:
                continue
            gap = anchor - days
            result[i] += np.exp(-np.abs(gap) / 10)
            result[i] -= (gap < -1) * 0.45
        if re.search(r"\b(photo|photos|photograph|image|pictures?|images|videos?)\b", q):
            result[i] += media * 0.40
        if re.search(r"\bvideos?\b", q):
            result[i] += video * 0.35
        if re.search(r"\b(e-?mails?|inbox)\b", q):
            result[i] -= media * 0.40
    return result


def minutes(texts):
    stamps = [CLOCK.search(t) for t in texts]
    return np.array([
        date.fromisoformat(m[1]).toordinal() * 1440 + int(m[2]) * 60 + int(m[3]) if m else 0
        for m in stamps
    ])


def support(scores, times, k=6, width=30):
    """Reward neighbors of initial hits. Exclude a hit's own timestamp vote."""
    k = min(k, len(times))
    top = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    result = np.zeros_like(scores)
    for j in range(k):
        centers = times[top[:, j]]
        valid = centers != 0
        distance = np.abs(centers[:, None] - times[None, :])
        near = np.exp(-distance / width, dtype=np.float32)
        near[~valid, :] = 0
        near[:, times == 0] = 0
        near[np.arange(len(scores)), top[:, j]] = 0
        result += near
    return result


def order(scores):
    return np.argsort(-scores, axis=1, kind="stable")[:, :50].tolist()
