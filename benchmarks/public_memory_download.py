"""Download checksum-pinned public benchmark inputs without committing datasets."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

from .public_memory import PINS, data_fingerprint, file_digest


def download(dataset: str, directory: Path) -> dict:
    pin = PINS[dataset]
    name = "locomo10.json" if dataset == "locomo" else "longmemeval_s_cleaned.json.gz"
    target = directory / name
    if target.exists():
        digest, size = data_fingerprint(target)
        if digest != pin["sha256"]:
            raise ValueError(f"existing file does not match the official pin: {target}")
        return {"dataset": dataset, "path": str(target), "downloaded": False,
                "original_sha256": digest, "original_bytes": size,
                "storage_sha256": file_digest(target), "storage_bytes": target.stat().st_size}
    directory.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    # Refuse an existing partial file instead of overwriting another downloader.
    digest, size, created = hashlib.sha256(), 0, False
    try:
        with temporary.open("xb") as raw_output:
            created = True
            compressed = gzip.GzipFile(filename="", mode="wb", fileobj=raw_output, mtime=0) if target.suffix == ".gz" else None
            output = compressed or raw_output
            try:
                request = Request(pin["source_url"], headers={"User-Agent": "AI-Memory-Book-public-memory/1"})
                with urlopen(request, timeout=120) as response:
                    while block := response.read(1024 * 1024):
                        size += len(block)
                        if size > 1024 * 1024 * 1024:
                            raise ValueError("dataset exceeds the 1 GiB download bound")
                        digest.update(block)
                        output.write(block)
            finally:
                if compressed:
                    compressed.close()
            raw_output.flush()
            os.fsync(raw_output.fileno())
        if digest.hexdigest() != pin["sha256"]:
            raise ValueError("downloaded bytes do not match the pinned official SHA-256")
        os.replace(temporary, target)
    except BaseException:
        # Only remove a partial file created by this invocation.
        if created and temporary.exists():
            temporary.unlink()
        raise
    return {"dataset": dataset, "path": str(target), "downloaded": True,
            "revision": pin["revision"], "source_url": pin["source_url"],
            "original_sha256": digest.hexdigest(), "original_bytes": size,
            "storage_sha256": file_digest(target), "storage_bytes": target.stat().st_size}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("locomo", "longmemeval", "all"), default="all")
    parser.add_argument("--output", type=Path, default=Path(".artifacts/public-memory/data"))
    args = parser.parse_args()
    for dataset in PINS if args.dataset == "all" else (args.dataset,):
        print(json.dumps(download(dataset, args.output)), flush=True)


if __name__ == "__main__":
    main()
