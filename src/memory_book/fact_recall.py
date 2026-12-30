"""Opt-in retrieval for a scoped, single-valued register of short user notes.

One bounded current_snapshot search precedes selection. Keep complete cited
blocks, even at small output limits. Session dates must express update order.
This policy cannot infer authority, resolve aliases or inspect every revision.
Use ordinary recall for conversations, open-ended prose and multivalued fields.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import re
import time
import unicodedata

from .anchored_recall import _WORD, _words
from .current_snapshot import _HISTORY, _assertion, recall as snapshot
from .selective_recall import _blocks_and_projects
from .store import (
    COMPARISON_QUERY,
    EVENT_QUERY,
    HISTORICAL_QUERY,
    NEGATED_CURRENT_QUERY,
    _integer,
    _string,
)
from .text import STOP, estimate_tokens, query_terms

# A narrow assignment grammar, with key qualifiers intact. No inference
# from prefixes in page titles, task names, session IDs or other metadata.
_PART = r"[\w-]+(?:[./@+][\w-]+)*"
_PHRASE = rf"{_PART}(?: {_PART}){{0,7}}"
_DECLARATION = re.compile(
    rf"(?P<key>{_PHRASE})(?: (?:is (?:now )?|changed to |updated to )|"
    rf" *[=:：] *|(?:改为|更新为|设置为))(?P<value>{_PHRASE}%?)[.。]?"
)
# A complete relocation can update a location label. An arbitrary motion
# ("the crane moved ...") need not supersede an earlier state.
_MOVE = re.compile(
    rf"(?P<key>{_PHRASE} (?:address|location|venue|office|site|studio|desk|branch)) "
    rf"(?:has )?(?:moved|relocated)(?: (?:across|along|down|through) {_PART}(?: {_PART}){{0,3}})?"
    rf" to (?P<value>{_PHRASE})[.]?"
)
# Match the same actor, action and object only. A universal withdrawal
# can supersede a narrower earlier grant, never the reverse.
_ACTION = r"(?:accept|receive|deliver|process|sell|support|handle|approve|issue)"
_GRANT = re.compile(
    rf"(?P<actor>{_PHRASE}) can (?P<verb>{_ACTION}) (?P<object>{_PHRASE}?)"
    r"(?: on (?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)s?)?[.]?"
)
_WITHDRAWAL = re.compile(
    rf"(?P<actor>{_PHRASE}) no longer (?P<verb>{_ACTION})(?:s|es) any (?P<object>{_PHRASE})[.]?"
)
_UNSAFE = re.compile(
    r"\b(?:if|when|unless|might|could|can|must|should|would|planned|"
    r"perhaps|probably|possibly|maybe|not|never|no|except|without|and|or|but|"
    r"formerly|previously|before|after|until|was|were|from|instead|to|"
    r"proposed|considering|suggested|draft|old|previous|reported|said|"
    r"pending|tentative|unknown|undecided|unconfirmed|expected|likely|"
    r"next|tomorrow|yesterday)\b|如果|假如|计划|预计|可能|考虑|建议|不|未|曾经|之前|原先|或者|明天",
    re.IGNORECASE,
)
_MODAL = re.compile(r"\b(?:may|will)\b", re.IGNORECASE)
_QUOTED = re.compile(r'"([^"\n]{1,160})"|“([^”\n]{1,160})”|`([^`\n]{1,160})`')
_IDENTIFIER = re.compile(r"(?<![\w.-])[^\W\d_][^\W_]*(?:[_.-][^\W_]+)+(?![\w-]|\.\w)")


def _declaration(hit: dict) -> tuple[str, str] | None:
    # Skip continuations, conversations and partial excerpts.
    statement = _assertion(hit)
    if not statement or hit["source_refs"][0]["turn_start"]:
        return None
    statement = " ".join(statement.split())
    match = _DECLARATION.fullmatch(statement)
    if not match and (" moved " in statement or " relocated " in statement):
        if not re.search(r"\b(?:might|may|possibly|could|unless|if|will|not|never|pending|temporary|temporarily|until|except|only|when|planned)\b", statement, re.I):
            match = _MOVE.fullmatch(statement)
    if not match or any(_UNSAFE.search(part) or (_MODAL.search(part) and not part.istitle())
                        for part in match.groups()):
        return None
    return match["key"], match["value"]


def _normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def _literals(query: str) -> list[str]:
    """Quoted text, dotted/compound identifiers and adjacent title-case names."""
    query = _normalized(query)
    names = [next(v for v in match.groups() if v) for match in _QUOTED.finditer(query)]
    names.extend(m.group() for m in _IDENTIFIER.finditer(query))
    parts = []
    end = 0
    for word in _WORD.finditer(query):
        token = word.group()
        title = token.istitle() and len(token) > 1 and token.casefold() not in STOP
        if not title or query[end:word.start()] != " ":
            if len(parts) > 1:
                names.append(" ".join(parts))
            parts = []
        if title:
            parts.append(token)
        end = word.end()
    if len(parts) > 1:
        names.append(" ".join(parts))
    return list(dict.fromkeys(name.casefold() for name in names))


def _matches(text, patterns):
    body = _normalized(text).casefold()
    return {name for name, pattern in patterns.items() if pattern.search(body)}


def _withdrawn_grants(hits, removed, conflicts):
    grants, withdrawals = defaultdict(list), defaultdict(list)
    for i, hit in enumerate(hits):
        text = _assertion(hit)
        if not text or hit["source_refs"][0]["turn_start"]:
            continue
        negative = " no longer " in text
        if not negative and " can " not in text:
            continue
        match = (_WITHDRAWAL if negative else _GRANT).fullmatch(text)
        if not match or any(_UNSAFE.search(v) or _MODAL.search(v) for v in match.groups()):
            continue
        if re.search(r"\b(?:only|when|if|temporarily|until|except|during|on|at|in|for|but|with|under|where)\b",
                     match["object"], re.I):
            continue
        group = withdrawals if negative else grants
        group[match.groups()].append((datetime.fromisoformat(hit["created_at"]), i))
    for key in grants:
        if key not in withdrawals:
            continue
        latest = max(date for date, _ in withdrawals[key])
        tied = {i for date, i in grants[key] if date == latest}
        if tied:
            conflicts.append(tied | {i for date, i in withdrawals[key] if date == latest})
        for date, i in grants[key]:
            if date < latest:
                removed[i] = "withdrawn_grant"


def _select(hits, query, names, removed):
    """Drop older unambiguous bindings before applying the output budget."""
    declarations = defaultdict(list)
    for i, hit in enumerate(hits):
        pair = _declaration(hit)
        if pair:
            key, value = pair
            declarations[key].append((datetime.fromisoformat(hit["created_at"]), i, value))

    bindings, preferred, conflicts = set(), set(), []
    if any(" no longer " in hit["text"] for hit in hits):
        _withdrawn_grants(hits, removed, conflicts)
    requested = set(query_terms(query))
    for key, rows in declarations.items():
        latest = max(date for date, _, _ in rows)
        winners = {}
        for date, i, value in rows:
            if date < latest:
                removed[i] = "older_binding"
            elif value in winners:
                removed[i] = "duplicate_binding"
            else:
                winners[value] = i
        bindings.update(winners.values())
        if len(winners) > 1:
            conflicts.append(set(winners.values()))
        if requested and set(query_terms(key)) == requested:
            preferred.update(winners.values())

    patterns = {
        name: re.compile(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-]|\.\w)")
        for name in names
    }
    matches = [_matches(hit["text"], patterns) for hit in hits] if names else []
    # A reference in prose may merely link an identifier to a different
    # spelling. Require the literal somewhere, but narrow to matching blocks
    # only when an independent binding actually uses that name as its key.
    if len(names) == 1 and any(_matches(key, patterns) for key in declarations):
        for i, found in enumerate(matches):
            if not found:
                removed.setdefault(i, "different_name")
    selected = [i for i in range(len(hits)) if i not in removed]
    # Rank exact keys only against other bindings. Never leapfrog an
    # unparsed update (for example, a revocation in ordinary prose).
    if preferred and all(i in bindings for i in selected):
        selected.sort(key=lambda i: i not in preferred)
    return selected, matches, conflicts


def recall(book, query: str, project: str | None = None, **options) -> dict:
    """Prefer literal names and recent bindings inside one authorized project.

    The native pool has at least 16 slots and a 9,600-character allowance.
    Only retained blocks count against the caller's original limit and budget.
    A tied conflict or multi-name request that would be only partly represented
    produces an empty context. Diagnostics describe the bounded input pool.
    No additional source reads or synthesis occur after the one search.
    """
    started = time.perf_counter()
    query = _string(query, "query", maximum=8000, required=False)
    budget = _integer(options.get("budget_chars", 2400), "budget_chars", 0, 100_000)
    limit = _integer(options.get("limit", 5), "limit", 1, 50)
    if (not project or not budget or options.get("semantic")
            or options.get("budget_tokens") is not None
            or options.get("temporal") == "relevance" or options.get("strategy") == "flat"
            or EVENT_QUERY.search(query) or HISTORICAL_QUERY.search(query)
            or COMPARISON_QUERY.search(query) or NEGATED_CURRENT_QUERY.search(query)):
        return book.recall(query, project=project, **options)
    if _HISTORY.search(query):
        return snapshot(book, query, project=project, **options)

    names = _literals(query)
    if len(names) > 16:
        return snapshot(book, query, project=project, **options)
    pool_limit, pool_chars = max(16, limit), max(9600, budget)
    result = snapshot(book, query, project=project,
                      **{**options, "limit": pool_limit, "budget_chars": pool_chars})
    hits = result["results"]
    blocks, projects = _blocks_and_projects(result)
    if any(p != project for p in projects):
        raise ValueError("inconsistent project in fact evidence")
    removed = {}
    selected, matches, conflicts = _select(hits, query, names, removed)
    kept = []
    size = 0
    full = False
    for i in selected:
        extra = len(blocks[i]) + (2 if kept else 0)
        if len(kept) == limit:
            removed[i] = "limit"
        elif full or size + extra > budget:
            # Never skip a large qualifying note to surface a lower-ranked,
            # potentially stale claim just because that one is shorter.
            full = True
            removed[i] = "budget"
        else:
            kept.append(i)
            size += extra

    # Carry native conflict guards through the second selection, including
    # conflicts with syntax outside the additional assignment grammar.
    status = "selected" if kept else "empty"
    kept_ids = {hits[i]["id"] for i in kept}
    groups = [{hits[i]["id"] for i in group} for group in conflicts]
    groups.extend(set(entry["page_ids"]) for entry in
                  result["temporal"]["evidence_assessment"]["conflicts"])
    if any(group & kept_ids and not group <= kept_ids for group in groups):
        status = "partial_conflict"
    elif result["literal_anchor"]["missing"]:
        status = "missing_anchor"
    elif names and not set(names).issubset(set().union(*(matches[i] for i in kept))):
        status = "missing_literal"
    elif kept:
        words = result["literal_anchor"]["anchors"]
        if words and not set(words).issubset(_words(" ".join(hits[i]["text"] for i in kept))):
            status = "missing_anchor"
    if status != "selected":
        removed.update({i: status for i in kept})
        kept = []

    context = "\n\n".join(blocks[i] for i in kept)
    result.update(
        results=[hits[i] for i in kept], context=context, context_chars=len(context),
        budget_chars=budget, estimated_tokens=estimate_tokens(context),
        truncated=bool(removed) or result["truncated"],
        fact_selection={
            "status": status, "pool_limit": pool_limit, "pool_chars": pool_chars,
            "literals": names, "snapshot_count": len(hits),
            "removed": {hits[i]["id"]: reason for i, reason in removed.items()},
            "tied_bindings": [[hits[i]["id"] for i in sorted(group)] for group in conflicts],
        },
    )
    if conflicts:
        result["warnings"].append("Distinct bindings share the latest session date. Inspect the sources.")
    result["warnings"].append(
        "Opt-in fact selection assumes single-valued notes in session date order. "
        "Names, related evidence and revisions can be missed in a bounded search."
    )
    result["latency_ms"] = (time.perf_counter() - started) * 1000
    return result
