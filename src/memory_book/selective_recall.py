"""Explicit, experimental selection of already-returned source evidence.

Two fixed policies share one ordinary ``MemoryBook.recall`` call. The aspect
frontier keeps a snippet if its visible query-token coverage is maximal in at
least one explicit query aspect, within its project. This prevents a broad
multi-aspect note from automatically suppressing a complete single-aspect
note. Equal coverage, incomparable coverage and literal-empty Porter matches
survive. Explicit conjunctions and punctuation are lexical separators, not a
general question parser; no implicit aspect or pronoun is inferred.

The guarded variant additionally retains an otherwise removed snippet when
it contains a numerical spelling absent from the query and the retained
same-project snippets, or explicit negation/withdrawal language. This guard
is intentionally conservative and can keep irrelevant numbers and denials.
It preserves visible spellings, not their meanings or authority. A fact
expressed only in ordinary words can still be lost. The policy does not
resolve truth, contradictions, supersession or missing-evidence questions.

Both policies are opt-in: native defaults and lexical-frontier-v1 are
unchanged. There is no score threshold, fitted weight, candidate overfetch,
benchmark-specific text or metadata interpretation. Temporal, semantic and
occurrence requests retain native behavior. The returned records, references,
scores and order are an unmodified subset of one native snapshot.
"""

from __future__ import annotations

from copy import deepcopy
import re
import time
import unicodedata

from .text import estimate_tokens, identifier_terms, query_terms


VERSION = "aspect-selection-v1"
POLICIES = ("aspect_frontier", "guarded_aspect_frontier")
DEFAULT_POLICY = "guarded_aspect_frontier"

# These grammatical operators and literal forms are fixed language rules.
# They are not mined from benchmark questions, names or expected answers.
_ASPECT_SEPARATOR = re.compile(
    r"\b(?:and|or|also)\b|[;&；]|(?<!\d)[,，](?!\d)|以及|并且|同时|(?<=\s)[和与](?=\s)",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"(?<![\w.])[+-]?\d+(?:[.,]\d+)*(?:%|‰)?(?![\w.])")
_NEGATION = re.compile(
    r"\b(?:no|not|never|neither|without|except|unless|cannot|can't|don't|doesn't|"
    r"isn't|aren't|wasn't|weren't|mustn't|forbidden|prohibited|revoked|withdrawn|"
    r"cancelled|canceled|obsolete|invalid)\b|不得|禁止|不能|不再|无需|取消|撤销|作废|失效",
    re.IGNORECASE,
)


def _aspects(query: str, terms: list[str]) -> list[frozenset[str]]:
    """Partition explicit aspects without losing the native query features."""
    allowed = set(terms)
    aspects = []
    for part in _ASPECT_SEPARATOR.split(unicodedata.normalize("NFKC", query)):
        tokens = frozenset(allowed.intersection(query_terms(part)))
        if tokens and tokens not in aspects:
            aspects.append(tokens)
    covered = set().union(*aspects) if aspects else set()
    remainder = frozenset(allowed - covered)
    if remainder:
        aspects.append(remainder)
    return aspects


def _numbers(text: str) -> frozenset[str]:
    return frozenset(_NUMBER.findall(unicodedata.normalize("NFKC", text)))


