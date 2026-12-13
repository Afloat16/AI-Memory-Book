"""Synthetic native-provider and portability contracts; no benchmark data."""
from __future__ import annotations

import argparse
from dataclasses import replace
import importlib.util
import inspect
import json
from pathlib import Path
import tempfile

from memory_bench.memory import ai_memory_book_sections_guard_core as core
from memory_bench.memory.ai_memory_book_sections_guarded import AIMemoryBookSectionsGuardedProvider, ADAPTER_VERSION
from memory_bench.memory import ai_memory_book_sections_v2 as previous
from memory_bench.memory.ai_memory_book import _memory_book_class, _project
from memory_bench.models import Document
from memory_book._text_backend import BACKEND_NAME
from memory_book.token_budget import TokenCounter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
GUARD_REPORT = HERE.parents[1] / "coverage_guard.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temporary-root", type=Path, required=True)
    args = parser.parse_args()
    assert BACKEND_NAME == "native"
    counter = TokenCounter("cl100k_base")
    spec = importlib.util.spec_from_file_location("synthetic_frozen_guard_reference", GUARD_REPORT)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    outcomes = []

    def passed(name, **details):
        outcomes.append({"contract": name, "passed": True, **details})

    long_text = "Juniper Archive\n" + "\n\n".join(
        f"Section {i}.1 Audit records. Clause {i} requires retaining accounts and permits inspection. "
        + "Ordinary operations continue under the agreement. " * 40 for i in range(1, 36))
    unicode_text = "Cedar 🌼 水 register. Auditing records remain until spring at 12.5%. " * 100
    cases = [
        (long_text, "Which audit records are retained?", 5, 4096),
        (long_text, "ordinary operations", 5, 320),
        (long_text, "unknownword", 3, 250),
        (long_text, "records", 0, 4096),
        (long_text, "records", 5, 0),
        (unicode_text, "audit 12.5%", 5, 1),
        (unicode_text, "audit 12.5%", 5, 31),
        (unicode_text, "audit 12.5%", 5, 4096),
        ("Short records policy.", "record", 5, 4096),
    ]
    for text, question, k, budget in cases:
        index = previous._index(text, counter)
        assert core.windows(text, index, question, k, budget, counter) == frozen.windows(
            text, index, question, k, budget, counter, policy="guard-frontload-150")
    for text, question, baseline, adaptive in [
        ("alpha filler alpha", "alpha", [(0, 5), (13, 18)], [(0, 5)]),
        ("alpha filler alpha", "alpha", [(0, 5), (13, 18)], [(0, 18)]),
        ("12.5% and 12.5%", "12.5%", [(0, 15)], [(0, 5), (10, 14)]),
        ("retaining source", "ret", [(0, 3)], [(0, 4)]),
        ("retaining source", "retain", [(0, 9)], [(0, 6)]),
        ("records available", "absentword", [(0, 7)], [(0, 17)]),
    ]:
        assert core.choose(text, question, baseline, adaptive) == frozen.choose(text, question, baseline, adaptive)
    passed("portable_core_exact_frozen_spans_and_receipts", window_cases=len(cases), guard_cases=6)
    assert tuple(inspect.signature(core.windows).parameters) == ("text", "index", "question", "k", "budget", "counter")
    assert tuple(inspect.signature(core.choose).parameters) == ("text", "question", "baseline_spans", "adaptive_spans")
    passed("portable_core_has_no_ids_categories_filenames_gold_policy_switch_or_query_history_inputs")

    with tempfile.TemporaryDirectory(prefix="r7-legal-guarded-contracts-", dir=args.temporary_root) as temp:
        root = Path(temp)
        count = 0

        def provider(documents):
            nonlocal count
            count += 1
            result = AIMemoryBookSectionsGuardedProvider()
            result.prepare(root / str(count))
            result.ingest(documents)
            assert result._path.is_file() and result._directory.is_file()
            return result

        def verify(instance, documents, query, *, user=None, k=5, budget=4096):
            hits, raw = instance.retrieve(query, user_id=user, k=k, filters={"max_tokens": budget})
            assert raw["adapter_version"] == ADAPTER_VERSION == "session-sections-guarded-v1"
            assert raw["guard_policy"] == core.POLICY == "guard-frontload-150"
            assert len(hits) == len(raw["selected_source_spans"]) <= k
            assert counter.count("\n\n".join(hit.content for hit in hits)) <= budget
            origins = {(doc.user_id, doc.id): doc.content for doc in documents}
            selected = []
            for hit, receipt in zip(hits, raw["selected_source_spans"], strict=True):
                assert hit.user_id == user and hit.source_ids == [hit.id] and receipt["document_id"] == hit.id
                (left, right), = receipt["spans"]
                text = origins[user, hit.id]
                assert 0 <= left < right <= len(text) and hit.content == text[left:right]
                assert not any(left < b and a < right for a, b in selected)
                selected.append((left, right))
            if hits:
                text = origins[user, hits[0].id]
                expected_spans, expected_receipt = frozen.windows(
                    text, previous._index(text, counter), raw["passage_query"], k, budget, counter,
                    policy="guard-frontload-150")
                assert selected == expected_spans and raw["guard"] == expected_receipt
                with _memory_book_class()(instance._path) as book:
                    assert book.get_session(raw["project"], raw["session"])["messages"][0]["content"] == text
            log = json.loads((instance._path.parent / "ai-memory-book-retrieval.jsonl").read_text().splitlines()[-1])
            assert log["documents"] == [hit.__dict__ for hit in hits] and log["provider_raw"] == raw
            return hits, raw

        document = Document("external-source-id", long_text, filename="external-source-id.txt")
        actual = provider([document])
        first_hits, first_raw = verify(actual, [document], "Juniper Archive; Which audit records are retained?")
        assert len(first_hits) == 5
        passed("real_native_persistence_exact_original_source_slices_five_results_and_joined4096_budget")
        passed("append_only_provider_log_preserves_returned_documents_and_complete_guard_receipt")

        scoped = [Document("same-external-id", "Willow Ledger\nRecords remain for seven weeks in blue storage.", user_id="blue"),
                  Document("same-external-id", "Willow Ledger\nRecords remain for one week in amber storage.", user_id="amber")]
        scoped_provider = provider(scoped)
        for user, phrase, forbidden in (("blue", "seven weeks", "one week"), ("amber", "one week", "seven weeks")):
            hits, _ = verify(scoped_provider, scoped, "Willow Ledger; records", user=user)
            assert hits and phrase in hits[0].content and forbidden not in hits[0].content
        assert verify(scoped_provider, scoped, "Willow Ledger; records", user="missing")[0] == []
        assert verify(scoped_provider, scoped, "same-external-id; records", user="blue")[0] == []
        passed("real_native_cross_scope_and_external_id_routing_isolation")

        renamed = replace(document, id="another-opaque-id", filename="misleading-filename", context="unrelated context", tags=["unrelated-category"])
        renamed_provider = provider([renamed])
        renamed_hits, renamed_raw = verify(renamed_provider, [renamed], "Juniper Archive; Which audit records are retained?")
        assert [hit.content for hit in first_hits] == [hit.content for hit in renamed_hits]
        assert first_raw["guard"] == renamed_raw["guard"]
        assert [item["spans"] for item in first_raw["selected_source_spans"]] == [item["spans"] for item in renamed_raw["selected_source_spans"]]
        assert verify(renamed_provider, [renamed], "misleading-filename; records")[0] == []
        passed("external_id_filename_context_and_category_metadata_do_not_change_selection")

        unicode_doc = Document("unicode-opaque", unicode_text)
        unicode_provider = provider([unicode_doc])
        for k, budget in ((5, 0), (0, 4096), (5, 1), (5, 2), (5, 9), (5, 42), (5, 4096)):
            verify(unicode_provider, [unicode_doc], "Cedar; audit 12.5% records", k=k, budget=budget)
        for kwargs in ({"k": True}, {"k": -1}, {"k": 51}, {"user_id": 7},
                       {"filters": {"max_tokens": -1}}, {"filters": {"max_tokens": True}},
                       {"filters": {"category": "ignored"}}):
            try:
                unicode_provider.retrieve("Cedar; records", **kwargs)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid caller limits/scope/filter accepted")
        passed("real_provider_unicode_zero_tiny_limits_and_invalid_schema_rejected")

        original_function = previous._windows
        verify(actual, [document], "Juniper Archive; ordinary operations", budget=320)
        repeated_hits, repeated_raw = verify(actual, [document], "Juniper Archive; Which audit records are retained?")
        assert [hit.__dict__ for hit in first_hits] == [hit.__dict__ for hit in repeated_hits]
        assert first_raw == repeated_raw and previous._windows is original_function
        assert actual._last is not None
        replacement = Document("external-source-id", "Juniper Archive\nRecords are discarded after one week.")
        actual.prepare(root / "reset")
        assert actual._last is None
        actual.ingest([replacement])
        hits, _ = verify(actual, [replacement], "Juniper Archive; records")
        assert "one week" in hits[0].content and "Ordinary operations" not in hits[0].content
        try:
            actual.prepare(root / "reset", reset=False)
        except ValueError:
            pass
        else:
            raise AssertionError("Unexpected skip-ingestion support")
        passed("query_history_cache_reset_and_v2_function_isolation_no_global_monkeypatch")

        integrity_doc = Document("integrity-id", "Spruce Charter\nRecords remain in storage.")
        integrity_provider = provider([integrity_doc])
        integrity_provider._documents[1] = replace(integrity_doc, content="Different in-memory source")
        try:
            integrity_provider.retrieve("Spruce Charter; records")
        except RuntimeError as error:
            assert str(error) == "stored source mismatch"
        else:
            raise AssertionError("Provider failed to compare actual persisted content with source")
        passed("real_persisted_source_read_and_integrity_mismatch_rejected")

    print(json.dumps({"passed": len(outcomes), "contracts": outcomes,
                      "native_backend": BACKEND_NAME, "benchmark_data_loaded": False,
                      "official_full_run": False, "model_inference_calls": 0,
                      "temporary_stores_cleaned": True}, indent=2))


if __name__ == "__main__":
    main()
