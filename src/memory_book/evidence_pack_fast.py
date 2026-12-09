"""Opt-in execution optimization for the frozen complete-turn-v2 policy.

The public payload keeps v2's policy version and is equal except for latency.
``IMPLEMENTATION_ID`` identifies this implementation in evaluation manifests.
No source read, integrity check, candidate ordering, or snapshot is skipped.
In particular, a split first page must not hide an invalid later source.

The fast path defers pure lexical work until source validation has established
that packing will run, and accounts for trial context lengths without building
every already-selected block again. Customized APIs/helpers and result-cache
requests retain the reference implementation, including its exception order.
"""
from __future__ import annotations

import collections
import json
import math
import sqlite3
import time
from types import FunctionType

from . import evidence_pack as _reference
from . import segmentation as _segmentation
from . import store as _store
from . import text as _text


IMPLEMENTATION_ID = "complete-turn-v2-equivalent-v3"
REFERENCE_SOURCE_SHA256 = "bed65c5356196e980765f6fc5ed3a69bffd05c089a3134bdce1efdde5f6f6fdf"
VERSION = _reference.VERSION

_BOOK_METHODS = {
    name: getattr(_store.MemoryBook, name)
    for name in ("recall", "read", "get_session", "_refs", "_breadcrumb")
}
_REFERENCE_BINDINGS = {
    name: getattr(_reference, name)
    for name in ("recall", "make_turns", "identifier_terms", "query_terms",
                 "estimate_tokens", "Counter", "_spans", "_render", "_header",
                 "_context", "_clip_refs", "VERSION")
}
_TEXT_BINDINGS = {
    name: getattr(_text, name)
    for name in ("identifier_terms", "query_terms", "terms", "_strip_nonspacing_marks",
                 "_native_identifier_aliases_ready", "_NATIVE", "unicodedata",
                 "CAMEL_BOUNDARY", "ASCII_RUNS", "STOP", "ZH_STOP", "ZH_QUESTION",
                 "RUNS", "CJK_RUN", "IDENTIFIER_SEPARATOR", "IDENTIFIER_RUN",
                 "IDENTIFIER_WORD_BOUNDARY", "_NATIVE_ASCII_CERTIFIED",
                 "_NATIVE_IDENTIFIER_CERTIFIED", "_NATIVE_UNICODE_REGEX_CERTIFIED",
                 "_NATIVE_FOLD_CERTIFIED")
}
_SEGMENTATION_BINDINGS = {
    name: getattr(_segmentation, name)
    for name in ("make_turns", "Turn", "_NATIVE", "_native_segmentation_ready")
}
_TURN_METHODS = {name: getattr(_segmentation.Turn, name)
                 for name in ("__new__", "__init__", "__getattribute__")}
_COUNTER_METHODS = {name: getattr(collections.Counter, name)
                    for name in _text._NATIVE_COUNTER_METHOD_NAMES}
_COUNT_ELEMENTS = collections._count_elements
_NATIVE_BINDINGS = tuple(
    (module, name, getattr(module, name, None))
    for module, names in (
        (_text._NATIVE, ("identifier_has_boundary", "identifier_aliases",
                         "terms_ascii", "ascii_tokens", "unicode_tokens",
                         "strip_nonspacing_marks")),
        (_segmentation._NATIVE, ("make_turns", "segmentation_ready")),
    ) if module is not None for name in names
)
_FUNCTION_CODES = tuple(
    (function, function.__code__)
    for bindings in (_BOOK_METHODS, _REFERENCE_BINDINGS, _TEXT_BINDINGS,
                     _SEGMENTATION_BINDINGS, _COUNTER_METHODS)
    for function in bindings.values() if type(function) is FunctionType
)


def _defined_in(function, module, name: str) -> bool:
    return (type(function) is FunctionType
            and function.__module__ == module.__name__
            and function.__globals__ is module.__dict__
            and function.__code__.co_name == name
            and function.__code__.co_filename == module.__file__)


_CERTIFIED = (
    _reference.VERSION == "complete-turn-v2"
    and all(_defined_in(function, _store, name)
            for name, function in _BOOK_METHODS.items())
    and all(_defined_in(getattr(_reference, name), _reference, name)
            for name in ("recall", "_spans", "_render", "_header", "_context", "_clip_refs"))
    and all(_defined_in(getattr(_text, name), _text, name)
            for name in ("identifier_terms", "query_terms", "terms",
                         "_strip_nonspacing_marks", "_native_identifier_aliases_ready"))
    and _reference.identifier_terms is _text.identifier_terms
    and _defined_in(_reference.make_turns, _segmentation, "make_turns")
    and _text.terms is _text._NATIVE_TERMS
    and _reference.Counter is collections.Counter is _text._NATIVE_COUNTER
    and all(_defined_in(getattr(collections.Counter, name), collections, name)
            for name in ("__init__", "update", "__missing__", "__delitem__"))
    and type(_COUNT_ELEMENTS) is type(len)
    and _COUNT_ELEMENTS.__module__ == "_collections"
    and _store.MemoryBook._refs is _store._ORDINARY_REFS
)


