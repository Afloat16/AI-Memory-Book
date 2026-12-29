"""Behavioral equivalence and failure boundaries for the archive hot paths."""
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


def source(name, text="缓存 deployment coral", **fields):
    return dict({"project": "p", "session_id": name, "task_id": "deploy",
                 "created_at": "2026-03-15T12:00:00Z",
                 "messages": [{"role": "user", "content": "Which deployment?"},
                              {"role": "assistant", "content": text},
                              {"role": "user", "content": "Who checks the cache?"},
                              {"role": "assistant", "content": "Mabel."}]}, **fields)


def snapshot(book):
    # Ignore wall-clock write timestamps, retain content hashes and every index row.
    result = {}
    for table in ("projects", "sessions", "chapters", "turns", "sections", "pages",
                  "pages_fts", "pages_stem_fts", "meta", "recall_cache"):
        result[table] = [{k: r[k] for k in r.keys() if k not in {"updated_at", "touched_ns"}
                          and (table != "projects" or k != "created_at")
                          and (table != "meta" or k != "rowid")}
                         for r in book.db.execute(f"SELECT rowid,* FROM {table} ORDER BY rowid")]
    return result


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "book.db"

    def test_replace_move_recreate_rename_and_skip_match_sequential_calls(self):
        data = [
            source("a", project_name="Books", task_title="Original"),
            source("a"), source("a", task_id="elsewhere"),
            source("b"),  # the old chapter is empty, do not inherit its name
            source("c", task_title="Green"), source("d", task_title="Blue"),
            source("b", "revised deployment"), source("b", "revised deployment"),
            source("c", task_id="elsewhere", task_title="Amber"),
            source("a", "other deployment", project="other"),
        ]
        for mode in ("turn", "session", "adaptive"):
            with self.subTest(mode=mode), MemoryBook(":memory:", segmentation=mode) as one, \
                    MemoryBook(":memory:", segmentation=mode) as many:
                self.assertEqual([one.ingest(row) for row in data], many.ingest_many(iter(data)))
                self.assertEqual(snapshot(one), snapshot(many))
                self.assertEqual(many.ingest_many([]), [])
                self.assertEqual(many.revision, 8)
                for query in ("deployment", "缓存", "current cache"):
                    left, right = (book.recall(query, project="p") for book in (one, many))
                    left.pop("latency_ms")
                    right.pop("latency_ms")
                    self.assertEqual(left, right)
                self.assertTrue(many.delete_session("p", "c"))
                self.assertTrue(one.delete_session("p", "c"))
                self.assertEqual(snapshot(one), snapshot(many))

    def test_failure_after_a_replacement_restores_sources_indexes_cache_and_revision(self):
        with MemoryBook(self.path) as book:
            book.ingest(source("a"))
            book.recall("deployment")
            book.db.execute("""CREATE TEMP TRIGGER refuse BEFORE INSERT ON sessions
                WHEN new.external_id='stop' BEGIN SELECT RAISE(ABORT,'blocked'); END""")
            before = snapshot(book)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "blocked"):
                book.ingest_many([source("a", "changed", task_title="New"), source("stop")])
            self.assertFalse(book.db.in_transaction)
            self.assertEqual(snapshot(book), before)
            self.assertTrue(book.recall("deployment")["cache_hit"])
            with self.assertRaises(ValueError):
                book.ingest_many([source("x"), {"project": "broken"}])
            self.assertEqual(snapshot(book), before)

    def test_iterator_failure_before_lock_and_reused_mutable_row(self):
        with MemoryBook(":memory:") as book:
            def rows(fail):
                row = source("x")
                yield row
                self.assertFalse(book.db.in_transaction)
                row["session_id"] = "y"
                row["messages"][1]["content"] = "newest"
                yield row
                if fail:
                    raise RuntimeError("cancelled")
            with self.assertRaisesRegex(RuntimeError, "cancelled"):
                book.ingest_many(rows(True))
            self.assertEqual(book.revision, 0)
            self.assertEqual([r["session_id"] for r in book.ingest_many(rows(False))], ["x", "y"])
            self.assertIn("coral", book.get_session("p", "x")["messages"][1]["content"])

    def test_other_connection_observes_only_committed_batch_and_fresh_results(self):
        with MemoryBook(self.path) as writer, MemoryBook(self.path) as reader:
            writer.ingest(source("a"))
            query = "Which deployment is current now?"
            old = reader.recall(query, project="p")
            hit = reader.recall(query, project="p")
            hit["results"].clear()
            self.assertEqual(reader.recall(query, project="p")["results"], old["results"])
            original = writer._refresh_chapter

            def check(*args, **kwargs):
                self.assertEqual(reader.revision, 1)
                self.assertTrue(reader.recall(query, project="p")["cache_hit"])
                return original(*args, **kwargs)

            with patch.object(writer, "_refresh_chapter", check):
                writer.ingest_many([source("a", "revised deployment"), source("b")])
            new = reader.recall(query, project="p")
            self.assertFalse(new["cache_hit"])
            self.assertEqual(new["revision"], 3)
            self.assertIn("revised", new["context"])
            with patch("memory_book.store.segment", side_effect=AssertionError("unexpected replay")):
                self.assertTrue(reader.ingest(source("b"))["skipped"])
                self.assertTrue(reader.ingest_many([source("b")])[0]["skipped"])
            self.assertTrue(reader.recall(query, project="p")["cache_hit"])

    def test_cli_atomic_and_fact_lookup(self):
        file = self.path.with_suffix(".json")
        file.write_text(json.dumps([source("a"), source("b")]), encoding="utf-8")
        def invoke(*args, code=0):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["--db", str(self.path), *args]), code, err.getvalue())
            return json.loads(out.getvalue()) if code == 0 else err.getvalue()
        for flags in ([], ["--semantic", "--project", "p"], ["--project", "p", "--budget-tokens", "12"],
                      ["--project", "p", "--temporal", "relevance"]):
            self.assertIn("--fact-recall", invoke("recall", "deployment", "--fact-recall", *flags, code=2))
            self.assertFalse(self.path.exists())
        self.assertEqual([r["revision"] for r in invoke("import", "--atomic", str(file))], [1, 2])
        fact = invoke("recall", "Who checks the cache?", "--fact-recall", "--project", "p", "--json")
        self.assertIn("fact_selection", fact)
        self.assertIn("Mabel", fact["context"])
        with MemoryBook(self.path) as book:
            before = snapshot(book)
            book.db.execute("""CREATE TRIGGER refuse BEFORE INSERT ON sessions
                WHEN new.external_id='stop' BEGIN SELECT RAISE(ABORT,'blocked'); END""")
        file.write_text(json.dumps([source("a", "replace"), source("stop")]), encoding="utf-8")
        self.assertIn("blocked", invoke("import", "--atomic", str(file), code=2))
        with MemoryBook(self.path) as book:
            self.assertEqual(snapshot(book), before)

