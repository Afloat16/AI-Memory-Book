"""Optional complementary-turn selection for local neural dialogue retrieval.

Only a question and the original speaker/text turns enter this component.
It keeps the frozen neural policy's first results, then discounts overlapping
nearby contexts for questions asking for a collection. Source coordinates
remain individual original turns; neighboring text is used for scoring only.

The caller supplies the pinned local ``predict(question, passages)`` reranker.
No model or network access is needed to import the module.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
import re

from benchmarks.dialogue_retrieval import Dialogue as LexicalDialogue
from memory_book.text import terms


def collection_question(question: str) -> bool:
    """Recognize explicit collection wording without knowing a task category."""
    value = question.casefold()
    if re.search(r"\b(?:how many|in what ways|what kinds|what types|which kinds|which types|in common|list all|list the)\b", value):
        return True
    if re.search(r"\b(?:what|which)\s+(?:are|were)\b", value):
        return True
    # A plural interrogative head, optionally with one descriptive adjective.
    # Exclude auxiliaries whose spelling happens to end in s.
    match = re.search(r"\b(?:what|which)\s+([a-z]+)(?:\s+([a-z]+))?", value)
    if match:
        auxiliaries = {"is", "was", "has", "does", "his", "hers", "its", "this"}
        if match[1] in auxiliaries:
            return False
        return any(word and len(word) > 3 and word.endswith("s") and
                   word not in auxiliaries for word in match.groups())
    return False


@dataclass(frozen=True)
class Selection:
    candidates: int = 80
    context_mix: float = 0.5
    neighbor_penalty: float = 1.5
    protected: int = 3
    collection_only: bool = True

    def __post_init__(self):
        if not 40 <= self.candidates <= 80:
            raise ValueError("candidates must be between 40 and 80")
        if not 0 <= self.context_mix <= 1:
            raise ValueError("context_mix must be between zero and one")
        if not math.isfinite(self.neighbor_penalty) or self.neighbor_penalty < 0:
            raise ValueError("neighbor_penalty must be finite and nonnegative")
        if not 0 <= self.protected <= 10:
            raise ValueError("protected must be between zero and ten")


def select_turns(question, positions, lexical, own, context, *, selection, limit=10):
    """Rank source coordinates from label-free relevance features.

    The first forty positions are exactly the historical candidate order.
    Original lexical/fusion weights stay fixed. ``selection`` changes only
    the optional complementary selection stage.
    """
    if limit <= 0 or not positions:
        return []
    if not len(positions) == len(lexical) == len(own) == len(context):
        raise ValueError("feature lengths differ")
    positions = [tuple(key) for key in positions]
    if len(set(positions)) != len(positions):
        raise ValueError("duplicate source coordinates")
    if any(not math.isfinite(value) for values in (lexical, own, context) for value in values):
        raise ValueError("non-finite relevance feature")
    if lexical[0] <= 0 or any(value < 0 for value in lexical):
        raise ValueError("invalid lexical relevance")

    def fused(index, mix):
        return ((1 - mix) * own[index] + mix * context[index] +
                12 * math.log(max(1e-9, lexical[index] / lexical[0])))

    baseline = sorted(range(min(40, len(positions))),
                      key=lambda i: (-fused(i, 0.75), positions[i]))
    depth = min(limit, 10)
    if selection is None or (selection.collection_only and not collection_question(question)):
        return [positions[i] for i in baseline[:depth]]
    chosen = baseline[:min(selection.protected, depth)]
    remaining = set(range(min(selection.candidates, len(positions)))) - set(chosen)
    scores = {i: fused(i, selection.context_mix) for i in remaining}
    while remaining and len(chosen) < depth:
        def rank(index):
            session, position = positions[index]
            overlap = max((math.exp(-abs(position - positions[j][1]) / 2)
                           for j in chosen if session == positions[j][0]), default=0)
            return -scores[index] + selection.neighbor_penalty * overlap, positions[index]
        index = min(remaining, key=rank)
        chosen.append(index)
        remaining.remove(index)
    return [positions[i] for i in chosen]


class Dialogue(LexicalDialogue):
    """An isolated conversation, with a caller-supplied local reranker."""

    def __init__(self, reranker, selection: Selection | None = Selection()):
        super().__init__("context")
        self.reranker = reranker
        self.selection = selection
        self.raw = {}

    def add(self, utterances):
        utterances = list(utterances)
        for position, row in enumerate(utterances):
            self.raw[self.sessions, position] = tuple(row)
        super().add(utterances)

    def candidates(self, question, limit=80):
        """The frozen lexical candidate policy, with only its bound extended."""
        if not self.keys:
            self.flush()
        query = tuple(terms(question))
        named = {name for name in self.speakers if name and any(
            name == query[i:i + len(name)] for i in range(len(query)))}
        ignored = {word for name in self.speakers for word in name}
        ignored.update("have has had he she his her him they their them there been".split())
        scores = defaultdict(float)
        for token in dict.fromkeys(terms(question, query=True)):
            if token in ignored:
                continue
            matches = [self.keys[row[0]] for row in self.book.db.execute(
                "SELECT rowid FROM pages_stem_fts WHERE pages_stem_fts MATCH ?",
                ('body:"' + token.replace('"', '""') + '"',))]
            if not matches:
                continue
            idf = math.log((len(self.turns) + 1) / (len(matches) + 0.5))
            proximity = {}
            for session, position in matches:
                for distance, factor in ((0, 1), (-1, .60), (1, .62), (-2, .75),
                                         (2, .75), (-3, .18), (3, .18)):
                    key = session, position + distance
                    if key in self.turns:
                        if distance == 1 and self.turns[session, position][2]:
                            factor *= 1.5
                        proximity[key] = max(proximity.get(key, 0), factor)
            for key, factor in proximity.items():
                scores[key] += idf * factor
        for key in scores:
            speaker, personal, asking = self.turns[key]
            if speaker in named:
                scores[key] *= 1.25
            if personal:
                scores[key] *= 1.16
            if asking and not personal:
                scores[key] *= .86
        return sorted(scores, key=lambda key: (-scores[key], key))[:limit], scores

    def features(self, question, count=80):
        """Return raw relevance features, without any evidence annotations.

        The first forty candidates are scored separately to preserve the
        frozen policy's inference batches, including its short final batch.
        Extra candidates cannot change padding or logits of those forty.
        """
        positions, scores = self.candidates(question, count)
        own_logits, context_logits = [], []
        def line(key):
            speaker, text = self.raw[key]
            return f"{speaker}: {text}"
        for offset in range(0, len(positions), 40):
            batch = positions[offset:offset + 40]
            own = [line(key) for key in batch]
            context = ["\n".join(line((s, j)) for j in range(p - 1, p + 2)
                                 if (s, j) in self.raw) for s, p in batch]
            own_logits.extend(self.reranker.predict(question, own))
            context_logits.extend(self.reranker.predict(question, context))
        return dict(positions=positions, lexical=[scores[key] for key in positions],
                    own=own_logits, context=context_logits)

    def search(self, question, limit):
        if limit <= 0 or not self.turns:
            return []
        active = self.selection and (not self.selection.collection_only or collection_question(question))
        count = self.selection.candidates if active else 40
        return select_turns(question, **self.features(question, count),
                            selection=self.selection, limit=limit)


@dataclass(frozen=True)
class HybridSelection:
    """Bounded semantic candidate union; weights are development parameters."""
    dense_candidates: int = 40
    context_mix: float = 0.5
    fusion_weight: float = 4.0
    protected: int = 3
    neighbor_penalty: float = 0.0

    def __post_init__(self):
        if not 1 <= self.dense_candidates <= 40:
            raise ValueError("dense_candidates must be between one and forty")
        if not 0 <= self.context_mix <= 1 or not 0 <= self.protected <= 10:
            raise ValueError("invalid context/protected bound")
        if any(not math.isfinite(v) or v < 0 for v in (self.fusion_weight, self.neighbor_penalty)):
            raise ValueError("weights must be finite and nonnegative")


def select_hybrid(question, positions, lexical, own, context, lexical_ranks,
                  dense_ranks, baseline_count, *, selection, limit=10):
    """Fuse semantic and lexical candidates without evidence/category inputs."""
    if not positions or limit <= 0:
        return []
    if not 0 <= baseline_count <= min(40, len(positions)):
        raise ValueError("invalid baseline candidate count")
    if any(len(values) != len(positions) for values in
           (lexical, own, context, lexical_ranks, dense_ranks)):
        raise ValueError("feature lengths differ")
    positions = [tuple(key) for key in positions]
    if len(set(positions)) != len(positions):
        raise ValueError("duplicate source coordinates")
    if any(not math.isfinite(v) for values in (lexical, own, context) for v in values):
        raise ValueError("non-finite relevance feature")
    if any(rank is not None and (not isinstance(rank, int) or rank < 1)
           for values in (lexical_ranks, dense_ranks) for rank in values):
        raise ValueError("invalid retrieval rank")
    baseline = select_turns(question, positions[:baseline_count], lexical[:baseline_count],
                            own[:baseline_count], context[:baseline_count], selection=None)
    depth = min(limit, 10)
    if selection is None:
        return baseline[:depth]
    inverse = {key: i for i, key in enumerate(positions)}
    selected = [inverse[key] for key in baseline[:min(selection.protected, depth)]]
    remaining = set(range(len(positions))) - set(selected)
    rrf = [sum(1 / (60 + rank) for rank in (lexical_rank, dense_rank) if rank is not None)
           for lexical_rank, dense_rank in zip(lexical_ranks, dense_ranks)]
    ceiling = max(rrf)
    if ceiling <= 0:
        raise ValueError("all candidates lack retrieval ranks")
    scores = [((1 - selection.context_mix) * a + selection.context_mix * b +
               selection.fusion_weight * math.log(max(1e-9, cue / ceiling)))
              for a, b, cue in zip(own, context, rrf)]
    while remaining and len(selected) < depth:
        def rank(index):
            session, position = positions[index]
            overlap = max((math.exp(-abs(position - positions[j][1]) / 2)
                           for j in selected if session == positions[j][0]), default=0)
            return -scores[index] + selection.neighbor_penalty * overlap, positions[index]
        index = min(remaining, key=rank)
        selected.append(index)
        remaining.remove(index)
    return [positions[index] for index in selected]


class HybridDialogue(Dialogue):
    """Semantic candidate coverage with exact-source local cross-encoding.

    ``embedding_model`` is the project's already pinned optional SemanticModel.
    Its vectors belong to this conversation instance and are invalidated by
    every new session. No data or ranking cache is shared across questions.
    """

    def __init__(self, reranker, embedding_model, selection=HybridSelection()):
        super().__init__(reranker, selection=None)
        self.embedding_model = embedding_model
        self.hybrid_selection = selection
        self._vectors = None
        self._vector_keys = []

    def add(self, utterances):
        super().add(utterances)
        self._vectors = None
        self._vector_keys = []

    def flush(self):
        super().flush()
        if self._vectors is not None:
            return
        positions = sorted(self.raw)
        documents = [{"id": str(index), "content": f"{self.raw[key][0]}: {self.raw[key][1]}"}
                     for index, key in enumerate(positions)]
        vectors = self.embedding_model.encode_pages(documents)
        np = self.embedding_model.np
        self._vector_keys = [positions[int(row[0])] for row in vectors]
        self._vectors = (np.stack([np.frombuffer(row[-1], dtype="<f4") for row in vectors])
                         if vectors else np.empty((0, 384), dtype="<f4"))

    def dense_scores(self, question):
        if self._vectors is None:
            self.flush()
        if not len(self._vectors):
            return {}
        queries = self.embedding_model.encode_query(question)
        if not len(queries):
            return {}
        similarities = (queries @ self._vectors.T).max(axis=0)
        scores = {}
        for key, value in zip(self._vector_keys, similarities):
            scores[key] = max(scores.get(key, -math.inf), float(value))
        return scores

    def hybrid_features(self, question):
        """Run fresh inference; baseline forty retain their original batches."""
        baseline, lexical = self.candidates(question, 40)
        dense = self.dense_scores(question)
        dense_order = sorted(dense, key=lambda key: (-dense[key], key))
        dense_count = self.hybrid_selection.dense_candidates if self.hybrid_selection else 40
        baseline_set = set(baseline)
        extra = [key for key in dense_order[:dense_count] if key not in baseline_set]
        positions = baseline + extra
        own_logits, context_logits = [], []
        def line(key):
            speaker, text = self.raw[key]
            return f"{speaker}: {text}"
        for batch in (baseline, extra):
            if not batch:
                continue
            own = [line(key) for key in batch]
            context = ["\n".join(line((s, j)) for j in range(p - 1, p + 2)
                                 if (s, j) in self.raw) for s, p in batch]
            own_logits.extend(self.reranker.predict(question, own))
            context_logits.extend(self.reranker.predict(question, context))
        lexical_order = sorted(lexical, key=lambda key: (-lexical[key], key))
        lexical_rank = {key: i + 1 for i, key in enumerate(lexical_order)}
        dense_rank = {key: i + 1 for i, key in enumerate(dense_order)}
        return dict(positions=positions, lexical=[lexical.get(key, 0) for key in positions],
                    own=own_logits, context=context_logits,
                    lexical_ranks=[lexical_rank.get(key) for key in positions],
                    dense_ranks=[dense_rank.get(key) for key in positions],
                    baseline_count=len(baseline))

    def search(self, question, limit):
        if limit <= 0 or not self.turns:
            return []
        return select_hybrid(question, **self.hybrid_features(question),
                             selection=self.hybrid_selection, limit=limit)
