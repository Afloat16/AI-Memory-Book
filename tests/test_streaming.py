"""Contracts for the streaming and cache paths, including failures and isolation."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from memory_book import MemoryBook
from memory_book.cli import main
from memory_book.document_index import search_messages, search_messages_many
from memory_book.fact_recall import recall


def note(key, body="Falcon 版本记录", day=1, project="site"):
    return dict(project=project, session_id=str(key), created_at=f"2026-06-{day:02d}",
                messages=[dict(role="user", content=body)])


class StreamingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "archive.db"
        self.book = MemoryBook(self.path)
        self.addCleanup(self.book.close)

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(["--db", str(self.path), *args]), code, err.getvalue())
        return out.getvalue(), err.getvalue()

    def test_lazy_input_complete_chunk_and_reused_row(self):
        value = note(1)
        def feed():
            for i in range(4):
                self.assertFalse(self.book.db.in_transaction)
                value["session_id"] = str(i)
                value["messages"][0]["content"] = f"row {i}"
                yield value
            raise RuntimeError("broken iterator")
        output = self.book.ingest_stream(feed(), batch_size=3)
        self.assertEqual(self.book.revision, 0)
        self.assertEqual(next(output)["revision"], 1)
        self.assertEqual(self.book.revision, 3)
        self.assertEqual([next(output)["revision"], next(output)["revision"]], [2, 3])
        with self.assertRaisesRegex(RuntimeError, "broken iterator"):
            next(output)
        self.assertEqual(self.book.revision, 3)
        self.assertEqual(self.book.get_session("site", "0")["messages"][0]["content"], "row 0")

    def test_character_threshold_and_invalid_limits(self):
        feed = [note(1, "一二三"), note(2, "四五六"), note(3, "x")]
        output = self.book.ingest_stream(feed, batch_chars=5)
        self.assertEqual(next(output)["session_id"], "1")
        self.assertEqual(self.book.revision, 2)
        output.close()
        self.assertEqual(len(self.book.export()), 2)
        for kwargs in [dict(batch_size=False), dict(batch_chars=0), dict(batch_size=10001)]:
            with self.assertRaises(ValueError):
                list(self.book.ingest_stream(feed, **kwargs))
        self.assertEqual(self.book.revision, 2)

    def test_storage_failure_rolls_back_only_active_chunk(self):
        self.book.db.execute("""CREATE TEMP TRIGGER fail BEFORE INSERT ON sessions
          WHEN new.external_id='bad' BEGIN SELECT RAISE(ABORT,'blocked'); END""")
        output = self.book.ingest_stream([note(1), note(2), note(1, "changed"), note("bad")],
                                         batch_size=2)
        self.assertEqual([next(output)["revision"], next(output)["revision"]], [1, 2])
        with self.assertRaises(sqlite3.IntegrityError):
            next(output)
        self.assertFalse(self.book.db.in_transaction)
        self.assertEqual(self.book.revision, 2)
        self.assertEqual(self.book.recall("changed")["results"], [])
        self.assertEqual(len(self.book.recall("Falcon")["results"]), 2)

    def test_jsonl_error_receipts_and_idempotent_retry(self):
        path = self.path.with_suffix(".jsonl")
        valid = "\n".join(json.dumps(note(i)) for i in range(3)) + "\n"
        path.write_text(valid + "{", encoding="utf-8-sig")
        args = ("import-jsonl", str(path), "--batch-size", "2")
        out, err = self.cli(*args, code=2)
        self.assertIn("line 4", err)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertEqual(self.book.revision, 2)
        path.write_text(valid, encoding="utf-8")
        out, _ = self.cli(*args)
        self.assertEqual([json.loads(r)["skipped"] for r in out.splitlines()], [True, True, False])
        self.assertEqual(self.book.revision, 3)
        with patch("memory_book.importers.MAX_IMPORT_BYTES", 5):
            self.assertIn("line 1", self.cli(*args, code=2)[1])

    def test_stream_export_and_match_project_messages_once(self):
        self.book.ingest_many([note("x", "Falcon cache"), note("y", "Falcon 操作"),
                               note("x", "Falcon private", project="other")])
        self.assertEqual(list(self.book.iter_sessions("site")), self.book.export("site"))
        queries = ["Falcon", "操作", "doesnotexist", "Falcon"]
        expected = [search_messages(self.book, q, project="site") for q in queries]
        grouped = search_messages_many(self.book, queries, project="site")
        self.assertEqual(grouped, expected)
        self.assertNotIn("private", str(grouped))
        grouped[0][0].clear()
        self.assertEqual(grouped[-1], expected[-1])
        text, _ = self.cli("search-messages", "Falcon", "--also", "操作", "--project", "site")
        self.assertEqual(json.loads(text), expected[:2])
        self.book.delete_session("site", "x")
        self.assertEqual(search_messages_many(self.book, ["cache"], project="site"), [[]])
        with self.assertRaises(TypeError):
            search_messages_many(self.book, "wrong", project="site")
        with self.assertRaises(ValueError):
            search_messages_many(self.book, ["x"], project=" ")

    def test_export_policy_is_preserved(self):
        self.book.ingest(note(1, "Falcon"))
        with patch.object(MemoryBook, "export", return_value=[]):
            self.assertEqual(search_messages_many(self.book, ["Falcon"], project="site"), [[]])
        with patch.object(self.book, "export", return_value=[note("bad", project="other")]):
            with self.assertRaises(ValueError):
                search_messages(self.book, "Falcon", project="site")

    def test_cache_hits_are_independent_including_lists_inside_refs(self):
        self.book.ingest(note("x"))
        def read():
            answer = self.book.recall("current Falcon", project="site")
            answer.pop("latency_ms")
            return answer
        expected = read()
        expected["cache_hit"] = True
        for _ in range(3):
            result = read()
            self.assertEqual(result, expected)
            result["results"][0]["source_refs"][0]["message_indices"].clear()
            result["temporal"]["evidence_assessment"]["conflicts"].append("edited")
            result["warnings"].clear()
            result["results"][0]["breadcrumb"][0]["id"] = "other"
        self.assertEqual(read(), expected)
        with MemoryBook(self.path) as writer:
            writer.delete_project("site")
        self.assertEqual(read()["results"], [])
        self.assertFalse(self.book._decoded)

    def test_cache_eviction_replacement_and_close(self):
        self.book.cache_size = 2
        self.book.ingest(note("x"))
        for q in ("Falcon", "记录", "version"):
            self.book.recall(q)
            self.book.recall(q)
        self.assertLessEqual(len(self.book._decoded), 2)
        self.book.db.execute("DELETE FROM recall_cache")
        self.assertFalse(self.book.recall("version")["cache_hit"])
        self.book.close()
        self.assertFalse(self.book._decoded)

    def test_moved_location_and_ambiguous_motion(self):
        self.book.ingest_many([note(1, "West Annex office is at South Plaza."),
                               note(2, "West Annex office relocated to Oak Park.", 2)])
        query = "Where is the West Annex office?"
        self.assertNotIn("South Plaza", recall(self.book, query, "site")["context"])
        self.assertIn("Oak Park", recall(self.book, query, "site")["context"])
        self.book.ingest(note(2, "West Annex office might have moved to Oak Park.", 2))
        self.assertIn("South Plaza", recall(self.book, query, "site")["context"])

    def test_universal_withdrawal_requires_same_actor_action_and_object(self):
        self.book.ingest_many([note(1, "Harriet can deliver letters on Mondays."),
                               note(2, "Harriet no longer delivers any letters.", 2)])
        query = "Can Harriet deliver letters?"
        result = recall(self.book, query, "site")
        self.assertIn("no longer", result["context"])
        self.assertNotIn("Mondays", result["context"])
        self.assertIn("Mondays", recall(self.book, "Previous Harriet letters", "site")["context"])
        for change in ("Harriet no longer delivers any letters on Fridays.",
                       "Harriet no longer delivers any parcels.",
                       "Sarah no longer delivers any letters.",
                       "Harriet no longer accepts any letters."):
            self.book.ingest(note(2, change, 2))
            self.assertIn("Mondays", recall(self.book, query, "site")["context"])
        self.book.ingest(note(2, "Harriet no longer delivers any letters."))
        self.assertEqual(recall(self.book, query, "site", limit=1)["context"], "")

    def test_declaration_checks_never_cross_queries(self):
        from benchmarks.archive_performance import corpus
        from memory_book import store

        self.book.ingest_many(corpus(80))

        def query():
            result = self.book.recall("current Falcon deployment cluster 1",
                                      project="ops", use_cache=False)
            result.pop("latency_ms")
            return result

        with patch.object(store, "_complete_declaration_pages",
                          wraps=store._complete_declaration_pages) as checked:
            first = query()
            self.assertGreater(first["temporal"]["candidate_expansion"]["qualification_passes"], 1)
            self.assertEqual(checked.call_count, 1)
            self.assertEqual(query(), first)
            self.assertEqual(checked.call_count, 2)
            with patch.object(store.json, "loads", wraps=json.loads):
                self.assertEqual(query(), first)
            self.assertGreaterEqual(checked.call_count, 4)

    def test_index_markers_survive_updates_replays_and_missing_rows(self):
        self.book.ingest(note(1))
        self.book.db.execute("DELETE FROM meta WHERE key='stem_revision'")
        self.book.ingest_many([note(1), note(2), note(3)])
        self.assertEqual(self.book.revision, 3)
        self.assertEqual(dict(self.book.db.execute(
            "SELECT key,value FROM meta WHERE key IN ('stem_revision','lexical_revision')")),
            {"stem_revision": "3", "lexical_revision": "3"})
        self.assertTrue(self.book.ingest(note(2))["skipped"])
        self.assertEqual(self.book.revision, 3)
