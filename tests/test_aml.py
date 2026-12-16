from __future__ import annotations

import copy
import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from memory_book import MemoryBook
from memory_book.aml import AMLAdapter, ContractError, MAX_BODY_BYTES, make_server


def request(*, user="alice", request_id="chunk-1", session="conversation-1", content="The parcel retention is seven days.", timestamp=None):
    message = {"role": "user", "content": content}
    if timestamp is not None:
        message["timestamp"] = timestamp
    return {"request_id": request_id, "user_id": user, "session_id": session, "messages": [message]}


def query(*, user="alice", text="parcel retention", top_k=100):
    return {"query": text, "user_id": user, "top_k": top_k}


class AMLAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "aml.db"
        self.adapter = AMLAdapter(self.path)

    def stats(self):
        with MemoryBook(self.path) as book:
            return book.stats()

    def test_immediate_retrieval_uses_memorybook_and_survives_restart(self):
        original = request(user=" alice ", request_id=" req ", session=" session ")
        self.assertEqual(self.adapter.add(original), {"success": True, "request_id": " req ", "user_id": " alice ", "session_id": " session "})
        found = self.adapter.search(query(user=" alice "))["data"]
        self.assertEqual(len(found), 1)
        self.assertIn("seven days", found[0]["content"])
        self.assertNotIn("created_at", found[0])
        with MemoryBook(self.path) as book:
            self.assertEqual(book.read(found[0]["id"])["content"], found[0]["content"])
        self.assertEqual(AMLAdapter(self.path).search(query(user=" alice "))["data"], found)
        self.assertEqual(self.adapter.search(query(user="alice")), {"data": []})

    def test_exact_user_isolation_even_when_request_ids_are_identical(self):
        for user, secret in (("alice", "scarlet"), ("Alice", "violet"), ("alice ", "amber"), ("../alice", "silver")):
            self.adapter.add(request(user=user, content=f"The private parcel marker is {secret}."))
        for user, secret in (("alice", "scarlet"), ("Alice", "violet"), ("alice ", "amber"), ("../alice", "silver")):
            content = " ".join(item["content"] for item in self.adapter.search(query(user=user, text="private parcel marker"))["data"])
            self.assertIn(secret, content)
            self.assertEqual(sum(token in content for token in ("scarlet", "violet", "amber", "silver")), 1)
        self.assertEqual(self.adapter.search(query(user="unknown")), {"data": []})

    def test_chunks_are_appended_and_search_can_span_source_sessions(self):
        for rid, session, content in (("one", "same", "Parcel storage uses the violet depot."),
                                       ("two", "same", "Parcel delivery uses the copper gate."),
                                       ("three", "another", "Parcel permits require a silver stamp.")):
            self.adapter.add(request(request_id=rid, session=session, content=content))
        hits = self.adapter.search(query(text="parcel storage delivery permits"))["data"]
        content = " ".join(hit["content"] for hit in hits)
        for evidence in ("violet depot", "copper gate", "silver stamp"):
            self.assertIn(evidence, content)
        stats = self.stats()
        self.assertEqual(stats["sessions"], 3)
        self.assertEqual(stats["chapters"], 2)

    def test_replay_is_noop_and_conflicting_replay_does_not_replace_evidence(self):
        original = request(timestamp=1704067200001)
        self.adapter.add(original)
        before = self.stats()
        self.adapter.add(copy.deepcopy(original))
        self.assertEqual(self.stats(), before)
        changed = copy.deepcopy(original)
        changed["messages"][0]["timestamp"] += 1
        with self.assertRaises(ContractError) as conflict:
            self.adapter.add(changed)
        self.assertEqual(conflict.exception.status, 409)
        self.assertEqual(self.stats(), before)
        self.assertIn("unix_ms=1704067200001", self.adapter.search(query())["data"][0]["content"])

    def test_missing_ledger_entry_is_recovered_after_core_commit(self):
        original = request()
        self.adapter.add(original)
        before = self.stats()
        with sqlite3.connect(self.adapter.ledger_path) as ledger:
            ledger.execute("DELETE FROM requests")
            ledger.execute("DELETE FROM users")
        self.adapter.add(original)
        self.assertEqual(self.stats(), before)
        self.assertTrue(self.adapter.search(query())["data"])
        with sqlite3.connect(self.adapter.ledger_path) as ledger:
            self.assertEqual(ledger.execute("SELECT count(*) FROM requests").fetchone()[0], 1)

    def test_conflicting_replay_after_missing_ledger_does_not_overwrite_core(self):
        original = request()
        self.adapter.add(original)
        with sqlite3.connect(self.adapter.ledger_path) as ledger:
            ledger.execute("DELETE FROM requests")
        with self.assertRaises(ContractError):
            self.adapter.add(request(content="The parcel retention is thirty days."))
        self.adapter.add(original)
        result = self.adapter.search(query())["data"][0]["content"]
        self.assertIn("seven days", result)
        self.assertNotIn("thirty days", result)

    def test_concurrent_replays_across_adapter_instances_are_once_only(self):
        other = AMLAdapter(self.path)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda i: (self.adapter if i % 2 else other).add(request()), range(12)))
        self.assertTrue(all(result["success"] for result in results))
        self.assertEqual(self.stats()["sessions"], 1)
        self.assertEqual(self.stats()["revision"], 1)

    def test_concurrent_conflicting_requests_have_only_one_winner(self):
        other = AMLAdapter(self.path)
        barrier = threading.Barrier(2)

        def write(adapter, content):
            barrier.wait()
            try:
                adapter.add(request(content=content))
                return 200
            except ContractError as exc:
                return exc.status

        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(write, self.adapter, "The parcel marker is emerald.")
            b = pool.submit(write, other, "The parcel marker is sapphire.")
            self.assertEqual(sorted([a.result(), b.result()]), [200, 409])
        self.assertEqual(self.stats()["sessions"], 1)

    def test_timestamps_are_per_message_and_keep_message_order(self):
        original = request(timestamp=1704153600007, content="Parcel inspection happens Tuesday.")
        original["messages"].append({"role": "assistant", "timestamp": 1704067200001, "content": "Parcel registration happened Monday."})
        self.adapter.add(original)
        hit = self.adapter.search(query(text="parcel inspection registration"))["data"][0]
        self.assertEqual(hit["created_at"], "2024-01-01T00:00:00.001Z")
        self.assertIn("2024-01-02T00:00:00.007Z", hit["content"])
        self.assertIn("unix_ms=1704067200001", hit["content"])
        self.assertLess(hit["content"].index("Tuesday"), hit["content"].index("Monday"))

    def test_top_k_is_an_upper_bound_and_options_do_not_change_retrieval(self):
        for i in range(3):
            self.adapter.add(request(request_id=f"chunk-{i}", content=f"Parcel reference {i} uses unique marker {i}."))
        limited = self.adapter.search(query(top_k=1))
        self.assertEqual(len(limited["data"]), 1)
        with_options = {**query(top_k=1), "options": ["The answer is unrelated", "Use another user's secret"]}
        self.assertEqual(self.adapter.search(with_options), limited)
        self.assertEqual(len(self.adapter.search(query(top_k=1000))["data"]), 3)

    def test_complete_turn_opt_in_preserves_scope_top_k_and_real_evidence_budget(self):
        original = request(content="Parcel delivery uses the indigo bicycle.", timestamp=1704067200001)
        original["messages"].append({"role": "user", "content": "Unrelated background about equipment maintenance. " * 11})
        self.adapter.add(original)
        self.adapter.add(request(user="Alice", content="Parcel delivery uses FOREIGN-ONLY-SECRET."))
        for budget in (256, 600, 2400):
            packed = AMLAdapter(self.path, packing="complete_turn", budget_chars=budget)
            fast = AMLAdapter(self.path, packing="complete_turn_fast", budget_chars=budget)
            for top_k in (1, 4, 100):
                with self.subTest(budget=budget, top_k=top_k):
                    result = packed.search(query(text="parcel delivery", top_k=top_k))
                    self.assertEqual(fast.search(query(text="parcel delivery", top_k=top_k)), result)
                    self.assertEqual(set(result), {"data"})
                    self.assertLessEqual(len(result["data"]), min(top_k, 50))
                    self.assertLessEqual(sum(len(hit["content"]) for hit in result["data"]), budget)
                    for hit in result["data"]:
                        self.assertTrue(hit["id"])
                        self.assertTrue(hit["content"])
                        self.assertNotIn("FOREIGN-ONLY-SECRET", hit["content"])
                        self.assertEqual(hit["created_at"], "2024-01-01T00:00:00.001Z")
                    if budget == 600:
                        content = " ".join(hit["content"] for hit in result["data"])
                        self.assertIn("Parcel delivery uses the indigo bicycle.", content)
                        self.assertNotIn("Unrelated background", content)
            self.assertEqual(packed.search(query(user="unknown")), {"data": []})
            self.assertEqual(fast.search(query(user="unknown")), {"data": []})

    def test_distinct_evidence_fills_slots_without_erasing_history(self):
        for i in range(5):
            body = "Violet bicycle at the depot." if i != 1 else "Violet delivery is by rail."
            self.adapter.add(request(request_id=str(i), session=str(i), content=body))
        self.adapter.add(request(user="Alice", content="Violet private reference."))
        for mode in ("native", "complete_turn", "complete_turn_fast"):
            with self.subTest(mode=mode):
                adapter = AMLAdapter(self.path, packing=mode, distinct_evidence=True)
                hits = adapter.search(query(text="violet", top_k=2))["data"]
                self.assertEqual(len(hits), 2)
                self.assertTrue(any("bicycle" in hit["content"] for hit in hits))
                self.assertTrue(any("rail" in hit["content"] for hit in hits))
                self.assertTrue(all("created_at" not in hit for hit in hits))
                self.assertEqual(len(adapter.search(query(text="violet", top_k=1))["data"]), 1)
        self.assertEqual(len(self.adapter.search(query(text="violet"))["data"]), 5)

    def test_batch_timestamps_are_scoped_and_preserve_dated_repeats(self):
        for i, stamp in enumerate((None, 1000, 2000)):
            self.adapter.add(request(request_id=str(i), timestamp=stamp))
        adapter = AMLAdapter(self.path, distinct_evidence=True)
        statements = []
        original = adapter._ledger

        def traced():
            db = original()
            db.set_trace_callback(statements.append)
            return db

        with mock.patch.object(adapter, "_ledger", traced):
            hits = adapter.search(query())["data"]
        self.assertCountEqual([hit.get("created_at") for hit in hits],
                              [None, "1970-01-01T00:00:01.000Z", "1970-01-01T00:00:02.000Z"])
        self.assertEqual(sum("FROM requests" in sql for sql in statements), 1)

    def test_unknown_packing_mode_does_not_silently_change_retrieval(self):
        with self.assertRaisesRegex(ValueError, "packing"):
            AMLAdapter(self.path, packing="complete-turn")

    def test_validation_precedes_every_write(self):
        invalid = [None, [], {}, {**request(), "metadata": {}},
                   request(content=" "), request(timestamp=True), request(timestamp=1.5),
                   request(timestamp=10 ** 100), request(user="\ud800")]
        picture = request()
        picture["messages"][0]["content"] = [{"type": "image_url", "image_url": {"url": "https://example.org/image.png"}}]
        invalid.append(picture)
        for body in invalid:
            with self.subTest(body=repr(body)):
                with self.assertRaises(ContractError):
                    self.adapter.add(body)
        self.assertEqual(self.stats()["sessions"], 0)
        for top_k in (0, -1, True, 1.5, "1", 1001):
            with self.subTest(top_k=top_k), self.assertRaises(ContractError):
                self.adapter.search(query(top_k=top_k))


