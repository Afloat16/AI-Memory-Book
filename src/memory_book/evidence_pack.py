"""Opt-in conversational retrieval with complete source-turn packing.

The ordinary MemoryBook index provides the candidate pages. This module ranks
their original turns and packs complete source spans within the *same* final
character budget. It does not create memories, call a model, infer answers,
or alter default recall/current-state semantics.
"""
from __future__ import annotations

from collections import Counter
import math
import time

from .segmentation import make_turns
from .text import estimate_tokens, identifier_terms, query_terms


VERSION = "complete-turn-v2"


def _spans(values: list[tuple[int, int]]) -> list[tuple[int, int]]:
    result = []
    for start, end in sorted(values):
        if result and start <= result[-1][1] + 2:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def _render(page: dict, selected: list[tuple[int, int]]) -> tuple[str, list[tuple[int, int]]]:
    spans = _spans(selected)
    text = "\n…\n".join(page["content"][a:b] for a, b in spans)
    return text, spans


def _header(page: dict) -> str:
    ref = page["source_refs"][0]
    return f'[{page["id"]}] {ref["project"]} / {ref["session_id"]} | {page["created_at"]}\n'


def _context(pages: dict, selected: dict) -> str:
    return "\n\n".join(_header(pages[pid]) + _render(pages[pid], spans)[0]
                       for pid, spans in selected.items())


def _clip_refs(page: dict, spans: list[tuple[int, int]]) -> list[dict]:
    refs = []
    for a, b in spans:
        for ref in page["source_refs"]:
            start, end = max(a, ref["start"]), min(b, ref["end"])
            if start < end:
                refs.append({**ref, "start": start, "end": end,
                             "turn_start": ref["turn_start"] + start - ref["start"],
                             "turn_end": ref["turn_start"] + end - ref["start"]})
    return refs


def recall(book, query: str, *, project: str, budget_chars: int = 2400,
           limit: int = 5, temporal: str = "relevance", coverage: bool = False,
           use_cache: bool = False, candidate_limit: int = 20,
           page_prior: float = 0.25) -> dict:
    """Return at most ``limit`` cited pages with whole-turn evidence spans.

    This experimental relevance route must be explicitly selected. It is not a
    current-fact resolver. Candidate-local BM25 ranks original turn text, with
    a modest prior from the existing page ranking. A turn split across pages
    is not falsely labeled complete. If no complete turn fits, ordinary recall
    supplies an extractive fallback, including its original provenance.
    """
    started = time.perf_counter()
    if not isinstance(project, str) or not project.strip():
        raise ValueError("complete-turn recall requires an exact project")
    if temporal != "relevance":
        raise ValueError("complete-turn recall supports temporal=relevance only")
    if type(candidate_limit) is not int or not 1 <= candidate_limit <= 50:
        raise ValueError("candidate_limit must be an integer from 1 to 50")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer from 1 to 50")
    if type(budget_chars) is not int or not 0 <= budget_chars <= 100000:
        raise ValueError("budget_chars must be an integer from 0 to 100000")
    if type(page_prior) not in (int, float) or not math.isfinite(page_prior) or not 0 <= page_prior <= 1:
        raise ValueError("page_prior must be a finite number from zero to one")
    if type(coverage) is not bool or type(use_cache) is not bool:
        raise ValueError("coverage and use_cache must be booleans")
    options = dict(project=project, budget_chars=budget_chars, limit=limit,
                   temporal=temporal, coverage=coverage, use_cache=use_cache)
    if not budget_chars:
        return book.recall(query, **options)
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
                        sources[sid] = make_turns(book.get_session(project, sid)["messages"])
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
                                  "terms": Counter(identifier_terms(turn.content, query=True)),
                                  "page_rank": position, "page_score": max(0.0, hit["score"])})
            break
        finally:
            book.db.execute("ROLLBACK")
    if protect_split_anchor:
        # The most relevant page can contain an essential fragment of a long
        # source turn. A short complete but less relevant turn must not erase
        # that anchor merely because it fits the budget. Keep ordinary recall
        # in this case; this guard uses source boundaries, never answer labels.
        result = book.recall(query, **options)
        result["packing"] = {"version": VERSION, "fallback": "top_candidate_has_split_turn",
                             "candidate_limit": candidate_limit}
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result
    terms = set(query_terms(query))
    n = len(units)
    mean_length = sum(sum(unit["terms"].values()) for unit in units) / n if n else 1.0
    mean_length = max(mean_length, 1.0)
    df = Counter(token for unit in units for token in unit["terms"] if token in terms)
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
    for unit in units:
        pid = unit["page_id"]
        if pid not in selected and len(selected) >= limit:
            continue
        trial = {key: list(spans) for key, spans in selected.items()}
        trial.setdefault(pid, []).append(unit["span"])
        if len(_context(pages, trial)) > budget_chars:
            continue
        selected = trial
        selected_scores[pid] = max(selected_scores.get(pid, 0), unit["score"])
    if not selected:
        result = book.recall(query, **options)
        result["packing"] = {"version": VERSION, "fallback": "no_complete_turn_fits",
                             "candidate_limit": candidate_limit}
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result
    results = []
    for pid, selected_spans in selected.items():
        page = pages[pid]
        text, spans = _render(page, selected_spans)
        results.append({"id": pid, "title": page["title"], "text": text,
                        "source_refs": _clip_refs(page, spans), "breadcrumb": page["breadcrumb"],
                        "score": selected_scores[pid], "created_at": page["created_at"],
                        "truncated": len(text) < len(page["content"]),
                        "page_chars": len(page["content"]),
                        "excerpt_spans": [list(span) for span in spans],
                        "lexical_coverage": len(terms & set(query_terms(text))) / len(terms) if terms else 0})
    context = _context(pages, selected)
    result = {**pool, "results": results, "context": context,
              "context_chars": len(context), "estimated_tokens": estimate_tokens(context),
              "budget_chars": budget_chars, "cache_hit": False,
              "truncated": True, "latency_ms": (time.perf_counter() - started) * 1000,
              "packing": {"version": VERSION, "candidate_limit": candidate_limit,
                          "page_prior": page_prior, "complete_turn_candidates": len(units),
                          "selected_turns": sum(len(v) for v in selected.values()),
                          "score_scope": "candidate-local BM25 plus native page-score prior"}}
    return result