def _ordinary_runtime(book) -> bool:
    """Keep dynamic/customized APIs on their original observable call path."""
    if (not _CERTIFIED or type(book) is not _store.MemoryBook
            or _store.MemoryBook.__getattribute__ is not object.__getattribute__):
        return False
    if any(name in book.__dict__ or getattr(_store.MemoryBook, name, None) is not function
           for name, function in _BOOK_METHODS.items()):
        return False
    db = getattr(book, "db", None)
    if (type(db) is not sqlite3.Connection or db.row_factory is not sqlite3.Row
            or db.text_factory is not str or json.loads is not _store._ORDINARY_JSON_LOADS):
        return False
    if any(getattr(module, name, None) is not value
           for module, bindings in ((_reference, _REFERENCE_BINDINGS),
                                    (_text, _TEXT_BINDINGS),
                                    (_segmentation, _SEGMENTATION_BINDINGS))
           for name, value in bindings.items()):
        return False
    if (any(getattr(collections.Counter, name, None) is not value
            for name, value in _COUNTER_METHODS.items())
            or collections._count_elements is not _COUNT_ELEMENTS
            or any(getattr(_segmentation.Turn, name, None) is not value
                   for name, value in _TURN_METHODS.items())
            or _text.unicodedata.normalize is not _text._NATIVE_NORMALIZE
            or _text.unicodedata.category is not _text._NATIVE_CATEGORY
            or any(getattr(module, name, None) is not value
                   for module, name, value in _NATIVE_BINDINGS)
            or any(function.__code__ is not code for function, code in _FUNCTION_CODES)):
        return False
    return True


def _render_length(page: dict, selected: list[tuple[int, int]]) -> int:
    spans = _reference._spans(selected)
    # Use actual slice lengths, including Python's clipping semantics. The
    # Unicode ellipsis separator is three Python characters, not UTF-8 bytes.
    return (sum(len(page["content"][a:b]) for a, b in spans)
            + 3 * max(0, len(spans) - 1))


