"""Text-only retrieval subprocess. No source IDs or answer fields."""

import json
from pathlib import Path
import sys

from embeddings import encode, inputs
from events import lexical, intent, support, minutes, order


def combine(texts, queries, scores, control, vectors):
    count = len(queries)
    if vectors.shape != (count + len(texts), 384):
        raise ValueError("Unexpected embedding dimensions")
    times = minutes(texts)
    initial = scores + intent(texts, queries)
    event = initial + 0.30 * support(initial, times)
    similarity = vectors[:count] @ vectors[count:].T
    fused = initial + 10.0 * similarity
    candidate = fused + 0.70 * support(fused, times)
    return dict(control=control, event=order(event), candidate=order(candidate))


def rank(texts, queries, model_dir):
    if not all(type(s) is str for s in texts + queries):
        raise ValueError("expected plain text")
    scores, control = lexical(texts, queries)
    vectors = encode(inputs(texts, queries), model_dir)
    return combine(texts, queries, scores, control, vectors)


if __name__ == "__main__":
    json.dump(rank(*json.load(sys.stdin), Path(sys.argv[1])), sys.stdout)