def _blocks_and_projects(native: dict) -> tuple[list[str], list[str]]:
    blocks, projects = [], []
    for hit in native["results"]:
        refs = hit["source_refs"]
        if not refs:
            raise ValueError("selective recall requires cited native evidence")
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
           semantic: bool = False, temporal: str = "auto",
           policy: str = DEFAULT_POLICY) -> dict:
    """Return an ordered native subset plus an explicit selection diagnostic.

    ``policy`` is the only additional option. Native validation, scope, limit,
    budget, candidate generation and ranking are delegated without changes.
    The query-token union is preserved within each project; fact completeness
    is not guaranteed. A nonempty native result remains nonempty, so this is
    not calibrated abstention. No database reads follow the native call.
    """
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}")
    started = time.perf_counter()
    native = book.recall(
        query, project=project, chapter=chapter, session=session,
        budget_chars=budget_chars, limit=limit, strategy=strategy,
        use_cache=use_cache, coverage=coverage, budget_tokens=budget_tokens,
        tokenizer=tokenizer, semantic=semantic, temporal=temporal)
    result = deepcopy(native)
    qt = query_terms(native["query"])
    aspects = _aspects(native["query"], qt)
    diagnostic = {
        "version": VERSION,
        "policy": policy,
        "scope": "returned_source_snippets_within_each_project",
        "query_terms": qt,
        "query_aspects": [[term for term in qt if term in aspect] for aspect in aspects],
        "native_result_count": len(native["results"]),
        "retained_result_count": len(native["results"]),
        "removed": [],
        "protected": [],
        "protected_without_literal_matches": [],
        "query_term_union_preserved": True,
        "fact_validity": "not_resolved",
        "abstention": "not_calibrated",
        "fallback": None,
    }
    result["selective"] = diagnostic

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
    aspect_signatures = [[signature.intersection(aspect) for aspect in aspects]
                         for signature in signatures]
    diagnostic["protected_without_literal_matches"] = [
        hit["id"] for hit, signature in zip(native["results"], signatures)
        if not signature]

    # A result survives whenever at least one of its nonempty aspect signatures
    # is maximal. Distinct witnesses may dominate a discarded result in distinct
    # aspects. Every witness chain reaches a retained maximal element.
    kept = []
    for i, signature in enumerate(signatures):
        if not signature or any(
                observed and not any(projects[i] == projects[j] and observed < other[k]
                                     for j, other in enumerate(aspect_signatures))
                for k, observed in enumerate(aspect_signatures[i])):
            kept.append(i)

    if policy == "guarded_aspect_frontier":
        query_numbers = _numbers(native["query"])
        numbers = [_numbers(hit["text"]) for hit in native["results"]]
        retained_numbers: dict[str, set[str]] = {}
        for i in kept:
            retained_numbers.setdefault(projects[i], set()).update(numbers[i])
        frontier = set(kept)
        for i, hit in enumerate(native["results"]):
            if i in frontier:
                continue
            new_values = numbers[i] - query_numbers - retained_numbers.get(projects[i], set())
            negation = bool(_NEGATION.search(unicodedata.normalize("NFKC", hit["text"])))
            if new_values or negation:
                kept.append(i)
                diagnostic["protected"].append({
                    "id": hit["id"],
                    "numerical_spellings_absent_from_frontier": sorted(new_values),
                    "explicit_negation_or_withdrawal": negation,
                })
        kept.sort()

    if len(kept) == len(signatures):
        return finish()
    context = "\n\n".join(blocks[i] for i in kept)
    context_tokens = None
    if budget_tokens is not None:
        from .token_budget import TokenCounter
        context_tokens = TokenCounter(tokenizer).count(context)
        if context_tokens > budget_tokens:
            diagnostic["fallback"] = "exact_token_budget_guard"
            return finish()

    retained = set(kept)
    for i, signature in enumerate(signatures):
        if i in retained:
            continue
        witnesses = []
        for k, observed in enumerate(aspect_signatures[i]):
            if observed:
                witnesses.append({
                    "aspect": k,
                    "covered_query_terms": [term for term in qt if term in observed],
                    "covered_by_retained_pages": [native["results"][j]["id"] for j in kept
                        if projects[i] == projects[j] and observed < aspect_signatures[j][k]],
                })
        diagnostic["removed"].append({"id": native["results"][i]["id"],
                                      "aspect_witnesses": witnesses})
    diagnostic["retained_result_count"] = len(kept)
    result["results"] = [result["results"][i] for i in kept]
    result["context"] = context
    result["context_chars"] = len(context)
    result["estimated_tokens"] = estimate_tokens(context)
    if context_tokens is not None:
        result["context_tokens"] = context_tokens
    result["truncated"] = True
    result["warnings"].append(
        "Opt-in aspect selection removed lexical subsets. Numerical and negation "
        "guards, when enabled, preserve visible forms only; fact completeness, "
        "truth, supersession and calibrated abstention remain unresolved.")
    return finish()
