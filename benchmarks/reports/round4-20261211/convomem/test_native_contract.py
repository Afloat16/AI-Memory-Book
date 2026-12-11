"""Source-boundary tests use synthetic text only, never benchmark gold."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_worker import cap_for_count, query_once, source_count


def message(text, speaker="User"):
    return {"speaker": speaker, "text": text}


class NativeTransferContract(unittest.TestCase):
    def test_source_only_schema_rejects_annotations(self):
        base = {"question": "What token?", "sessions": [[message("amber token")]]}
        for key in ("answer", "relevantIds", "category", "personId", "containsEvidence", "id"):
            contaminated = copy.deepcopy(base)
            contaminated[key] = "unavailable to retriever"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "only question"):
                source_count(contaminated)
        base["sessions"][0][0]["isEvidence"] = True
        with self.assertRaisesRegex(ValueError, "non-source metadata"):
            source_count(base)

    def test_cap_never_returns_whole_nonempty_corpus(self):
        for count in range(0, 14):
            cap = cap_for_count(count)
            self.assertLessEqual(cap, 10)
            self.assertGreaterEqual(cap, 0)
            if count:
                self.assertLess(cap, count)
        self.assertEqual([cap_for_count(n) for n in (0, 1, 2, 10, 11, 80)], [0, 0, 1, 9, 10, 10])
        with self.assertRaises(ValueError):
            cap_for_count(True)

    def test_empty_and_singleton_cases_are_retained(self):
        for sessions, count in (([], 0), ([[]], 0), ([[message("one original")]], 1)):
            with self.subTest(count=count, sessions=sessions):
                row = query_once({"question": "original", "sessions": sessions})
                self.assertEqual(row["sourceMessages"], count)
                self.assertEqual(row["indexedMessages"], count)
                self.assertEqual(row["effectiveCap"], 0)
                self.assertEqual(row["coordinates"], [])

    def test_empty_session_coordinates_remain_original(self):
        row = query_once({"question": "quartz", "sessions": [[], [message("quartz secret"), message("irrelevant banana")]]})
        self.assertEqual(row["coordinates"], [[1, 0]])
        self.assertTrue(row["sourceAudit"])

    def test_duplicate_original_messages_keep_distinct_coordinates(self):
        row = query_once({"question": "zircon", "sessions": [[message("zircon"), message("zircon"), message("unrelated pear")]]})
        self.assertEqual(set(map(tuple, row["coordinates"])), {(0, 0), (0, 1)})
        self.assertEqual(row["indexedMessages"], 3)

    def test_sessions_do_not_merge_identical_turn_positions(self):
        row = query_once({"question": "cobalt", "sessions": [[message("cobalt")], [message("cobalt"), message("unrelated orange")]]})
        self.assertEqual(set(map(tuple, row["coordinates"])), {(0, 0), (1, 0)})

    def test_query_scope_does_not_retain_prior_store(self):
        first = query_once({"question": "uniquesecret", "sessions": [[message("uniquesecret"), message("unrelated apple")]]})
        second = query_once({"question": "uniquesecret", "sessions": [[message("banana unrelated"), message("orange unrelated")]]})
        self.assertEqual(first["coordinates"], [[0, 0]])
        self.assertEqual(second["coordinates"], [])

    def test_original_unicode_whitespace_survives_source_audit(self):
        row = query_once({"question": "東京 quartz", "sessions": [[message("東京 quartz\nline  ", "User α"), message("other", "Assistant")]]})
        self.assertEqual(row["coordinates"], [[0, 0]])
        self.assertTrue(row["sourceAudit"])


if __name__ == "__main__":
    unittest.main()
