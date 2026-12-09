"""Opt-in, parameter-free lexical selection over ordinary recall results.

``recall(book, ...)`` accepts the ordinary ``MemoryBook.recall`` arguments.
The store performs candidate generation, ranking, scope filtering, source
selection and budgeting once, with exactly those arguments. This module then
keeps the lexical coverage frontier of the *returned source snippets* within
each project. A nonempty query-term set strictly contained in another snippet's
set is removed. Equal and incomparable sets survive in their original order.

This is a selective lexical heuristic, not a relevance or truth certificate.
It can discard a useful, more specific fact when a longer record happens to
contain more query words. It cannot recover facts outside the native result
prefix, resolve contradictions, infer supersession or classify record types.
The stored schema has no general typed validity/supersession contract.

Rules are fixed independently of any external benchmark: there are no score
thresholds, selected answer IDs, case rules, query expansions or fitted weights.
No source text is rewritten. Empty literal-match sets are protected because a
native Porter match can be useful without sharing an exact token. Semantic,
current-state, historical and occurrence requests retain ordinary behavior.
No database access occurs after the single native recall: its snapshot and
revision continue to describe all retained evidence.
"""

from __future__ import annotations

from copy import deepcopy
import time

from .text import estimate_tokens, identifier_terms, query_terms


VERSION = "lexical-frontier-v1"


def _blocks_and_projects(native: dict) -> tuple[list[str], list[str]]:
    """Authenticate block boundaries against the native result contract.

    Rebuilding known headers and comparing the entire context avoids splitting
    on source text that happens to contain citation-looking strings. IDs are
    used only for source addressing and project isolation, never lexical rank.
    """
    blocks, projects = [], []
    for hit in native["results"]:
        refs = hit["source_refs"]
        if not refs:
            raise ValueError("precision recall requires cited native evidence")
        project, session = refs[0]["project"], refs[0]["session_id"]
        if (not isinstance(project, str) or not isinstance(session, str)
                or any(ref["project"] != project or ref["session_id"] != session
                       for ref in refs)):
            raise ValueError("native snippet has inconsistent source identity")
        blocks.append(
            f'[{hit["id"]}] {project} / {session} | {hit["created_at"]}\n'
            + hit["text"])
        projects.append(project)
    if "\n\n".join(blocks) != native["context"]:
        raise ValueError("native context does not match its cited snippets")
    return blocks, projects


def recall(book, query: str, project: str | None = None,
           chapter: str | None = None, session: str | None = None, *,
           budget_chars: int = 2400, limit: int = 5, strategy: str = "book",
           use_cache: bool = True, coverage: bool = False,
           budget_tokens: int | None = None, tokenizer: str = "cl100k_base",
           semantic: bool = False, temporal: str = "auto") -> dict:
    """Select an ordered subset of ordinary, already-budgeted source snippets.

    All arguments and their validation are delegated to ``book.recall``.
    Source text, scores, coordinates, scope and candidate-count semantics are
    unchanged. There is no candidate overfetch, backfill or new ranking. The
    ``precision`` diagnostic exposes the fixed rule, removed page identities,
    literal coverage, protected Porter-only possibilities and any passthrough.

    Filtering preserves the union of observed query tokens within each project,
    not the union of facts or the correctness of an answer. ``truncated`` is
    true when evidence was deliberately removed. A token budget uses the same
    selected exact tokenizer to recount the final joined context; if joining
    would exceed that budget, the original valid native result is returned.
    Native cache entries are never modified by this module.
    """
    started = time.perf_counter()
    native = book.recall(
        query, project=project, chapter=chapter, session=session,
        budget_chars=budget_chars, limit=limit, strategy=strategy,
        use_cache=use_cache, coverage=coverage, budget_tokens=budget_tokens,
        tokenizer=tokenizer, semantic=semantic, temporal=temporal)
    result = deepcopy(native)
    qt = query_terms(native["query"])
    diagnostic = {
        "version": VERSION,
        "scope": "returned_source_snippets_within_each_project",
        "rule": "remove_nonempty_strict_subsets_of_query_term_coverage",
        "query_terms": qt,
        "native_result_count": len(native["results"]),
        "retained_result_count": len(native["results"]),
        "removed": [],
        "protected_without_literal_matches": [],
        "query_term_union_preserved": True,
        "fact_validity": "not_resolved",
        "fallback": None,
    }
    result["precision"] = diagnostic

    def finish() -> dict:
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result

    intent = native["temporal"]
    if semantic:
        diagnostic["fallback"] = "semantic_request"
        return finish()
    if (intent["resolved"] != "relevance" or intent.get("current_cues")
            or intent.get("historical_cues") or intent.get("preserve_occurrences")):
        diagnostic["fallback"] = "temporal_or_occurrence_request"
        return finish()
    if not qt or len(native["results"]) < 2:
        diagnostic["fallback"] = "no_comparable_literal_evidence"
        return finish()

    blocks, projects = _blocks_and_projects(native)
    qset = set(qt)
    signatures = [qset.intersection(identifier_terms(hit["text"], query=True))
                  for hit in native["results"]]
    diagnostic["protected_without_literal_matches"] = [
        hit["id"] for hit, signature in zip(native["results"], signatures)
        if not signature]
    kept = [i for i, signature in enumerate(signatures)
            if not signature or not any(
                projects[i] == projects[j] and signature < other
                for j, other in enumerate(signatures))]
    if len(kept) == len(signatures):
        return finish()

    context = "\n\n".join(blocks[i] for i in kept)
    context_tokens = None
    if budget_tokens is not None:
        # Deleting blocks is character-monotonic, but tokenization at the new
        # joins need not be monotonic. Keep the native cap a hard guarantee.
        from .token_budget import TokenCounter
        context_tokens = TokenCounter(tokenizer).count(context)
        if context_tokens > budget_tokens:
            diagnostic["fallback"] = "exact_token_budget_guard"
            return finish()

    retained = set(kept)
    for i, signature in enumerate(signatures):
        if i in retained:
            continue
        dominators = [native["results"][j]["id"] for j in kept
                      if projects[i] == projects[j] and signature < signatures[j]]
        diagnostic["removed"].append({
            "id": native["results"][i]["id"],
            "covered_query_terms": [term for term in qt if term in signature],
            "covered_by_retained_pages": dominators,
        })
    diagnostic["retained_result_count"] = len(kept)
    result["results"] = [result["results"][i] for i in kept]
    result["context"] = context
    result["context_chars"] = len(context)
    result["estimated_tokens"] = estimate_tokens(context)
    if context_tokens is not None:
        result["context_tokens"] = context_tokens
    result["truncated"] = True
    result["warnings"].append(
        "Opt-in lexical selection removed snippets with strictly contained "
        "visible query-term coverage. Fact completeness, validity and "
        "supersession are not resolved.")
    return finish()
