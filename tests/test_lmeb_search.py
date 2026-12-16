"""Independent retrieval contracts. The core suite does not require MTEB."""
import unittest

from benchmarks.lmeb_search import BookSearch


class BookSearchTests(unittest.TestCase):
    def setUp(self):
        self.search = BookSearch("local", revision="local")
        self.addCleanup(self.search.close)
        self.options = dict(task_metadata=None, hf_split="test", hf_subset="en",
                            encode_kwargs={}, num_proc=None)
        self.corpus = [{"id": "opaque", "title": "Basalt", "text": "Ivory mosaic basin."},
                       {"id": "b", "text": "Ivory pendant."}]
        self.search.index(iter(self.corpus), **self.options)

    def query(self, text, k=1, candidates=None):
        return self.search.search([{"id": "q", "text": text}], top_k=k,
                                  top_ranked=candidates, **self.options)["q"]

    def test_absence_is_an_empty_result_not_a_missing_query(self):
        self.assertEqual(self.query("opaque"), {})
        self.assertEqual(self.query("the"), {})
        self.assertEqual(self.query("! ?"), {})

    def test_title_and_body(self):
        self.assertEqual(list(self.query("basalt")), ["opaque"])
        self.assertEqual(list(self.query("pendant")), ["b"])

    def test_stem_route(self):
        self.assertEqual(list(self.query("pendants")), ["b"])

    def test_new_index_replaces_previous(self):
        self.search.index([{"id": "c", "text": "Velvet."}], **self.options)
        self.assertEqual(self.query("pendant"), {})
        self.assertEqual(list(self.query("velvet")), ["c"])

    def test_filter_precedes_cutoff(self):
        first = next(iter(self.query("ivory")))
        other = next(item["id"] for item in self.corpus if item["id"] != first)
        self.assertEqual(list(self.query("ivory", candidates={"q": [other, other]})), [other])
        self.assertEqual(self.query("ivory", candidates={}), {})

    def test_dedup_and_topk(self):
        self.search.index([{"id": "a", "text": "ivory " * 1000}, *self.corpus], **self.options)
        self.assertEqual(set(self.query("ivory", k=1000)), {"a", "opaque", "b"})
        self.assertEqual(self.query("ivory", k=0), {})
        with self.assertRaises(ValueError):
            self.query("ivory", k=-1)

    def test_duplicate_documents_fail_closed(self):
        with self.assertRaises(ValueError):
            self.search.index(self.corpus * 2, **self.options)
        with self.assertRaises(ValueError):
            self.query("ivory")

    def test_duplicate_query_rejected(self):
        with self.assertRaises(ValueError):
            self.search.search([{"id": "q", "text": "ivory"}] * 2,
                               top_k=2, **self.options)

    def test_query_instruction_and_no_metadata(self):
        result = self.search.search(
            [{"id": "x", "text": "the", "instruction": "basalt", "answer": "pendant"}],
            **self.options, top_k=100)
        self.assertEqual(list(result["x"]), ["opaque"])

    def test_dialogues(self):
        self.assertEqual(self.query(["the", "basalt"]), self.query("basalt"))
        self.assertEqual(self.query([{"role": "user", "content": "pendant"}]),
                         self.query("pendant"))
        self.assertEqual(self.query([]), {})

    def test_isolation(self):
        self.options["hf_subset"] = "another"
        with self.assertRaises(ValueError):
            self.query("ivory")
