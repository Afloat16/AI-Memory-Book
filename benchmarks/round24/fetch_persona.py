"""Fetch the public PersonaMem v2 text split and 32K histories to a private directory."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
from pathlib import Path
import re
import shutil
import sys

from fetch_data import fetch  # checksum-bound Round 22 downloader
from benchmarks.round24.fit import CHECKSUM, people


def download(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = root / "history"
    directory.mkdir(mode=0o700, exist_ok=True)
    names = set()
    for split, limit in (("train", 165), ("val", 22), ("benchmark", 48)):
        source = root / f"{split}.csv.gz"
        fetch(f"benchmark/text/{split}.csv", source, limit * 1000000, CHECKSUM[split])
        with gzip.open(source) as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != CHECKSUM[split]:
                raise ValueError("unexpected table")
        dest = root / f"{split}.csv"
        if not dest.exists():
            with gzip.open(source) as stream, dest.open("xb") as out:
                shutil.copyfileobj(stream, out)
        names.update(v for k, v in people(root, split).items() if split != "val" or k % 10 == 0)
    if len(names) != 999:
        raise ValueError("unexpected history count")

    def history(link):
        if not re.fullmatch(r"data/chat_history_32k/chat_history_\d+_\d+_persona\d+\.json", link):
            raise ValueError("unexpected history path")
        fetch(link, directory / (Path(link).name + ".gz"), 400000)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(history, sorted(names)))


if __name__ == "__main__":
    download(Path(sys.argv[1]))