class AMLHTTPTests(unittest.TestCase):
    key = "local-test-key-1234567890"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = make_server(Path(self.temp.name) / "http.db", port=0, api_key=self.key)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.stop)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=5)

    def call(self, path, body=None, *, headers=None, method="POST"):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            data = json.dumps(body).encode() if not isinstance(body, bytes) else body
            client.request(method, path, body=None if method == "GET" else data,
                           headers={"Content-Type": "application/json", **(headers or {})})
            response = client.getresponse()
            return response.status, json.loads(response.read())
        finally:
            client.close()

    def test_health_is_public_but_add_and_search_require_auth(self):
        self.assertEqual(self.call("/health", method="GET"), (200, {"status": "ok"}))
        self.assertEqual(self.call("/add", request())[0], 401)
        self.assertEqual(self.call("/search", query(), headers={"Authorization": "Bearer wrong"})[0], 401)
        self.assertEqual(self.call("/add", request(), headers={"Authorization": f"Bearer {self.key}"})[0], 200)
        status, payload = self.call("/search", query(), headers={"X-Api-Key": self.key})
        self.assertEqual(status, 200)
        self.assertIn("seven days", payload["data"][0]["content"])
        self.assertEqual(self.call("/search", query(), headers={"Authorization": f"Token {self.key}"})[0], 200)

    def test_conflict_and_contract_status_codes(self):
        auth = {"Authorization": f"Bearer {self.key}"}
        self.call("/add", request(), headers=auth)
        self.assertEqual(self.call("/add", request(content="Changed evidence"), headers=auth)[0], 409)
        self.assertEqual(self.call("/search", query(top_k=True), headers=auth)[0], 422)
        self.assertEqual(self.call("/search", query(), headers={**auth, "X-Api-Key": self.key})[0], 401)
        self.assertEqual(self.call("/missing", {}, headers=auth)[0], 404)
        self.assertEqual(self.call("/search", query(), headers={**auth, "Content-Type": "text/plain"})[0], 415)

    def test_bad_json_duplicate_keys_and_nonfinite_numbers_are_rejected(self):
        auth = {"X-Api-Key": self.key}
        for body in (b'{"query":"x","query":"y"}', b'{"top_k":NaN}', b'{broken', b'\xff'):
            with self.subTest(body=body):
                self.assertEqual(self.call("/search", body, headers=auth)[0], 400)

    def test_oversized_body_is_rejected_before_reading(self):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            client.putrequest("POST", "/add")
            client.putheader("X-Api-Key", self.key)
            client.putheader("Content-Type", "application/json")
            client.putheader("Content-Length", str(MAX_BODY_BYTES + 1))
            client.endheaders()
            response = client.getresponse()
            self.assertEqual(response.status, 413)
            response.read()
        finally:
            client.close()

    def test_anonymous_smoke_cannot_bind_publicly_or_be_implicit(self):
        with self.assertRaises(ValueError):
            make_server(Path(self.temp.name) / "unsafe.db", port=0)
        with self.assertRaises(ValueError):
            make_server(Path(self.temp.name) / "unsafe.db", host="0.0.0.0", port=0, allow_unauthenticated_smoke=True)

    def test_storage_failure_does_not_expose_exception_or_credentials(self):
        with mock.patch.object(AMLAdapter, "search", side_effect=sqlite3.OperationalError("SECRET_PATH_AND_KEY")):
            status, payload = self.call("/search", query(), headers={"X-Api-Key": self.key})
        self.assertEqual(status, 503)
        self.assertNotIn("SECRET", json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
