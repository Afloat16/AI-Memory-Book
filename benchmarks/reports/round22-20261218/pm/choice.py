"""Local multiple-choice reader. Consume only the formatted message body."""
from collections import Counter
import gzip
import hashlib
import json
from math import log, sqrt
from pathlib import Path
import re

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parent


def normalize_text(s):
    return s.replace("’", "'").replace("‘", "'").casefold()


def matrix(v, questions, options):
    answers = v.transform([normalize_text(x) for x in options])
    queries = v.transform([normalize_text(q) for q in questions])
    return hstack((answers, normalize(answers.multiply(queries)))).tocsr()


_IGNORE = ENGLISH_STOP_WORDS | frozenset(
    "want like help thanks just need really good know very maybe something tell great prefer think thing usually often currently best".split()
)
_DELETE = re.compile(
    r"\b(?:forget (?:that|the|my|about)|do not (?:keep|store|remember)|remove (?:my|the)|"
    r"erase (?:my|that)|stop (?:keeping|storing|remembering))\b", re.I
)


def tokens(text):
    terms = re.findall("[a-z]{3,}", text.lower())
    return frozenset(
        (w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 4 else w)
        for w in terms if w not in _IGNORE
    )


def support(question, options, history):
    """Score novel option terms against user evidence and explicit withdrawals."""
    active, removed = [], []
    for session in history:
        for turn in session["turns"]:
            if turn["role"] != "user":
                continue
            text = turn["content"]
            terms = tokens(text)
            if terms:
                (removed if _DELETE.search(text) else active).append(terms)
    count = Counter(x for record in active for x in record)
    query = tokens(question)
    candidates = [tokens(option) - query for option in options]
    shared = Counter(x for c in candidates for x in c)
    removed_tokens = frozenset().union(*removed)
    scale = max(log(max(1, len(active))), 1)

    def feature(c):
        penalty = max((len(c & d) / sqrt(len(d)) for d in removed), default=0.0)
        usable = c - removed_tokens

        def overlap(record):
            weight = sum(
                (1 - log(count[token]) / scale) / sqrt(shared[token]) for token in sorted(usable & record)
            )
            return weight / sqrt(max(4, len(record)))

        memory = max(map(overlap, active), default=0.0)
        return 2.0 * memory - 5.0 * penalty

    return np.array([feature(c) for c in candidates])


def parse(prompt):
    from utils.prompts import CONTEXT_TEMPLATE, PM_ANSWER_PROMPT

    start, rest = PM_ANSWER_PROMPT.split("{context}")
    before_question, rest = rest.split("{question}")
    before_options, closing = rest.split("{options}")
    prefix = start + CONTEXT_TEMPLATE.format(memories="")
    if not prompt.startswith(prefix) or not prompt.endswith(closing):
        raise ValueError("unexpected prompt format")
    body = prompt[len(prefix):-len(closing)]
    history, rest = body.split(before_question, 1)
    question, formatted = rest.rsplit(before_options, 1)
    if not formatted.startswith("(a) "):
        raise ValueError("missing options")
    option = formatted[4:]
    options = []
    for label in "bcd":
        first, option = option.split("\n(" + label + ") ", 1)
        options.append(first)
    options.append(option)
    return question, options, [json.loads(item) for item in history.split("\n") if item]


class Reader:
    def __init__(self):
        raw = gzip.decompress((ROOT / "model.json.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest() != json.loads((ROOT / "training.json").read_bytes())["weights_sha256"]:
            raise ValueError("inconsistent weights")
        data = json.loads(raw)
        self.v = TfidfVectorizer(ngram_range=(1, 2), vocabulary=data["terms"], sublinear_tf=True, dtype=np.float32)
        self.v.idf_ = np.asarray(data["idf"], dtype=np.float32)
        self.weights = np.asarray(data["weights"])
        self.intercept = data["intercept"]

    def scores(self, question, options, history):
        x = matrix(self.v, [question] * len(options), options)
        return x @ self.weights + self.intercept + support(question, options, history)

    def answer(self, prompt):
        question, options, history = parse(prompt)
        scores = self.scores(question, options, history)
        best = max(range(4), key=lambda i: (scores[i], hashlib.sha256(options[i].encode()).digest()))
        return "<final_answer>(" + "abcd"[best] + ")"
