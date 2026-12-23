"""Second-stage reranker over an ordered shortlist and a dated archive."""
from collections import Counter
from datetime import date
from math import log, log1p
import re

from benchmarks.omni_halu.continuation import words

_COLLECTION = re.compile(
    r"\b(?:all|every|during|many|list|multiple|collection|each|total|various|several|"
    r"across|long|different|how much)\b", re.I
)
_GENERIC = set("help remember find recall many would could show tell picture photo video today".split())


class EpisodeRanker:
    """Rerank no more than 32 initial hits. Times are ordinal minutes or zero if unknown."""

    def __init__(self, texts, times):
        self.times = [int(t) for t in times]
        if len(texts) != len(self.times):
            raise ValueError("inconsistent corpus")
        self.years = [str(date.fromordinal(t // 1440).year) if t else "" for t in self.times]
        self.lengths = [len(t) for t in texts]
        self.terms = [words(t) for t in texts]
        self.df = Counter(t for vocabulary in self.terms for t in vocabulary)

    def rerank(self, question, hits):
        if not isinstance(question, str) or not question.strip():
            raise ValueError("missing question")
        if (any(type(j) is not int or not 0 <= j < len(self.times) for j in hits)
                or len(set(hits)) != len(hits)):
            raise ValueError("expected distinct in-scope hit positions")
        broad = _COLLECTION.search(question)
        rare = {t for t in words(question) - _GENERIC if self.df[t] < 40}
        pool = hits[:32]
        direct, selection = {}, {}
        for rank, j in enumerate(pool):
            score = -log(3 + rank)
            if self.years[j] and self.years[j] in question:
                score += .35
            if not broad:
                score += .20 * len(rare & self.terms[j])
                # No chaining. Only higher-ranked records from the original
                # shortlist support the same three-hour episode.
                stamp = self.times[j]
                if stamp:
                    neighbors = sum(bool(self.times[k]) and abs(stamp - self.times[k]) <= 180
                                    for k in pool[:rank])
                    score += .25 * log1p(neighbors)
            direct[j] = score
            # Limit the influence of verbose correspondence and long OCR
            # on collection membership. Preserve direct relevance within it.
            selection[j] = score - (.00004 * self.lengths[j] if broad else 0)
        picked = sorted(pool, key=selection.get, reverse=True)
        return sorted(picked[:10], key=direct.get, reverse=True) + picked[10:] + list(hits[32:])
