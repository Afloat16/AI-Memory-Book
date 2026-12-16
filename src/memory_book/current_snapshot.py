"""Experimental extractive snapshot for projects tracking single-valued settings.

Only enable this for archives where later session dates supersede earlier ones.
Timestamps may describe ingestion rather than event time. Retain the original
archive for provenance, multi-value fields and historical or dialogue queries.
No new text, historical deletion, model, or separate index is involved.
A caller can read the same Python API context and source references as usual::

    from memory_book.current_snapshot import recall
    result = recall(book, "Which channel does Relay use?", project="operations")
    print(result["context"])

MemoryBook.recall itself is unchanged.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import re
import time

from .anchored_recall import _words, recall as anchored
from .store import COMPARISON_QUERY, EVENT_QUERY, HISTORICAL_QUERY
from .text import estimate_tokens, terms

# Deliberately narrow templates. The subject and field are exact, including
# qualifiers. Only short, single-line, complete user assertions qualify.
_NAME = r"[\w-]+(?: [\w-]+){0,7}"
_SCALAR = r"[\w-]+(?:\.[\w-]+)*"
_STATEMENT = re.compile(
    rf"(?P<subject>{_NAME}) (?P<field>[\w-]+) (?:is|=) (?P<value>{_SCALAR})\.?")
_BINDING = re.compile(
    rf"(?P<subject>{_NAME}) (?:listens|runs|binds|operates) (?:on|at) "
    rf"(?P<field>[\w-]+) (?P<value>{_SCALAR})\.?")
_VERSION = r"v?\d+(?:\.\d+){1,4}"
_TRANSITION = re.compile(
    rf"({_NAME}) ({_VERSION}) (?:replaced|superseded) ({_VERSION})"
    r"(?: on \d{4}-\d{2}-\d{2})?\.?")
_HISTORY = re.compile(
    r"\b(?:was|were|formerly|used to|change[ds]?|replac\w*|upgrad\w*|"
    r"supersed\w*|timeline|quote|transcript|said|asked|answered)\b", re.I)


def _assertion(hit):
    refs = hit["source_refs"]
    if (hit["truncated"] or len(hit["text"]) > 512
            or len(refs) != 1 or len(refs[0]["message_indices"]) != 1
            or not hit["text"].startswith("USER: ") or "\n" in hit["text"]):
        return ""
    return hit["text"][6:].strip()


def _contains(text, value):
    return re.search(r"(?<![\w.-])" + re.escape(value) + r"(?![\w-]|\.\w)", text) is not None


def _omit(hits, query):
    statements = [_assertion(hit) for hit in hits]
    dates = [datetime.fromisoformat(hit["created_at"]) for hit in hits]
    groups = defaultdict(list)
    removed = {}
    for i, text in enumerate(statements):
        match = _STATEMENT.fullmatch(text) or _BINDING.fullmatch(text)
        if match:
            groups[match["subject"], match["field"]].append(i)

    for group in groups.values():
        latest = max(dates[i] for i in group)
        seen = set()
        for i in group:
            if dates[i] < latest:
                removed[i] = "older_declaration"
            elif statements[i] in seen:
                removed[i] = "repeated_declaration"
            else:
                seen.add(statements[i])

    # Prefer a corroborating standalone statement over a release note that
    # mentions both versions. Keep the note if it is the only support.
    for i, text in enumerate(statements):
        change = _TRANSITION.fullmatch(text)
        if not change:
            continue
        subject, new, old = change.groups()
        if any(j not in removed and dates[j] >= dates[i] and not _TRANSITION.fullmatch(other)
               and _contains(other, subject) and _contains(other, new) and not _contains(other, old)
               for j, other in enumerate(statements)):
            removed[i] = "corroborated_transition"

    # A past answer to the identical prompt is not independent evidence.
    # Prefer user-authored evidence if it covers at least half the query terms.
    requested = set(terms(query, query=True))
    if requested and any(i not in removed and len(requested.intersection(terms(text))) * 2 >= len(requested)
                         for i, text in enumerate(statements)):
        for i, hit in enumerate(hits):
            refs = hit["source_refs"]
            if (not hit["truncated"] and len(refs) == 1 and len(refs[0]["message_indices"]) == 2
                    and hit["text"].startswith(f"USER: {query}\n\nASSISTANT: ")):
                removed[i] = "replayed_answer"
    return removed


def recall(book, query: str, project: str | None = None, **options) -> dict:
    """Apply literal anchors and latest-statement selection inside one result.

    Only complete blocks can be removed. Kept native hits retain order, spans,
    and citations. Diagnostics such as temporal assessment and candidate_count
    still describe the original pool. No guarantee of archive-wide currency.

    Use an explicit project, otherwise this delegates to ordinary recall.
    Explicit temporal="relevance" also delegates. Historical and comparison
    hints suppress the snapshot stage but still use literal name filtering.
    Repeated exchanges can be omitted even when their answer was correct.
    Inspect snapshot_exclusions and warnings to see what was removed.
    """
    if not project or options.get("temporal") == "relevance":
        return book.recall(query, project=project, **options)

    started = time.perf_counter()
    result = anchored(book, query, project=project, **options)
    temporal = result["temporal"]
    hits = result["results"]
    if (options.get("semantic") or options.get("budget_tokens") is not None
            or HISTORICAL_QUERY.search(query) or COMPARISON_QUERY.search(query)
            or EVENT_QUERY.search(query) or _HISTORY.search(query)
            or temporal.get("preserve_occurrences") or temporal.get("historical_cues")
            or temporal["evidence_assessment"]["status"] == "potential_conflict" or len(hits) < 2):
        return result

    removed = _omit(hits, result["query"])
    result["latency_ms"] = (time.perf_counter() - started) * 1000
    if not removed:
        return result
    blocks = [f'[{hit["id"]}] {project} / {hit["source_refs"][0]["session_id"]} | '
              f'{hit["created_at"]}\n{hit["text"]}' for hit in hits]
    if "\n\n".join(blocks) != result["context"]:
        return result
    selected = [i for i in range(len(hits)) if i not in removed]
    # Never satisfy a multi-name request with context that drops a name.
    retained_words = set(_words(" ".join(hits[i]["text"] for i in selected)))
    if not retained_words.issuperset(result["literal_anchor"]["anchors"]):
        return result
    context = "\n\n".join(blocks[i] for i in selected)
    result.update(results=[hits[i] for i in selected], context=context,
                  context_chars=len(context), estimated_tokens=estimate_tokens(context),
                  truncated=True, snapshot_exclusions={hits[i]["id"]: reason
                                                      for i, reason in removed.items()})
    result["warnings"].append(
        "Opt-in snapshot omitted evidence from the returned pool. Session dates may be "
        "write times. Single-value assumptions and dialogue filtering can discard valid evidence.")
    result["latency_ms"] = (time.perf_counter() - started) * 1000
    return result
