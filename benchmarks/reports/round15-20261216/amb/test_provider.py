"""Integration checks for the two optional AMB provider imports, using synthetic data."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

ROOT = Path(os.environ.get("AMB_REPO", "amb")).resolve()
sys.path.insert(0, str(ROOT / "src"))
import memory_bench

key = "memory_bench.memory"
pkg = ModuleType(key)
pkg.__path__ = [str(ROOT / "src/memory_bench/memory")]
sys.modules[key] = pkg
memory_bench.memory = pkg

from benchmarks.amb_sections_headings_provider import (
    AIMemoryBookSectionsHeadingsProvider,
)
from memory_bench.models import Document


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.provider = AIMemoryBookSectionsHeadingsProvider()
        self.provider.prepare(Path(self.tmp.name))
        self.provider.ingest(
            [
                Document(
                    "m",
                    "Bridge Review Edition 2 Operations Manual. Page 9. Field office closed.",
                    user_id="alfa",
                ),
                Document(
                    "n",
                    "Bridge Review Edition 9 Operations Manual. Field office reopened.",
                    user_id="alfa",
                ),
                Document(
                    "p",
                    "Bridge Review Edition 9 Operations Manual. Private note.",
                    user_id="beta",
                ),
            ]
        )

    def get(self, scope, budget=4096):
        return self.provider.retrieve(
            "Bridge Review Edition 9 Operations Manual; field office?",
            k=5,
            user_id=scope,
            filters={"max_tokens": budget},
        )

    def test_isolation_and_number(self):
        for person, expected in [
            ("beta", "p"),
            ("alfa", "n"),
            ("nobody", None),
            ("alfa", "n"),
        ]:
            hits, meta = self.get(person)
            self.assertEqual([x.id for x in hits], [expected] if expected else [])
            if hits:
                self.assertEqual(hits[0].user_id, person)
                self.assertIn("heading", meta)

    def test_reingest_and_reset(self):
        self.get("alfa")
        self.assertTrue(self.provider._headings)
        self.provider.ingest(
            [Document("q", "Cedar health survey response procedures", user_id="alfa")]
        )
        self.assertFalse(self.provider._headings)
        self.get("alfa")
        self.provider.prepare(Path(self.tmp.name))
        self.assertFalse(self.provider._headings)
        self.assertEqual(self.get("alfa")[0], [])

    def test_zero_budget_and_invalid_filters(self):
        self.assertEqual(self.get("alfa", 0)[0], [])
        with self.assertRaises(ValueError):
            self.provider.retrieve("q", filters={"something_else": 10})

    def test_no_title_no_override(self):
        _, meta = self.provider.retrieve("Bridge review operations", user_id="alfa")
        self.assertNotIn("heading", meta)


if __name__ == "__main__":
    unittest.main()
