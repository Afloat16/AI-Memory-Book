"""Source-only preservation of v2 query-cue occurrence intervals.

This post-diagnostic development mechanism wraps the two already frozen
allocation policies. It does not change their parameters or v2 itself.
Only original text, question text, source spans and caller limits enter it.
"""
from __future__ import annotations

from collections import Counter
import importlib.util
from pathlib import Path
import re

from benchmarks import amb_sections_v2_provider as previous

_SPEC = importlib.util.spec_from_file_location(
    "coverage_guard_prior_allocation",
    Path(__file__).resolve().parent.parent / "legal/allocation_candidate.py",
)
allocation_candidate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(allocation_candidate)

POLICIES = ("guard-frontload-150", "guard-sqrt-relevance")
NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?(?!\w)")


def contained(start, end, spans):
    return any(left <= start and end <= right for left, right in spans)


def anchors(text, question, baseline_spans):
    """Find whole original-source matches before filtering by selected spans.

    A clipped word cannot create a new anchor. Repeated occurrences remain
    separate. Numeric anchors preserve their exact printed form, including
    decimal/thousands separators and a percent sign if present. A numeric
    token can also be a lexical anchor under the unchanged v2 tokenizer;
    audit counts of the two kinds are therefore not necessarily disjoint.
    """
    wanted = set(previous._words(question))
    numbers = set(NUMBER.findall(question))
    found = []
    for match in previous.baseline._WORD.finditer(text):
        if contained(match.start(), match.end(), baseline_spans):
            for term in sorted(set(previous._words(match.group())) & wanted):
                found.append({"start": match.start(), "end": match.end(),
                              "kind": "query_term", "value": term})
    for match in NUMBER.finditer(text):
        if match.group() in numbers and contained(match.start(), match.end(), baseline_spans):
            found.append({"start": match.start(), "end": match.end(),
                          "kind": "query_number", "value": match.group()})
    found.sort(key=lambda item: (item["start"], item["end"], item["kind"], item["value"]))
    return found, sorted(wanted), sorted(numbers)


def choose(text, question, baseline_spans, adaptive_spans):
    """Return one complete pre-existing allocation and a source-only receipt."""
    found, wanted, numbers = anchors(text, question, baseline_spans)
    evidence = [{**item, "retained": contained(item["start"], item["end"], adaptive_spans)}
                for item in found]
    missing = [item for item in evidence if not item["retained"]]
    if not found:
        adopted = False
        reason = "fallback_no_baseline_query_anchors"
    elif missing:
        adopted = False
        reason = "fallback_missing_baseline_query_anchors"
    else:
        adopted = True
        reason = "adopt_all_baseline_query_anchors_preserved"
    selected = adaptive_spans if adopted else baseline_spans
    counts = Counter(item["kind"] for item in evidence)
    omitted = Counter(item["kind"] for item in missing)
    audit = {
        "adopted_adaptive": adopted, "reason": reason,
        "query_terms": wanted, "query_numbers": numbers,
        "baseline_spans": [list(span) for span in baseline_spans],
        "adaptive_spans": [list(span) for span in adaptive_spans],
        "output_changed_from_v2": list(selected) != list(baseline_spans),
        "baseline_query_anchor_count": len(found), "omitted_anchor_count": len(missing),
        "baseline_anchor_counts_by_kind": dict(counts),
        "omitted_anchor_counts_by_kind": dict(omitted),
        "query_anchor_occurrences": evidence,
    }
    return list(selected), audit


def windows(text, index, question, k, budget, counter, *, policy):
    if policy not in POLICIES:
        raise ValueError("Unknown frozen guard policy")
    if type(k) is not int or type(budget) is not int or k < 0 or budget < 0:
        raise ValueError("Nonnegative integer limits required")
    baseline_spans = previous._windows(text, index, question, k, budget, counter)
    adaptive_spans = allocation_candidate.windows(
        text, index, question, k, budget, counter,
        policy=policy.removeprefix("guard-"),
    )
    return choose(text, question, baseline_spans, adaptive_spans)
