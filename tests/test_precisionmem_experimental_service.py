"""Independent transport checks for the optional precision policy."""

from __future__ import annotations

import importlib.util
import unittest

from benchmarks.precisionmem_experimental_service import (
    SelectivePrecisionMemStore, create_app,
)
from benchmarks.precisionmem_service import PrecisionMemStore


def payload(text: str, identity: str, user: str = "reader", scope: str = "archive") -> dict:
    return {"text": text, "user_id": user,
            "metadata": {"beliefId": identity, "scope": scope}}


class ExperimentalStoreTests(unittest.TestCase):
    def test_filtered_sources_preserve_external_identity_and_isolation(self):
        store = SelectivePrecisionMemStore()
        try:
            store.add(payload("Heliotrope archive rotation happens each Friday.", "first"))
            store.add(payload("An archive is located beside the city library.", "second"))
            store.add(payload("Heliotrope archive rotation happens each Monday.", "other", "someone-else"))
            result = store.search({"query": "heliotrope archive rotation", "user_id": "reader"})
            self.assertEqual([r["id"] for r in result["results"]], ["first"])
            self.assertIn("Friday", result["results"][0]["memory"])
            self.assertEqual(store.search({"query": "heliotrope archive rotation",
                                           "user_id": "missing"}), {"results": []})
            self.assertEqual(store.search({"query": "heliotrope archive rotation",
                                           "user_id": "reader", "scope": "missing"}), {"results": []})
            self.assertEqual(store.search({"query": "heliotrope archive rotation",
                                           "user_id": "reader", "limit": 0}), {"results": []})
            store.reset()
            self.assertEqual(store.search({"query": "heliotrope archive rotation",
                                           "user_id": "reader"}), {"results": []})
        finally:
            store.close()

    def test_candidate_does_not_index_uninterpreted_metadata(self):
        store = SelectivePrecisionMemStore()
        try:
            item = payload("The cabinet contains amber envelopes.", "opaque-neodymium-id")
            item["metadata"].update({"answer": "osmium-answer", "type": "bismuth-type"})
            store.add(item)
            for query in ("neodymium", "osmium", "bismuth"):
                self.assertEqual(store.search({"query": query, "user_id": "reader"}), {"results": []})
        finally:
            store.close()


HTTP_AVAILABLE = all(importlib.util.find_spec(n) for n in ("fastapi", "httpx"))


@unittest.skipUnless(HTTP_AVAILABLE, "optional HTTP transport dependencies are unavailable")
class ExperimentalHttpTests(unittest.TestCase):
    def test_native_control_remains_the_original_store(self):
        from fastapi.testclient import TestClient

        app = create_app("native")
        self.assertIs(type(app.state.memory), PrecisionMemStore)
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json(), {"ok": True, "strategy": "native"})
            self.assertEqual(client.post("/add", json=payload("The indigo cabinet is upstairs.", "a")).status_code, 200)
            response = client.post("/search", json={"query": "indigo cabinet", "user_id": "reader"})
            self.assertEqual([r["id"] for r in response.json()["results"]], ["a"])

    def test_precision_transport_reports_strategy_and_rejects_bad_limits(self):
        from fastapi.testclient import TestClient

        with TestClient(create_app("precision")) as client:
            self.assertEqual(client.get("/health").json(), {"ok": True, "strategy": "precision"})
            for limit in (True, -1, 51, "2"):
                response = client.post("/search", json={"query": "cabinet", "user_id": "reader", "limit": limit})
                self.assertEqual(response.status_code, 422)
            self.assertEqual(client.delete("/reset").json(), {"ok": True})

    def test_strategy_must_be_explicit_and_supported(self):
        with self.assertRaises(ValueError):
            create_app("unknown")


if __name__ == "__main__":
    unittest.main()
