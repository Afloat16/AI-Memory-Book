from __future__ import annotations

import copy
import gzip
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.public_memory import (
    EvidenceUnit, Query, authenticated_ranges, covered_length, data_fingerprint, evidence_ids, load_data,
    locomo_corpus, longmemeval_corpus, score_query, split_groups,
)
from memory_book import MemoryBook


class PublicMemoryTests(unittest.TestCase):
    def locomo(self):
        return {"sample_id": "conversation", "conversation": {
            "speaker_a": "Alice", "speaker_b": "Ben",
            "session_1_date_time": "1:56 pm on 8 May, 2023",
            "session_1": [{"speaker": "Alice", "dia_id": "D1:1", "text": "My boat is called Osprey."},
                          {"speaker": "Ben", "dia_id": "D1:2", "text": "I enjoy sailing too."}]},
            "qa": [{"question": "What is Alice's boat called?", "answer": "GOLD_ONLY_SENTINEL",
                    "evidence": ["D1:1"], "category": 4}],
            "event_summary": "PRIVATE_GOLD_SENTINEL", "observation": "GENERATED_SENTINEL"}

    def longmemeval(self):
        return {"question_id": "question-one", "question_type": "single-session-user",
                "question": "What is the boat called?", "question_date": "2023/05/30 (Tue) 23:40",
                "answer": "GOLD_ONLY_SENTINEL", "answer_session_ids": ["s1"],
                "haystack_session_ids": ["s1"], "haystack_dates": ["2023/05/20 (Sat) 02:21"],
                "haystack_sessions": [[{"role": "user", "content": "My boat is called Osprey.", "has_answer": True},
                                       {"role": "assistant", "content": "A fine name.", "other_label": "LABEL_SENTINEL"}]]}

    def test_gold_mutations_do_not_change_memory_or_query(self):
        for original, loader in ((self.locomo(), locomo_corpus), (self.longmemeval(), longmemeval_corpus)):
            changed = copy.deepcopy(original)
            if "qa" in changed:
                changed["qa"][0].update(answer="different", evidence=["D9:9"], category=2)
                changed["event_summary"] = "different"
            else:
                changed.update(answer="different", answer_session_ids=["unknown"], question_type="different")
                changed["haystack_sessions"][0][0]["has_answer"] = False
            a, b = loader(original), loader(changed)
            self.assertEqual(a.sessions, b.sessions)
            self.assertEqual([q.text for q in a.queries], [q.text for q in b.queries])
            self.assertNotIn("SENTINEL", repr(a.sessions))

    def test_split_is_grouped_deterministic_and_order_independent(self):
        ids = [f"conversation-{i}" for i in range(10)]
        a, b = split_groups(ids), split_groups(ids[::-1])
        self.assertEqual(a, b)
        self.assertEqual(len(a["development"]), 2)
        self.assertFalse(set(a["development"]) & set(a["test"]))
        self.assertEqual(set(a["development"] + a["test"]), set(ids))
        with self.assertRaises(ValueError):
            split_groups(["duplicate", "duplicate"])

    def test_lossless_gzip_keeps_original_dataset_identity(self):
        raw = json.dumps([self.locomo()], ensure_ascii=False).encode()
        with tempfile.TemporaryDirectory() as temporary:
            original = Path(temporary) / "sample.json"
            compressed = Path(temporary) / "sample.json.gz"
            original.write_bytes(raw)
            compressed.write_bytes(gzip.compress(raw, mtime=0))
            self.assertEqual(data_fingerprint(original), data_fingerprint(compressed))
            self.assertEqual(load_data(original), load_data(compressed))

    def test_compound_evidence_labels_expand_but_unknowns_remain_misses(self):
        self.assertEqual(evidence_ids(["D8:6; D9:17", "D8:6", "D1:2, D1:3", "D2:1 D2:2"]),
                         ["D8:6", "D9:17", "D1:2", "D1:3", "D2:1", "D2:2"])
        self.assertEqual(evidence_ids(["D8:6-D9:17", "unknown"]), ["D8:6-D9:17", "unknown"])

    def test_role_and_speaker_prefixes_are_not_evidence(self):
        corpus = locomo_corpus(self.locomo())
        unit = corpus.units["D1:1"]
        key = (unit.session_id, unit.turn_index)
        only_prefix = {key: [(0, unit.start)]}
        metrics = score_query(corpus.queries[0], corpus.units, only_prefix, only_prefix)
        self.assertEqual(metrics["partial_units"], 0)
        self.assertEqual(metrics["full_units"], 0)

    def test_full_evidence_requires_all_original_characters(self):
        unit = EvidenceUnit("s", 0, 10, 16, "abcdef")
        query = Query("q", "q", "c", ["e"], [], True)
        partial = {("s", 0): [(10, 12), (14, 16)]}
        full_page = {("s", 0): [(0, 99)]}
        metrics = score_query(query, {"e": unit}, partial, full_page)
        self.assertEqual(metrics["partial_units"], 1)
        self.assertEqual(metrics["full_units"], 0)
        self.assertEqual(metrics["page_full_units"], 1)
        complete = {("s", 0): [(14, 16), (10, 14), (12, 15)]}
        self.assertEqual(score_query(query, {"e": unit}, complete, full_page)["full_units"], 1)
        self.assertEqual(covered_length(10, 16, complete[("s", 0)]), 6)

    def test_unknown_gold_stays_in_denominator_and_unanswerable_is_separate(self):
        query = Query("q", "q", "c", ["unknown"], [], True)
        metrics = score_query(query, {}, {}, {})
        self.assertTrue(metrics["eligible"])
        self.assertEqual(metrics["gold_units"], 1)
        self.assertFalse(metrics["all_full"])
        self.assertEqual(metrics["unresolved_gold_ids"], ["unknown"])
        query.answerable = False
        self.assertFalse(score_query(query, {}, {}, {})["eligible"])

    def test_real_memory_output_authenticates_and_fabricated_span_fails(self):
        corpus = locomo_corpus(self.locomo())
        with tempfile.TemporaryDirectory() as temporary, MemoryBook(Path(temporary) / "book.db") as book:
            for session in corpus.sessions:
                book.ingest(session)
            result = book.recall(corpus.queries[0].text, project=corpus.id, budget_chars=2400, temporal="relevance")
            actual, pages = authenticated_ranges(book, result)
            score = score_query(corpus.queries[0], corpus.units, actual, pages)
            self.assertEqual(score["full_units"], 1)
            forged = copy.deepcopy(result)
            forged["results"][0]["text"] = "different original text"
            forged["context"] = "different original text"
            with self.assertRaises(ValueError):
                authenticated_ranges(book, forged)

    def test_longmemeval_answer_message_coordinates_exclude_role_prefix(self):
        corpus = longmemeval_corpus(self.longmemeval())
        query = corpus.queries[0]
        sid = corpus.sessions[0]["session_id"]
        self.assertEqual(query.evidence, [sid + "/m0"])
        self.assertEqual(query.question_date, "2023/05/30 (Tue) 23:40")
        unit = corpus.units[sid + "/m0"]
        self.assertEqual(unit.start, len("USER: "))
        empty_text = {(sid, 0): [(0, unit.start)]}
        metrics = score_query(query, corpus.units, empty_text, empty_text)
        self.assertEqual(metrics["hit_sessions"], 0)
        self.assertEqual(metrics["partial_units"], 0)
        mismatch = self.longmemeval()
        mismatch["haystack_dates"] = []
        with self.assertRaises(ValueError):
            longmemeval_corpus(mismatch)

    def test_duplicate_session_ids_preserve_all_history_occurrences(self):
        row = self.longmemeval()
        row["haystack_session_ids"].append("s1")
        row["haystack_dates"].append("2023/05/21 (Sun) 02:21")
        row["haystack_sessions"].append([{"role": "user", "content": "My ship is Pelican.", "has_answer": True}])
        corpus = longmemeval_corpus(row)
        self.assertEqual(len({s["session_id"] for s in corpus.sessions}), 2)
        with tempfile.TemporaryDirectory() as temporary, MemoryBook(Path(temporary) / "book.db") as book:
            for session in corpus.sessions:
                book.ingest(session)
            self.assertEqual(book.stats()["sessions"], 2)
            result = book.recall("boat Osprey ship Pelican", project=corpus.id, budget_chars=2400)
            actual, pages = authenticated_ranges(book, result)
            metrics = score_query(corpus.queries[0], corpus.units, actual, pages)
            self.assertEqual(metrics["full_units"], 2)
            self.assertEqual(metrics["hit_sessions"], 1)

    def test_longmemeval_label_encoded_ids_never_enter_memory_or_context(self):
        row = self.longmemeval()
        row["question_id"] = "question_label_abs"
        row["haystack_session_ids"] = ["answer_GOLD_SENTINEL"]
        row["answer_session_ids"] = ["answer_GOLD_SENTINEL"]
        corpus = longmemeval_corpus(row)
        self.assertEqual(corpus.id, "public-memory-history")
        self.assertEqual(corpus.queries[0].id, "question_label_abs")
        for forbidden in ("question_label_abs", "_abs", "answer_GOLD_SENTINEL", "has_answer"):
            self.assertNotIn(forbidden, repr(corpus.sessions))
        with tempfile.TemporaryDirectory() as temporary, MemoryBook(Path(temporary) / "book.db") as book:
            for session in corpus.sessions:
                book.ingest(session)
            result = book.recall(corpus.queries[0].text, project=corpus.id)
            for forbidden in ("question_label_abs", "_abs", "answer_GOLD_SENTINEL", "has_answer"):
                self.assertNotIn(forbidden, repr(result))

    def test_authentication_reads_session_pages_beyond_100000_characters(self):
        long_text = ("background navigation. " * 7000) + "The beacon code is PELICAN."
        session = {"project": "long", "session_id": "s", "created_at": "2025-01-01T00:00:00Z",
                   "messages": [{"role": "user", "content": long_text}]}
        with tempfile.TemporaryDirectory() as temporary, MemoryBook(Path(temporary) / "book.db", segmentation="session") as book:
            book.ingest(session)
            result = book.recall("beacon code PELICAN", project="long", budget_chars=2400, temporal="relevance")
            self.assertGreater(result["results"][0]["excerpt_spans"][0][0], 100000)
            actual, full_pages = authenticated_ranges(book, result)
            self.assertTrue(actual)
            self.assertEqual(covered_length(0, len("USER: " + long_text), full_pages[("s", 0)]), len("USER: " + long_text))



if __name__ == "__main__":
    unittest.main()
