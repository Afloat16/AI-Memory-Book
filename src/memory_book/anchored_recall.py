"""Opt-in literal-name evidence filtering over one native recall snapshot.

This precision-oriented policy is for requests that explicitly name a subject.
It cannot establish that a named entity is absent from the archive, resolve
aliases, or infer the user's intended entity. Ordinary recall is unchanged.
"""
from __future__ import annotations

import re
import time
import unicodedata

from .text import STOP, estimate_tokens

_WORD = re.compile(r"[^\W\d_]+(?:[\w-]*[^\W_])?", re.UNICODE)


def _words(text: str) -> list[str]:
    return [m.group().casefold() for m in _WORD.finditer(
        unicodedata.normalize("NFKC", text))]


def anchors(query: str) -> tuple[str, ...]:
    """Extract obvious case-marked names; do not guess at sentence-initial words.

    Consecutive title-case words are treated as separate necessary literal
    words (not as a recognized named entity or a phrase). Initial acronyms
    and camel-case identifiers can be anchors. Stopwords never are.
    """
    normalized = unicodedata.normalize("NFKC", query)
    matches = list(_WORD.finditer(normalized))
    result = []
    for i, m in enumerate(matches):
        token = m.group()
        folded = token.casefold()
        if folded in STOP or len(token) < 2:
            continue
        # Initial capital alone is ambiguous; interior capitals are stronger.
        distinctive = any(c.isupper() for c in token[1:])
        title = token[0].isupper() and any(c.islower() for c in token[1:])
        if distinctive or (title and i > 0):
            result.append(folded)
    return tuple(dict.fromkeys(result))


def recall(book, query: str, project: str | None = None, **options) -> dict:
    """Keep source excerpts carrying the named subject, or abstain conservatively.

    This is a bounded lexical policy, not an answer generator. Semantic,
    exact-token and occurrence-preserving requests bypass the filter. When
    several name words occur, keep the native multi-source context if the
    union covers all of them. For a single name word, retain only excerpts
    containing that word. Never inspect labels, IDs, titles or other metadata.
    """
    started = time.perf_counter()
    result = book.recall(query, project=project, **options)
    required = anchors(result["query"])
    diagnostic = {
        "policy": "literal-anchor-v1", "anchors": list(required),
        "scope": "returned_native_excerpts", "missing": [], "removed": [],
        "status": "unchanged",
    }
    result["literal_anchor"] = diagnostic
    if options.get("semantic") or options.get("budget_tokens") is not None or result["temporal"].get("preserve_occurrences"):
        diagnostic["status"] = "bypass"
        return result
    if not required:
        diagnostic["status"] = "no_case_marked_anchor"
        return result
    hits = result["results"]
    observed = [set(_words(hit["text"])) for hit in hits]
    missing = [word for word in required if not any(word in seen for seen in observed)]
    diagnostic["missing"] = missing
    if missing:
        kept = []
        diagnostic["status"] = "missing_literal_anchor"
    elif len(required) == 1:
        kept = [i for i, seen in enumerate(observed) if required[0] in seen]
        diagnostic["status"] = "literal_anchor_present"
    else:
        kept = list(range(len(hits)))
        diagnostic["status"] = "all_literal_anchors_present"
    if len(kept) != len(hits):
        # Preserve exactly the existing native rendering and source refs.
        blocks = [f'[{hit["id"]}] {hit["source_refs"][0]["project"]} / '
                  f'{hit["source_refs"][0]["session_id"]} | {hit["created_at"]}\n'
                  + hit["text"] for hit in hits]
        if "\n\n".join(blocks) != result["context"]:
            diagnostic["status"] = "unsupported_native_rendering"
            return result
        index = set(kept)
        diagnostic["removed"] = [hit["id"] for i, hit in enumerate(hits) if i not in index]
        context = "\n\n".join(blocks[i] for i in kept)
        result.update(results=[hits[i] for i in kept], context=context,
                      context_chars=len(context), estimated_tokens=estimate_tokens(context),
                      truncated=True)
        result["warnings"].append(
            "Opt-in literal name filter excluded returned excerpts. Missing "
            "literal matches are not proof of absence, and aliases, paraphrases "
            "or indirect evidence can be lost.")
    result["latency_ms"] = (time.perf_counter() - started) * 1000
    return result