class CurrentLookupTests(unittest.TestCase):
    def test_prose_prefilter_keeps_binding_endings_and_qualifications(self):
        from memory_book.store import _PROSE_BINDING, _PROSE_END
        endings = [" is ", " IS NOW ", " are ", " is set to ", " are now set to ",
                   " has been set to ", " have been set to ", " changed to ", " was set to ",
                   " was changed\tto\n", "现在设置为", "现已设为", "已经调整为", "已改为", "是", "为"]
        for ending in endings:
            for value in ["18 ms", "five days", "TRUE", "-1.2e-4", "‘x’", '"east"', "null", "`v1`"]:
                text = "quota" + ending + value
                if _PROSE_BINDING.search(text):
                    self.assertIsNotNone(_PROSE_END.search(text), text)

    def test_no_partial_rowid_membership_for_mixed_project_queries(self):
        with MemoryBook(":memory:", segmentation="turn") as book:
            # Interleave projects and put the only matching turn past the cutoff.
            book.ingest_many([source(str(i), project="p" if i % 2 else "q") for i in range(265)])
            book.ingest(source("final", "OnlyNeedleAtTail"))
            result = book.recall("OnlyNeedleAtTail", project="p", use_cache=False)
            self.assertIn("OnlyNeedleAtTail", result["context"])
            self.assertEqual(result["results"][0]["source_refs"][0]["session_id"], "final")
