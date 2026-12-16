"""Optional focus on named topics in one native retrieval window.

Callers may supply trusted session labels keyed by (project, session). They
are hints only when visible in the source excerpt and requested by the user.
Labels neither index extra text nor grant access. Restrict their source to
the same revision as the book, especially when a session is replaced.

This precision-oriented view is intended for short subject lookups. It may
lose paraphrases, old alternatives and facts outside the first result window.
Use ordinary recall for completeness. No general inference about validity,
contradiction, supersession or factual importance is made.
"""

from __future__ import annotations

import re
import time
from copy import deepcopy

from .precision_recall import _blocks_and_projects
from .text import estimate_tokens, query_terms, terms

VERSION = "topic-coverage-v1"

# Common English framing in requests for personal information. These words
# alone do not identify the subject of a note. They are not global stopwords.
_FRAME_WORDS = (
    "he she they him her them his hers their theirs mine ours us "
    "has have had am being will shall may might must if then than "
    "user users person someone anyone something anything "
    "know tell recall remember show find give use uses using used "
    "prefer prefers preferred preferences preference like likes "
    "usual usually typically generally often always any some all more "
    "there here also want wants need needs"
)
_FRAME = frozenset(_FRAME_WORDS.split())
_PART = re.compile(r"\b(?:and|or)\b|[,;?!，；？！、]", re.IGNORECASE)


def _tokens(value: str) -> set[str]:
    return set(terms(value, query=True)) - _FRAME


def _focus(result: dict, labels: dict, projects: list[str]) -> set[int]:
    """Keep tied winners per project and explicit subject, in native order."""
    parts = [_tokens(part) for part in _PART.split(result["query"])]
    # Reject a framing-only match rather than presenting a generic preference.
    aspects = [part for part in parts if part]
    if not aspects:
        return set()
    topics = []
    for hit, project in zip(result["results"], projects):
        session = hit["source_refs"][0]["session_id"]
        words = _tokens(hit["text"].removeprefix("USER: "))
        values = labels.get((project, session), ())
        if isinstance(values, str):
            raise TypeError("use a sequence of labels, not a bare string")
        hints = [_tokens(label) for label in values]
        topics.append((words, [hint for hint in hints if hint and hint <= words]))

    keep = set()
    for aspect in aspects:
        best = {}
        for i, ((words, hints), project) in enumerate(zip(topics, projects)):
            overlap = words & aspect
            if not overlap:
                continue
            # Public, fixed rule. Count distinct words in complete labels
            # first, then the other matching words. No learned thresholds.
            named = set().union(*(hint for hint in hints if hint <= aspect))
            rank = (len(named), len(overlap))
            if project not in best or rank > best[project][0]:
                best[project] = (rank, {i})
            elif rank == best[project][0]:
                best[project][1].add(i)
        for _, group in best.values():
            keep.update(group)
    return keep


def recall(
    book, query: str, project: str | None = None, *, labels=None, **options
) -> dict:
    """Return a cited subset of a single scoped recall, with unchanged scores.

    A label is a set of normalized non-framing words, in any order. Only
    labels fully represented in both the query aspect and excerpt qualify.
    The policy prefers more distinct qualified words, then greater total
    word overlap. It keeps all ties and selects each explicit conjunction
    or list element independently. Ambiguous shared terms can still produce
    irrelevant hits. A purely inflected or indirect mention may be missed.
    """
    started = time.perf_counter()
    result = deepcopy(book.recall(query, project=project, **options))
    info = result["topic"] = {
        "version": VERSION,
        "original_count": len(result["results"]),
        "removed": [],
        "bypass": None,
    }
    intent = result["temporal"]
    if options.get("semantic") or options.get("budget_tokens") is not None:
        info["bypass"] = "semantic_or_exact_budget"
    elif (
        intent["resolved"] != "relevance"
        or intent.get("current_cues")
        or intent.get("historical_cues")
        or intent.get("preserve_occurrences")
    ):
        info["bypass"] = "temporal_or_occurrence"
    elif not query_terms(result["query"]):
        info["bypass"] = "no_search_terms"
    else:
        blocks, projects = _blocks_and_projects(result)
        keep = _focus(result, {} if labels is None else labels, projects)
        hits = result["results"]
        if len(keep) < len(hits):
            info["removed"] = [
                item["id"] for i, item in enumerate(hits) if i not in keep
            ]
            context = "\n\n".join(block for i, block in enumerate(blocks) if i in keep)
            result["results"] = [item for i, item in enumerate(hits) if i in keep]
            result["context"] = context
            result["context_chars"] = len(context)
            result["estimated_tokens"] = estimate_tokens(context)
            result["truncated"] = True
            result["warnings"].append(
                "Topic selection omitted some native matches. Missing lexical evidence "
                "does not establish that the information is absent."
            )
    result["latency_ms"] = (time.perf_counter() - started) * 1000
    return result
