import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from memory_book import MemoryBook
from memory_book.cli import main
from memory_book.document_index import Document, DocumentIndex, search_messages


class DocumentSearchTests(unittest.TestCase):
    def test_key_and_date_are_never_searchable(self):
        with DocumentIndex([Document("Fir", "Birch", date(2009, 6, 7))]) as index:
            for term in ("Fir", "2009", "June", "the", "!?"):
                self.assertEqual(index.search(term), [])
            self.assertEqual(index.search("Birch", limit=0), [])
            with self.assertRaises(ValueError):
                index.search("birch", limit=False)

    def test_reject_duplicate_and_invalid_documents(self):
        good = Document("v", "Words")
        for bad in (
            good,
            Document("", "okay"),
            Document("k", " "),
            Document("a", "a\x00b"),
        ):
            with self.assertRaises(ValueError):
                DocumentIndex(iter([good, bad]))
        with self.assertRaises(TypeError):
            DocumentIndex([Document("v", "Words", "2028-01-01")])
        with DocumentIndex([]) as empty:
            self.assertEqual(empty.search("Gold"), [])

    def test_calendar_prefers_but_does_not_remove_older_or_undated_matches(self):
        docs = [
            Document("x", "wind turbine"),
            Document("y", "wind turbine", date(2025, 10, 3)),
            Document("z", "wind turbine", date(2025, 4, 9)),
        ]
        with DocumentIndex(docs) as index:
            hits = index.search("Which wind turbine in April 2025?")
            self.assertEqual(hits[0].document.key, "z")
            self.assertEqual(len(hits), 3)
            self.assertEqual(hits[0].date_bonus, 0.5)
            for q in ("before 2025", "2024 to 2025", "July or October 2025", "October"):
                self.assertFalse(any(h.date_bonus for h in index.search("wind " + q)))

    def test_rank_details_and_repeated_terms(self):
        with DocumentIndex(
            [Document("a", "rail"), Document("b", "rail to Bodmin")]
        ) as index:
            query = "Which rail to Bodmin?"
            hits = index.search(query)
            self.assertEqual(hits, index.search(query + " rail"))
            self.assertEqual(hits[0].name_coverage, 1)
            self.assertEqual(hits[0].coverage, 1)
            self.assertEqual(hits[1].name_coverage, 0)
            self.assertEqual(hits[0].document.text, "rail to Bodmin")

    def test_cjk_and_identifier_tokens(self):
        with DocumentIndex(
            [
                Document("a", "琉璃灯调试", date(2025, 4, 7)),
                Document("b", "extractBucketV2"),
            ]
        ) as index:
            self.assertEqual(index.search("2025年4月的琉璃灯")[0].date_bonus, 0.5)
            self.assertEqual(index.search("bucket")[0].document.key, "b")

    def test_stemming_repetition_stable_order_and_close(self):
        index = DocumentIndex(Document(str(i), "pendant") for i in range(210))
        with index:
            self.assertEqual(
                [h.document.key for h in index.search("pendants")],
                list(map(str, range(10))),
            )
            self.assertEqual(len(index.search("pendant", limit=250)), 210)
            self.assertEqual(len(index.search("pendant OR (x)*", limit=5)), 5)
        index.close()
        with self.assertRaises(RuntimeError):
            index.search("pendant")

    def test_one_project_one_author_role_and_original_offsets(self):
        with MemoryBook(":memory:") as book:
            for project in ("garden", "house"):
                book.ingest(
                    {
                        "project": project,
                        "session_id": "shared",
                        "messages": [
                            {"role": "assistant", "content": "Velvet guest"},
                            {"role": "user", "content": f"Velvet {project}."},
                            {"role": "tool", "content": "Velvet tool"},
                        ],
                    }
                )
            with self.assertRaises(ValueError):
                search_messages(book, "Velvet", project=None)
            (hit,) = search_messages(book, "Velvet", project="garden")
            self.assertEqual(hit["text"], "Velvet garden.")
            self.assertEqual((hit["session_id"], hit["message_index"]), ("shared", 1))
            self.assertEqual(search_messages(book, "Velvet", project="missing"), [])
            book.delete_session("garden", "shared")
            self.assertEqual(search_messages(book, "Velvet", project="garden"), [])

    def test_project_cli_is_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.sqlite"
            with MemoryBook(path) as book:
                book.ingest(
                    {
                        "project": "lab",
                        "session_id": "step",
                        "messages": [
                            {"role": "user", "content": "Pine glue for models."}
                        ],
                    }
                )

            def invoke(*args):
                out = io.StringIO()
                with (
                    contextlib.redirect_stdout(out),
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    self.assertEqual(main(["--db", str(path), *args]), 0)
                return json.loads(out.getvalue())

            (message,) = invoke("search-messages", "pine", "--project", "lab")
            self.assertEqual(message["text"], "Pine glue for models.")
            self.assertIn(
                "topic",
                invoke("recall", "pine", "--project", "lab", "--focus-topic", "--json"),
            )
            self.assertNotIn(
                "topic", invoke("recall", "pine", "--project", "lab", "--json")
            )
