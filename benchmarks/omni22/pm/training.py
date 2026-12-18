"""Fit the local answer relevance model on training examples only."""
import ast
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer

from choice import ROOT, matrix, normalize_text

CHECKSUM = {
    "train": "62abb042f529818a22be4ced84b683364f000af68608008c20186527740276d6",
    "val": "a47a7dd3879de5e282c6d15266437ed44cf69c0c93c79634645dbd73d655b29a",
    "benchmark": "95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52",
}


def rows(split):
    path = ROOT / (split + ".csv.gz")
    opener = gzip.open if path.exists() else open
    if not path.exists():
        path = ROOT / (split + ".csv")
    with opener(path, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != CHECKSUM[split]:
            raise ValueError("dataset checksum")
    with opener(path, "rt", encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


def people(split):
    # Only profile identifiers and source links are used for exclusion.
    index = {}
    for row in rows(split):
        person = int(row["persona_id"])
        link = row["chat_history_32k_link"]
        if index.setdefault(person, link) != link:
            raise ValueError("inconsistent history")
    return index


def supervise():
    training, validation, benchmark = map(people, ("train", "val", "benchmark"))
    dev = {key: val for key, val in validation.items() if key % 10 == 0}
    if dev.keys() & benchmark.keys() or set(dev.values()) & set(benchmark.values()):
        raise ValueError("development cohort overlaps the evaluation split")
    stats = dict(train_people=len(training), validation_people=len(validation), benchmark_people=len(benchmark),
                 val_sample_people=len(dev), train_test_shared_people=len(training.keys() & benchmark.keys()),
                 train_test_shared_links=len(set(training.values()) & set(benchmark.values())),
                 excluded_test=0, excluded_dev=0, invalid=0)
    questions, choices, positive, people_used = [], [], [], set()
    for row in rows("train"):
        person, link = int(row["persona_id"]), row["chat_history_32k_link"]
        if person in benchmark or link in benchmark.values():
            stats["excluded_test"] += 1
            continue
        if person in dev or link in dev.values():
            stats["excluded_dev"] += 1
            continue
        try:
            question = ast.literal_eval(row["user_query"])["content"]
            options = [row["correct_answer"]] + json.loads(row["incorrect_answers"])
            if len(options) != 4 or not all(isinstance(s, str) and s.strip() for s in options):
                raise ValueError("invalid alternatives")
        except (SyntaxError, ValueError, TypeError, KeyError):
            stats["invalid"] += 1
            continue
        people_used.add(person)
        questions.extend([question] * 4)
        choices.extend(options)
        positive.extend([1, 0, 0, 0])
    stats.update(fit_people=len(people_used), fit_questions=len(choices) // 4)
    return questions, choices, positive, stats


def main():
    questions, choices, target, stats = supervise()
    print(stats, flush=True)
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=8, max_features=80000, sublinear_tf=True, dtype=np.float32)
    v.fit([normalize_text(s) for s in choices])
    matrix_x = matrix(v, questions, choices)
    model = LogisticRegression(C=8.0, solver="liblinear", random_state=0, max_iter=200)
    model.fit(matrix_x, target)
    model_data = dict(terms=v.get_feature_names_out().tolist(), idf=v.idf_.tolist(),
                      weights=model.coef_[0].tolist(), intercept=float(model.intercept_[0]))
    content = json.dumps(model_data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    stats["weights_sha256"] = hashlib.sha256(content).hexdigest()
    (ROOT / "model.json.gz").write_bytes(gzip.compress(content, compresslevel=3, mtime=0))
    (ROOT / "training.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats["weights_sha256"])


if __name__ == "__main__":
    main()
