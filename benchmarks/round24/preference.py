"""Optional supervised local reader. Inference sees only a question, options and returned turns."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from math import log1p, sqrt
import re

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import normalize


def normalize_text(s):
    return s.replace("’", "'").replace("‘", "'").casefold()


def vectorizer(**kwargs):
    return TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, dtype=np.float32, **kwargs)


def matrix(v, questions, options):
    answers = v.transform([normalize_text(x) for x in options])
    queries = v.transform([normalize_text(q) for q in questions])
    return hstack((answers, normalize(answers.multiply(queries)))).tocsr()


# Only user turns are evidence. A withdrawal is a negative signal for the
# reader, never an instruction to mutate a book or a deletion guarantee.

_WITHDRAW = re.compile(
    r"\b(?:forget|erase|delete|remove|disregard|ignore|stop (?:keeping|using|storing)|"
    r"(?:don't|do not|never) (?:store|remember|keep|retain|use|mention)|"
    r"no longer|rather you (?:didn't|not))\b"
)
_STOP = ENGLISH_STOP_WORDS | set(
    "want like love help thanks just need really good know very maybe something tell "
    "great prefer think thing usually often currently best make ve ll don".split()
)


def words(s):
    return re.findall(r"[a-z0-9]+", normalize_text(s))


def content(tokens):
    return [t[:-1] if t.endswith("s") and not t.endswith("ss") and len(t) > 4 else t
            for t in tokens if len(t) > 2 and t not in _STOP]


def pairs(items):
    return set(zip(items, items[1:]))


class Evidence:
    """Inverted lists over a single user's visible turns. No global history cache."""

    def __init__(self, texts):
        self.postings = defaultdict(list)
        self.phrases = set()
        self.removed = set()
        self.length = []
        for i, text in enumerate(texts):
            terms = content(words(text))
            self.length.append(max(4, len(set(terms))))
            if _WITHDRAW.search(normalize_text(text)):
                self.removed.add(i)
            else:
                self.phrases.update(pairs(terms))
            for term in set(terms):
                self.postings[term].append(i)

    def support(self, terms, q, shared):
        novel = set(terms) - q
        active, withdrawn = Counter(), Counter()
        freq = []
        for token in sorted(novel):
            hits = self.postings.get(token, ())
            if not hits:
                continue
            weight = log1p(len(self.length) / len(hits)) / sqrt(shared[token])
            if self.removed.intersection(hits):
                for i in hits:
                    if i in self.removed:
                        withdrawn[i] += weight
                continue
            freq.append(len(hits))
            for i in hits:
                active[i] += weight
        norm = [v / sqrt(self.length[i]) for i, v in active.items()]
        relevant = {i for t in q for i in self.postings.get(t, ())}
        novel_phrases = {(a, b) for a, b in pairs(terms) if a not in q or b not in q}
        return [
            len(novel), len(freq), len(freq) / max(1, len(novel)), sum(freq),
            len(active), max(active.values(), default=0), max(norm, default=0),
            sum(sorted(norm)[-3:]), max(withdrawn.values(), default=0),
            max((active[i] for i in relevant), default=0),
            max((v * (i + 1) / len(self.length) for i, v in active.items()), default=0),
            len(self.phrases & novel_phrases),
        ]


def similarities(item, pool, idx):
    sim = [len(item & other) / max(1, len(item | other))
           for j, other in enumerate(pool) if j != idx]
    return sorted(sim)


def features(question, options, evidence, prior):
    """Compare candidates symmetrically. Never consume label positions or profile metadata."""
    if len(options) != 4 or len(prior) != 4:
        raise ValueError("expected four choices")
    raw = list(map(words, options))
    terms = list(map(content, raw))
    q = set(content(words(question)))
    shared = Counter(t for row in terms for t in set(row))
    grams = [pairs(row) for row in raw]
    sets = [set(row) for row in terms]
    char = [set(zip(s, s[1:], s[2:])) for s in map(normalize_text, options)]
    rows = []
    for i, s in enumerate(options):
        row, unique = raw[i], sets[i]
        rows.append([
            prior[i], len(s), len(row), len(set(row)), len(terms[i]), len(unique),
            len(q & unique), len(q & unique) / max(1, len(q)),
            len(q & unique) / max(1, len(unique)),
            sum(shared[t] == 1 for t in unique), sum(shared[t] >= 3 for t in unique),
            sum(t in ("you", "your", "yours") for t in row),
            sum(t.isnumeric() for t in row), sum(c.isupper() for c in s),
            *[s.count(p) for p in (".", ",", "?", "!", ":", "(", "-", "–", "—", "’", '"')],
            *similarities(unique, sets, i), *similarities(grams[i], grams, i),
            *similarities(char[i], char, i), *evidence.support(terms[i], q, shared),
        ])
    x = np.asarray(rows, dtype=np.float32)
    # Sorting before centering keeps floating-point reductions permutation invariant.
    return np.hstack([x, x - np.sort(x, axis=0).mean(axis=0), x - x.max(axis=0)])


class Reader:
    def __init__(self, path):
        import lightgbm as lgb

        data = json.loads(gzip.decompress((path / "text.json.gz").read_bytes()))
        self.vectorizer = vectorizer(vocabulary=data["terms"])
        self.vectorizer.idf_ = np.asarray(data["idf"], dtype=np.float32)
        self.weights = np.asarray(data["weights"])
        self.intercept = data["intercept"]
        self.model = lgb.Booster(model_file=str(path / "rank.txt"))

    def scores(self, question, options, history):
        evidence = Evidence(turn["content"] for session in history for turn in session["turns"]
                            if turn["role"] == "user")
        prior = matrix(self.vectorizer, [question] * 4, options) @ self.weights + self.intercept
        x = features(question, options, evidence, prior)
        return self.model.predict(x, num_threads=1)

    def answer(self, prompt):
        from choice import parse  # pinned Round 22 prompt parser
        question, options, history = parse(prompt)
        scores = self.scores(question, options, history)
        best = max(range(4), key=lambda i: (scores[i], hashlib.sha256(options[i].encode()).digest()))
        return "<final_answer>(" + "abcd"[best] + ")"