def recall(book, query: str, *, project: str, budget_chars: int = 2400,
           limit: int = 5, temporal: str = "relevance", coverage: bool = False,
           use_cache: bool = False, candidate_limit: int = 20,
           page_prior: float = 0.25) -> dict:
    """Execute the frozen v2 policy; only measured latency may differ.

    This is an independent, explicit opt-in implementation, not a new ranking
    policy. Ordinary source reads and the fresh native fallback are retained.
    Invalid/custom arguments delegate before changing reference validation.
    """
    started = time.perf_counter()
    options = dict(project=project, budget_chars=budget_chars, limit=limit,
                   temporal=temporal, coverage=coverage, use_cache=use_cache)
    ordinary_arguments = (
        type(query) is str and type(project) is str and bool(project.strip())
        and type(temporal) is str and temporal == "relevance"
        and type(candidate_limit) is int and 1 <= candidate_limit <= 50
        and type(limit) is int and 1 <= limit <= 50
        and type(budget_chars) is int and 0 < budget_chars <= 100000
        and type(page_prior) in (int, float) and math.isfinite(page_prior)
        and 0 <= page_prior <= 1
        and type(coverage) is bool and use_cache is False
    )
    if not ordinary_arguments or not _ordinary_runtime(book):
        return _reference.recall(book, query, **options,
                                 candidate_limit=candidate_limit, page_prior=page_prior)
    candidate_limit = max(limit, candidate_limit)
    pages, units = {}, []
    protect_split_anchor = False
    for attempt in range(3):
        pool = book.recall(query, project=project, budget_chars=100000,
                           limit=candidate_limit, temporal=temporal,
                           coverage=coverage, use_cache=use_cache)
        book.db.execute("BEGIN")
        try:
            if book.revision != pool["revision"]:
                if attempt == 2:
                    raise RuntimeError("memory changed repeatedly while preparing complete source turns")
                continue
            sources = {}
            seen = set()
            for position, hit in enumerate(pool["results"]):
                # Do not reuse pool text in place of read(): revision alone
                # cannot certify the absence of custom SQLite read failures or
                # out-of-band source corruption. Keep every integrity check.
                page = book.read(hit["id"], project=project, limit=100000)
                if page["next_offset"] is not None:
                    if position == 0:
                        protect_split_anchor = True
                    continue
                pages[page["id"]] = page
                for ref in page["source_refs"]:
                    if ref["project"] != project:
                        raise ValueError("source reference crossed the requested project")
                    sid = ref["session_id"]
                    if sid not in sources:
                        sources[sid] = _reference.make_turns(book.get_session(project, sid)["messages"])
                    turn = sources[sid][ref["turn_index"]]
                    if ref["turn_start"] != 0 or ref["turn_end"] != len(turn.content):
                        if position == 0:
                            protect_split_anchor = True
                        continue
                    start, end = ref["start"], ref["end"]
                    if page["content"][start:end] != turn.content:
                        raise ValueError("candidate span does not match the retained source turn")
                    identity = (sid, turn.index)
                    if identity in seen:
                        continue
                    seen.add(identity)
                    units.append({"id": identity, "page_id": page["id"],
                                  "span": (start, end), "text": turn.content,
                                  "page_rank": position, "page_score": max(0.0, hit["score"])})
            break
        finally:
            book.db.execute("ROLLBACK")
    if protect_split_anchor:
        result = book.recall(query, **options)
        result["packing"] = {"version": VERSION, "fallback": "top_candidate_has_split_turn",
                             "candidate_limit": candidate_limit}
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result
    # Preserve the original unit/token order. No TF work is needed when the
    # policy has selected a native fallback, but all source checks above ran.
    for unit in units:
        unit["terms"] = _reference.Counter(_reference.identifier_terms(unit["text"], query=True))
    terms = set(_reference.query_terms(query))
    n = len(units)
    mean_length = sum(sum(unit["terms"].values()) for unit in units) / n if n else 1.0
    mean_length = max(mean_length, 1.0)
    df = _reference.Counter(token for unit in units for token in unit["terms"] if token in terms)
    idf = {token: math.log(1 + (n - count + .5) / (count + .5)) for token, count in df.items()}
    for unit in units:
        length = sum(unit["terms"].values())
        unit["lexical_score"] = sum(
            idf[token] * unit["terms"][token] * 2.2 /
            (unit["terms"][token] + 1.2 * (.25 + .75 * length / mean_length))
            for token in terms & unit["terms"].keys())
    maximum = max((unit["lexical_score"] for unit in units), default=1.0) or 1.0
    page_max = max((unit["page_score"] for unit in units), default=1.0) or 1.0
    for unit in units:
        unit["score"] = unit["lexical_score"] / maximum + page_prior * unit["page_score"] / page_max
    units.sort(key=lambda unit: (-unit["score"], unit["page_rank"], unit["id"]))
    selected = {}
    selected_scores = {}
    block_lengths = {}
    context_chars = 0
    for unit in units:
        pid = unit["page_id"]
        new_page = pid not in selected
        if new_page and len(selected) >= limit:
            continue
        trial_spans = [*selected.get(pid, ()), unit["span"]]
        block_chars = len(_reference._header(pages[pid])) + _render_length(pages[pid], trial_spans)
        trial_chars = (context_chars - block_lengths.get(pid, 0) + block_chars
                       + (2 if new_page and selected else 0))
        if trial_chars > budget_chars:
            continue
        selected[pid] = trial_spans
        selected_scores[pid] = max(selected_scores.get(pid, 0), unit["score"])
        block_lengths[pid] = block_chars
        context_chars = trial_chars
    if not selected:
        result = book.recall(query, **options)
        result["packing"] = {"version": VERSION, "fallback": "no_complete_turn_fits",
                             "candidate_limit": candidate_limit}
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result
    results = []
    for pid, selected_spans in selected.items():
        page = pages[pid]
        text, spans = _reference._render(page, selected_spans)
        results.append({"id": pid, "title": page["title"], "text": text,
                        "source_refs": _reference._clip_refs(page, spans), "breadcrumb": page["breadcrumb"],
                        "score": selected_scores[pid], "created_at": page["created_at"],
                        "truncated": len(text) < len(page["content"]),
                        "page_chars": len(page["content"]),
                        "excerpt_spans": [list(span) for span in spans],
                        "lexical_coverage": len(terms & set(_reference.query_terms(text))) / len(terms) if terms else 0})
    context = _reference._context(pages, selected)
    return {**pool, "results": results, "context": context,
            "context_chars": len(context), "estimated_tokens": _reference.estimate_tokens(context),
            "budget_chars": budget_chars, "cache_hit": False,
            "truncated": True, "latency_ms": (time.perf_counter() - started) * 1000,
            "packing": {"version": VERSION, "candidate_limit": candidate_limit,
                        "page_prior": page_prior, "complete_turn_candidates": len(units),
                        "selected_turns": sum(len(v) for v in selected.values()),
                        "score_scope": "candidate-local BM25 plus native page-score prior"}}
