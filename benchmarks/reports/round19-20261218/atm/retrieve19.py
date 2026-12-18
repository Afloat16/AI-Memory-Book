"""Score only formatted document text and query strings. Emit positions."""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "round18-20261217" / "atm"))
from events import intent, lexical, minutes, order, support, words
from memory_book.text import STOP

# English conversational filler and explicit media words. The media words
# already have separate channels in intent and modality.
FILTER = STOP | frozenset("""
    recall remember help find day time today much many saw see seeing had
    having have has take taking taken took during after before went also very
    there would once want got some really lot like last ago back give good
    while name place look looking may just coming were get can these one
    actually photo photos video image images videos picture pictures
    """.split())

VISUAL = re.compile(
    r"\b(?:remember|seeing|see|saw|spotted|ate|dinner|lunch|breakfast|meal|restaurant|"
    r"visited|visiting|tasted|walked|walking|stroll|dog|cat|sunset|poster|view|wearing|display)\b"
)
TRANSACTION = re.compile(
    r"\b(?:cost|pay|paid|bookings?|tickets?|registration|deadline|delivery|bought|"
    r"purchase|order|ordered|flight|train|refund|reference|fee|application|confirmation|"
    r"scheduled|bill|invoices?|reservations?|password|receipt|shipping|price)\b"
)


def modality(texts, queries):
    """Use soft priors. The words of a request never exclude any source."""
    signals = np.zeros((len(queries), len(texts)), dtype=np.float32)
    media = np.array([text.startswith("Type: ") for text in texts])
    video = np.array([text.startswith("Type: video") for text in texts])
    for i, raw in enumerate(queries):
        q = raw.lower()
        if VISUAL.search(q):
            signals[i] += media
        if TRANSACTION.search(q):
            signals[i] -= media
        if re.search(r"\b(?:photo(?:graph)?s?|images?|pictures?)\b", q):
            signals[i] += media
            signals[i] -= video
        if re.search(r"\bvideos?\b", q):
            signals[i] += 2 * video
    return signals


def terms(text):
    return [
        w[:-1] if w.endswith("s") and len(w) > 4 and not w.endswith("ss") else w
        for w in words(text) if len(w) > 1 and w not in FILTER
    ]


def coverage(texts, queries):
    """Saturating IDF-weighted term coverage over all records."""
    requested = [set(terms(q)) for q in queries]
    wanted = set().union(*requested)
    postings = defaultdict(list)
    for j, text in enumerate(texts):
        for term, frequency in Counter(terms(text)).items():
            if term in wanted:
                postings[term].append((j, frequency))
    hits = np.zeros((len(queries), len(texts)), dtype=np.float32)
    for i, keywords in enumerate(requested):
        for term in sorted(keywords):
            if postings[term]:
                indices, frequency = np.asarray(postings[term]).T
                idf = np.log((len(texts) + 1) / (len(indices) + 1))
                hits[i, indices] += idf * 2 * frequency / (1 + frequency)
        hits[i] /= np.sqrt(max(1, len(keywords)))
    return hits


def topics(texts, queries):
    """Soft agreement on common activity categories across different media."""
    patterns = [
        r'hotel|hostel|apartment|check[- ]?in|check[- ]?out|stay|stayed|staying|nights?|accommodation|villa|lodge|resort|motel',
        r'meals?|breakfast|lunch|dinner|restaurant|dessert|cafe|cafeteria|brunch|food|eating|cuisine|dishes|plates?|dining|menu|snack|bakery|cake',
        r'flights?|flown|fly|airlines?|airways|departure|arrival|airport|boarding|landed',
        r'conference|convention|poster|symposium|registration|proceedings|slides?|presentations?|lecture|keynote|talks?',
        r'cab|taxi|ride|uber|fare|driver',
        r'money|cost|spent|spend|pay|paid|payment|invoice|order|receipt|amount|price|purchase|total|reimburs\w*',
    ]
    score = np.zeros((len(queries), len(texts)), dtype=np.float32)
    for pattern in patterns:
        regex = re.compile(r'\b(?:'+pattern+r')\b',re.I)
        rows = [i for i, q in enumerate(queries) if regex.search(q)]
        hits = [j for j, t in enumerate(texts) if regex.search(t)]
        score[np.ix_(rows, hits)] += 1
    collection = re.compile(
        r"\b(?:occasions|during|album|collection|multiple|where|took|images?|photos?|pictures?|videos?)\b", re.I
    )
    media = np.asarray([s.startswith("Type: ") for s in texts])
    broad = np.asarray([bool(collection.search(q)) for q in queries], dtype=np.float32)
    return 1.25 * score + broad[:, None] * media


def select(scores, times):
    """Retrieve an event neighborhood, then favor direct evidence within it."""
    votes = support(scores, times, k=3, width=30)
    ranking = np.asarray(order(scores + 1.75 * votes))
    head = ranking[:, :10]
    direct = np.take_along_axis(scores + 0.30 * votes, head, axis=1)
    within = np.argsort(-direct, axis=1, kind="stable")
    ranking[:, :10] = np.take_along_axis(head, within, axis=1)
    return ranking.tolist()


def combine(texts, queries, scores, vectors):
    n = len(queries)
    if vectors.shape != (n + len(texts), 384) or not np.isfinite(vectors).all():
        raise ValueError("invalid embedding matrix")
    times = minutes(texts)
    prior = intent(texts, queries)
    similarity = vectors[:n] @ vectors[n:].T
    old = scores + prior + 10.0 * similarity
    new = (0.25 * scores + prior + 15.0 * similarity
           + 0.75 * modality(texts, queries) + 0.35 * coverage(texts, queries)
           + topics(texts, queries))
    return {
        "round18": order(old + 0.70 * support(old, times)),
        "candidate": select(new, times),
    }


def rank(texts, queries, model_dir):
    if any(type(value) is not str for value in texts + queries):
        raise TypeError("inputs must be strings")
    import onnxruntime as ort

    ort.disable_telemetry_events()
    from embeddings import encode, inputs

    scores, _ = lexical(texts, queries)
    return combine(texts, queries, scores, encode(inputs(texts, queries), model_dir))


if __name__ == "__main__":
    json.dump(rank(*json.load(sys.stdin), Path(sys.argv[1])), sys.stdout)
