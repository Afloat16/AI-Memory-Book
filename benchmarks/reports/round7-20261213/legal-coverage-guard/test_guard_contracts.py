"""Independent synthetic guard contracts. No benchmark data or scoring."""
import inspect
import json

import coverage_guard as guard
from benchmarks import amb_sections_v2_provider as previous
from memory_book.token_budget import TokenCounter


def main():
    outcomes = []

    def passed(name):
        outcomes.append({"contract": name, "passed": True})

    text = "alpha filler alpha"
    baseline, candidate = [(0, 5), (13, 18)], [(0, 5)]
    selected, receipt = guard.choose(text, "alpha", baseline, candidate)
    assert selected == baseline and receipt["omitted_anchor_count"] == 1
    assert len(receipt["query_anchor_occurrences"]) == 2
    passed("distinct_word_presence_cannot_replace_second_original_occurrence")

    selected, receipt = guard.choose(text, "alpha", baseline, [(0, len(text))])
    assert selected == [(0, len(text))] and receipt["adopted_adaptive"]
    assert receipt["omitted_anchor_count"] == 0
    passed("all_original_occurrences_preserved_allows_adoption")

    selected, receipt = guard.choose("retaining source", "ret", [(0, 3)], [(0, 4)])
    assert selected == [(0, 3)] and receipt["reason"] == "fallback_no_baseline_query_anchors"
    passed("baseline_boundary_cannot_invent_partial_word_anchor")

    selected, receipt = guard.choose("retaining source", "retain", [(0, 9)], [(0, 6)])
    assert selected == [(0, 9)] and receipt["omitted_anchor_count"] == 1
    passed("candidate_must_preserve_complete_original_word_not_matching_prefix")

    text = "12.5% and 12.5%"
    selected, receipt = guard.choose(text, "12.5%", [(0, len(text))], [(0, 5), (10, 14)])
    assert selected == [(0, len(text))] and not receipt["adopted_adaptive"]
    assert receipt["baseline_anchor_counts_by_kind"]["query_number"] == 2
    assert receipt["omitted_anchor_counts_by_kind"]["query_number"] == 1
    passed("exact_numeric_occurrence_and_percent_sign_preserved")

    _, receipt = guard.choose("120 items", "12", [(0, 3)], [(0, 3)])
    assert receipt["baseline_query_anchor_count"] == 0
    passed("numeric_substring_does_not_create_query_anchor")

    _, receipt = guard.choose("1,250 items", "1,250", [(0, 5)], [(0, 5)])
    assert receipt["adopted_adaptive"]
    assert receipt["baseline_anchor_counts_by_kind"]["query_number"] == 1
    passed("printed_thousands_number_keeps_original_interval")

    text = "记录 Auditing source."
    start, end = text.index("Auditing"), text.index("Auditing") + len("Auditing")
    selected, receipt = guard.choose(text, "audit", [(start, end)], [(0, len(text))])
    assert receipt["adopted_adaptive"]
    assert receipt["query_anchor_occurrences"] == [
        {"start": start, "end": end, "kind": "query_term", "value": "audit", "retained": True}]
    passed("existing_porter_normalization_and_original_unicode_character_coordinates")

    baseline = [(0, 7)]
    selected, receipt = guard.choose("records available", "absentkeyword", baseline, [(0, 17)])
    assert selected == baseline and not receipt["adopted_adaptive"]
    passed("zero_baseline_anchors_requires_exact_baseline_fallback")

    baseline, candidate = [(0, 5)], [(0, 18)]
    first = guard.choose("alpha filler alpha", "alpha", baseline, candidate)
    guard.choose("different unrelated source", "different", [(0, 9)], [(0, 26)])
    assert guard.choose("alpha filler alpha", "alpha", baseline, candidate) == first
    assert baseline == [(0, 5)] and candidate == [(0, 18)]
    passed("query_history_independence_and_input_spans_not_mutated")

    assert tuple(inspect.signature(guard.choose).parameters) == (
        "text", "question", "baseline_spans", "adaptive_spans")
    assert tuple(inspect.signature(guard.windows).parameters) == (
        "text", "index", "question", "k", "budget", "counter", "policy")
    passed("ranker_interfaces_exclude_ids_categories_filenames_gold_and_expected_answers")

    counter = TokenCounter("cl100k_base")
    text = "\n\n".join(f"Section {i}.1 Records. Auditing records remain available. " +
                         "Operations continue in the ordinary course. " * 30 for i in range(1, 35))
    index = previous._index(text, counter)
    for policy in guard.POLICIES:
        for k, budget in ((5, 4096), (5, 31), (0, 4096), (5, 0)):
            spans, receipt = guard.windows(text, index, "audit records", k, budget, counter, policy=policy)
            original = receipt["adaptive_spans"] if receipt["adopted_adaptive"] else receipt["baseline_spans"]
            assert [list(span) for span in spans] == original
            assert len(spans) <= k
            assert all(0 <= a < b <= len(text) for a, b in spans)
            ordered = sorted(spans)
            assert all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:]))
            assert counter.count("\n\n".join(text[a:b] for a, b in spans)) <= budget
            if receipt["adopted_adaptive"]:
                assert receipt["baseline_query_anchor_count"] > 0
                assert all(item["retained"] for item in receipt["query_anchor_occurrences"])
        passed(policy + ":feasible_source_allocation_and_exact_caller_limits")
    try:
        guard.windows(text, index, "audit", 5, 4096, counter, policy="undeclared")
    except ValueError:
        pass
    else:
        raise AssertionError("Undeclared policy accepted")
    passed("undeclared_policy_rejected")
    print(json.dumps({"passed": len(outcomes), "contracts": outcomes,
                      "benchmark_data_loaded": False, "model_inference_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
