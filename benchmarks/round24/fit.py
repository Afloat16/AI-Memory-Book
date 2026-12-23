"""Fit the optional preference reader on disjoint training histories only."""
import argparse
import ast
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

from benchmarks.round24.preference import vectorizer, matrix, features, normalize_text

CHECKSUM = {
    "train": "62abb042f529818a22be4ced84b683364f000af68608008c20186527740276d6",
    "val": "a47a7dd3879de5e282c6d15266437ed44cf69c0c93c79634645dbd73d655b29a",
    "benchmark": "95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52",
}


def rows(root, split):
    path = root / (split + ".csv")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != CHECKSUM[split]:
            raise ValueError("unexpected data revision")
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


def people(root, split):
    result = {}
    for row in rows(root, split):
        pid, link = int(row["persona_id"]), row["chat_history_32k_link"]
        if result.setdefault(pid, link) != link:
            raise ValueError("inconsistent history")
    return result


def example(row):
    q = ast.literal_eval(row["user_query"])["content"]
    gold = row["correct_answer"]
    options = [gold] + json.loads(row["incorrect_answers"])
    if len(options) != 4 or not all(isinstance(s, str) and s.strip() for s in options):
        raise ValueError("bad options")
    options.sort(key=lambda s: hashlib.sha256(s.encode()).digest())
    return q, options, options.index(gold)


def training_set(root):
    test = people(root, "benchmark")
    dev = {k: v for k, v in people(root, "val").items() if k % 10 == 0}
    if test.keys() & dev.keys() or set(test.values()) & set(dev.values()):
        raise ValueError("development users overlap benchmark")
    excluded = Counter()
    samples = []
    for row in rows(root, "train"):
        pid, link = int(row["persona_id"]), row["chat_history_32k_link"]
        if pid in test or link in test.values():
            excluded["benchmark"] += 1
        elif pid in dev or link in dev.values():
            excluded["development"] += 1
        else:
            try:
                samples.append((pid, link, *example(row)))
            except (SyntaxError, ValueError, TypeError, KeyError):
                excluded["invalid"] += 1
    if len(samples) != 16761 or len({s[0] for s in samples}) != 721:
        raise ValueError("unexpected training set")
    print("excluded", dict(excluded), flush=True)
    return samples


def fit_text(samples, out):
    # The stacker must never see in-sample answer predictions.
    groups = np.repeat([x[1] for x in samples], 4)
    questions = np.repeat([x[2] for x in samples], 4)
    options = [normalize_text(s) for x in samples for s in x[3]]
    y = np.array([i == x[4] for x in samples for i in range(4)])
    vec = vectorizer(min_df=8, max_features=80000)
    vec.fit(options)
    x = matrix(vec, questions, options)
    preds = np.empty(len(y))
    model = LogisticRegression(C=8, solver="liblinear", random_state=0, max_iter=200)
    for train, held in GroupKFold(4).split(x, y, groups):
        model.fit(x[train], y[train])
        preds[held] = model.decision_function(x[held])
        print("cross-fit", len(held), flush=True)
    model.fit(x, y)
    data = dict(terms=vec.get_feature_names_out().tolist(), idf=vec.idf_.tolist(),
                weights=model.coef_[0].tolist(), intercept=float(model.intercept_[0]))
    (out / "text.json.gz").write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))
    return preds.reshape(-1, 4)


def fit_ranker(samples, root, out, preds):
    from benchmarks.round24.preference import Evidence
    import lightgbm as lgb

    by_user = {}
    data, target = [], []
    for (pid, link, q, options, gold), prior in zip(samples, preds, strict=True):
        if pid not in by_user:
            with gzip.open(root / "history" / (Path(link).name + ".gz")) as f:
                turns = json.load(f)["chat_history"]
            by_user[pid] = Evidence(m["content"] for m in turns if m["role"] == "user" and m["content"].strip())
        data.append(features(q, options, by_user[pid], prior))
        target.extend(int(i == gold) for i in range(4))
    dataset = lgb.Dataset(np.vstack(data), label=target, group=[4] * len(samples))
    params = dict(objective="lambdarank", learning_rate=0.055, num_leaves=23, min_data_in_leaf=80,
                  feature_fraction=0.8, seed=42, num_threads=2, deterministic=True, force_col_wise=True)
    model = lgb.train(params, dataset, num_boost_round=240)
    model.save_model(str(out / "rank.txt"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    train = training_set(args.root)
    fit_ranker(train, args.root, args.out, fit_text(train, args.out))
