from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import unittest
from unittest.mock import patch

from benchmarks.precisionmem_service import PrecisionMemStore, create_app, _identity
from memory_book import MemoryBook


def add_payload(text="Cobalt inventory uses a weekly audit.", belief="opaque-1",
                user="alice", scope="warehouse"):
    metadata = {"beliefId": belief}
    if scope is not None:
        metadata["scope"] = scope
    return {"text": text, "user_id": user, "metadata": metadata}


class PrecisionMemStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = PrecisionMemStore()

    def tearDown(self):
        self.store.close()

    def search(self, query="cobalt inventory", user="alice", **kwargs):
        return self.store.search({"query": query, "user_id": user, **kwargs})["results"]

    def test_add_and_real_native_search(self):
        self.assertEqual(self.store.add(add_payload()), {"ok": True})
        hits = self.search()
        self.assertEqual([r["id"] for r in hits], ["opaque-1"])
        self.assertIn("weekly audit", hits[0]["memory"])
        self.assertIsInstance(hits[0]["score"], (int, float))

    def test_native_order_scores_and_excerpts_are_preserved(self):
        for index, text in enumerate((
            "Cobalt inventory uses a weekly audit.",
            "Cobalt inventory is recorded in blue folders.",
            "Copper inventory is reviewed after shipments.",
        )):
            self.store.add(add_payload(text, f"external-{index}"))
        project = _identity("pmb_user_", "alice")
        with MemoryBook(self.store.path) as book:
            native = book.recall("cobalt inventory", project=project, limit=3)
        expected = [{"id": self.store._session_beliefs[(project, hit["source_refs"][0]["session_id"])],
                     "memory": hit["text"], "score": hit["score"]}
                    for hit in native["results"]]
        self.assertEqual(self.search(limit=3), expected)

    def test_only_native_scope_and_requested_limit_are_forwarded(self):
        self.store.add(add_payload())
        original = MemoryBook.recall
        with patch.object(MemoryBook, "recall", autospec=True, side_effect=original) as call:
            self.search(scope="warehouse", limit=2)
        self.assertEqual(set(call.call_args.kwargs), {"project", "chapter", "limit"})
        self.assertEqual(call.call_args.kwargs["limit"], 2)
        self.assertEqual(call.call_args.kwargs["chapter"],
                         self.store._chapters[(_identity("pmb_user_", "alice"), "warehouse")])

    def test_ids_and_uninterpreted_metadata_are_not_searchable(self):
        payload = add_payload(belief="xylophoneregistry", user="quasaridentity",
                              scope="heliumscope")
        payload["metadata"].update({"expected_answer": "zincoracle", "type": "palladiumtype",
                                    "pinned": True, "superseded_by": "hafniumlabel"})
        payload["aliases"] = ["iridiumalias"]
        self.store.add(payload)
        for query in ("xylophoneregistry", "quasaridentity", "heliumscope", "zincoracle",
                      "palladiumtype", "hafniumlabel", "iridiumalias"):
            with self.subTest(query=query):
                self.assertEqual(self.search(query, user="quasaridentity"), [])
        with MemoryBook(self.store.path) as book:
            source = json.loads(book.db.execute("SELECT raw_json FROM sessions").fetchone()[0])
        self.assertEqual(source["messages"], [{"role": "user", "content": payload["text"]}])
        self.assertNotIn("xylophoneregistry", json.dumps(source))

    def test_same_external_id_is_isolated_between_users(self):
        self.store.add(add_payload("Cobalt stock is seven.", user="alice"))
        self.store.add(add_payload("Cobalt stock is nine.", user="bob"))
        self.assertIn("seven", self.search("cobalt stock", user="alice")[0]["memory"])
        self.assertIn("nine", self.search("cobalt stock", user="bob")[0]["memory"])
        self.assertEqual(self.search("cobalt stock", user="unknown"), [])

    def test_opaque_user_identity_is_not_normalized(self):
        self.store.add(add_payload(user="alice"))
        self.store.add(add_payload("Cobalt inventory uses monthly audit.", user="alice "))
        self.assertIn("weekly", self.search(user="alice")[0]["memory"])
        self.assertIn("monthly", self.search(user="alice ")[0]["memory"])
        self.assertEqual(self.search(user="Alice"), [])

    def test_native_scope_filter_applies_before_limit(self):
        self.store.add(add_payload("Cobalt inventory belongs to the north depot.",
                                   belief="north", scope="north"))
        self.store.add(add_payload("Cobalt inventory cobalt inventory belongs to south.",
                                   belief="south", scope="south"))
        self.assertEqual([r["id"] for r in self.search(scope="north", limit=1)], ["north"])
        self.assertEqual([r["id"] for r in self.search(scope="south", limit=1)], ["south"])
        self.assertEqual(self.search(scope="missing", limit=1), [])
        self.assertEqual({r["id"] for r in self.search()}, {"north", "south"})

    def test_unscoped_sources_are_distinct_from_named_scope(self):
        self.store.add(add_payload(belief="plain", scope=None))
        self.store.add(add_payload(belief="scoped", scope="null"))
        self.assertEqual({r["id"] for r in self.search()}, {"plain", "scoped"})
        self.assertEqual([r["id"] for r in self.search(scope="null")], ["scoped"])

    def test_structured_or_null_scope_is_rejected_without_mutation(self):
        for scope in (None, [], ["warehouse"], ["a", "b"], {"name": "warehouse"}, ""):
            with self.subTest(scope=scope):
                payload = add_payload()
                payload["metadata"]["scope"] = scope
                with self.assertRaises(ValueError):
                    self.store.add(payload)
                with self.assertRaises(ValueError):
                    self.search(scope=scope)
        with MemoryBook(self.store.path) as book:
            self.assertEqual(book.stats()["pages"], 0)

    def test_repeated_id_updates_one_native_source_and_scope(self):
        self.store.add(add_payload("Zirconium inventory uses a weekly audit."))
        updated = add_payload("Erbium inventory uses a daily audit.", scope="new-depot")
        updated["aliases"] = ["Erbium"]
        self.store.add(updated)
        self.assertEqual(self.search("zirconium"), [])
        self.assertEqual(self.search("erbium", scope="warehouse"), [])
        self.assertEqual([r["id"] for r in self.search("erbium", scope="new-depot")], ["opaque-1"])
        with MemoryBook(self.store.path) as book:
            self.assertEqual(book.stats()["sessions"], 1)

    def test_long_belief_keeps_first_native_page_without_duplicate_ids(self):
        text = "\n\n".join(f"Cobalt batch {i} needs an inventory review. " + "Notes " * 140
                           for i in range(5))
        self.store.add(add_payload(text))
        project = _identity("pmb_user_", "alice")
        with MemoryBook(self.store.path) as book:
            native = book.recall("cobalt inventory", project=project, limit=20)["results"]
        self.assertGreater(len(native), 1)
        self.assertEqual(self.search(), [{"id": "opaque-1", "memory": native[0]["text"],
                                         "score": native[0]["score"]}])

    def test_reset_clears_all_users_all_scopes_and_mappings(self):
        self.store.add(add_payload())
        self.store.add(add_payload(user="bob", scope="other"))
        self.assertEqual(self.store.reset(), {"ok": True})
        self.assertEqual(self.search(), [])
        self.assertEqual(self.search(user="bob"), [])
        self.assertEqual(self.store._session_beliefs, {})
        self.store.add(add_payload("Erbium audit is annual.", belief="replacement"))
        self.assertEqual([r["id"] for r in self.search("erbium")], ["replacement"])

    def test_parallel_requests_have_independent_connections_and_maps(self):
        def roundtrip(index):
            user = f"user-{index}"
            self.store.add(add_payload(user=user, belief=f"external-{index}"))
            return [r["id"] for r in self.search(user=user)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(roundtrip, range(8)))
        self.assertEqual(results, [[f"external-{i}"] for i in range(8)])

    def test_limit_and_input_contracts(self):
        self.store.add(add_payload())
        self.assertEqual(self.search(limit=0), [])
        self.assertEqual(self.search(""), [])
        for limit in (-1, 51, True, "20", 1.2):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.search(limit=limit)
        for update in ({"text": 12}, {"user_id": None}, {"metadata": {}},
                       {"metadata": {"beliefId": "\ud800"}}, {"aliases": "one"},
                       {"unrecognized": True}):
            with self.subTest(update=repr(update)), self.assertRaises(ValueError):
                self.store.add({**add_payload(), **update})

    def test_fresh_service_and_close_have_no_reusable_map_or_archive(self):
        self.store.add(add_payload())
        other = PrecisionMemStore()
        try:
            self.assertNotEqual(self.store.path, other.path)
            self.assertEqual(other.search({"query": "cobalt", "user_id": "alice"}), {"results": []})
        finally:
            other.close()
        path = self.store.path
        self.store.close()
        self.assertFalse(path.exists())
        with self.assertRaises(RuntimeError):
            self.search()


