"""Offline cross-check of both checkouts, using real retrieval on invented data."""
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from client_factory.aimemorybook_client import AIMemoryBookClient


class Snapshots(unittest.TestCase):
    def test_changing_history_and_other_accounts(self):
        switches = ("DIALOGUE", "ARCHIVE", "TEN", "HALU")
        question = "What is the current train booking?"
        def trip(city, day):
            return [{"role": "user", "chat_time": f"2026-07-{day:02d}T08:00:00+00:00",
                     "content": f"Ari: My current train booking is for {city}."}]
        for mode in switches:
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                config = {"AIMEMORYBOOK_DIR": folder, "AIMEMORYBOOK_READER": "0",
                          "AIMEMORYBOOK_PAIRED": "0"}
                config.update({"AIMEMORYBOOK_" + x: str(x == mode) for x in switches})
                with patch.dict(os.environ, config):
                    ingest, search = AIMemoryBookClient(), AIMemoryBookClient()
                    self.addCleanup(ingest.close)
                    self.addCleanup(search.close)
                    def fetch(owner):
                        return "\n".join(search.search(question, owner, 200))
                    ingest.add(trip("Canberra", 1), "A", "first")
                    ingest.add(trip("Edinburgh", 1), "B", "first")
                    before = fetch("A")
                    self.assertIn("Canberra", before)
                    self.assertNotIn("Edinburgh", before)
                    ingest.add(trip("Canberra", 1), "A", "first")
                    self.assertEqual(before, fetch("A"))
                    with self.assertRaises(ValueError):
                        ingest.add(trip("Berlin", 1), "A", "first")
                    ingest.add(trip("Turin", 2), "A", "second")
                    updated = fetch("A")
                    self.assertIn("Turin", updated)
                    self.assertNotIn("Edinburgh", updated)
                    self.assertNotIn("Berlin", updated)
                    ingest.delete("A")
                    self.assertEqual("", fetch("A"))
                    other = fetch("B")
                    self.assertIn("Edinburgh", other)
                    self.assertNotIn("Turin", other)
                    ingest.add(trip("Dublin", 3), "A", "first")
                    self.assertIn("Dublin", fetch("A"))
                    self.assertNotIn("Canberra", fetch("A"))
                    search.close()
                    ingest.close()


if __name__ == "__main__":
    unittest.main()
