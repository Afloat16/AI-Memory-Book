from __future__ import annotations

import gzip
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.public_memory_download import download


class PublicMemoryDownloadTests(unittest.TestCase):
    def pin(self, content):
        return {"sha256": hashlib.sha256(content).hexdigest(),
                "source_url": "https://example.invalid/pinned-data", "revision": "synthetic-test-pin"}

    def test_checksum_failure_does_not_publish_download(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("benchmarks.public_memory_download.PINS", {"locomo": self.pin(b"expected")}), \
                    patch("benchmarks.public_memory_download.urlopen", return_value=io.BytesIO(b"wrong")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    download("locomo", root)
            self.assertEqual(list(root.iterdir()), [])

    def test_another_downloaders_partial_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / "locomo10.json.part"
            partial.write_bytes(b"other invocation owns this")
            with self.assertRaises(FileExistsError):
                download("locomo", root)
            self.assertEqual(partial.read_bytes(), b"other invocation owns this")

    def test_gzip_preserves_pinned_original_bytes_and_existing_file_is_reverified(self):
        original = b'[{"test":"a synthetic public input"}]'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("benchmarks.public_memory_download.PINS", {"longmemeval": self.pin(original)}):
                with patch("benchmarks.public_memory_download.urlopen", return_value=io.BytesIO(original)):
                    result = download("longmemeval", root)
                self.assertTrue(result["downloaded"])
                self.assertEqual(gzip.decompress(Path(result["path"]).read_bytes()), original)
                with patch("benchmarks.public_memory_download.urlopen", side_effect=AssertionError("no duplicate download")):
                    self.assertFalse(download("longmemeval", root)["downloaded"])
                Path(result["path"]).write_bytes(gzip.compress(b"tampered"))
                with self.assertRaisesRegex(ValueError, "existing file"):
                    download("longmemeval", root)


if __name__ == "__main__":
    unittest.main()