HTTP_AVAILABLE = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx"))


@unittest.skipUnless(HTTP_AVAILABLE, "optional FastAPI/httpx transport dependencies are not installed")
class PrecisionMemHTTPTests(unittest.TestCase):
    def test_official_runner_request_shapes_and_all_three_endpoints(self):
        from fastapi.testclient import TestClient

        app = create_app()
        path = app.state.memory.path
        with TestClient(app) as client:
            payload = add_payload()
            payload["aliases"] = ["inventory"]
            payload["metadata"].update({"type": "fact", "pinned": False, "superseded_by": None})
            self.assertEqual(client.post("/add", json=payload).json(), {"ok": True})
            response = client.post("/search", json={"query": "cobalt", "user_id": "alice",
                                                      "limit": 20, "scope": "warehouse"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["results"][0]["id"], "opaque-1")
            self.assertEqual(client.delete("/reset").json(), {"ok": True})
            self.assertEqual(client.post("/search", json={"query": "cobalt", "user_id": "alice"}).json(),
                             {"results": []})
        self.assertFalse(path.exists())

    def test_http_validation_does_not_silently_drop_unsupported_scope(self):
        from fastapi.testclient import TestClient

        with TestClient(create_app()) as client:
            for scope in (["warehouse", "other"], {"name": "warehouse"}, None):
                response = client.post("/search", json={"query": "cobalt", "user_id": "alice",
                                                          "scope": scope})
                self.assertEqual(response.status_code, 422)
            self.assertEqual(client.post("/add", json=[]).status_code, 422)
            self.assertEqual(client.post("/add", json={}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
