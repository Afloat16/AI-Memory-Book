"""Retrieve only the three text tables and the required 32K histories."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
from pathlib import Path
import re
from time import sleep
from urllib.request import urlopen

from training import CHECKSUM, ROOT

DATA = ("https://huggingface.co/datasets/bowen-upenn/PersonaMem-v2/resolve/"
        "ed956dea41521fc4499acbc63f966e0fd3c053ba/")


def fetch(link, dest, limit, expected=None):
    if dest.exists():
        return
    work = dest.with_suffix(".part")
    for attempt in range(3):
        try:
            digest = hashlib.sha256()
            size = 0
            with urlopen(DATA + link, timeout=90) as src, gzip.open(work, "wb", compresslevel=2) as dst:
                while block := src.read(256 * 1024):
                    size += len(block)
                    if size > limit:
                        raise ValueError("response too large")
                    digest.update(block)
                    dst.write(block)
            if expected and digest.hexdigest() != expected:
                raise ValueError("unexpected file")
            work.rename(dest)
            return
        except OSError:
            if attempt == 2:
                raise
            sleep(2 ** attempt)


def load_history(link):
    if not re.fullmatch(r"data/chat_history_32k/chat_history_[0-9]+_[0-9]+_persona[0-9]+\.json", link):
        raise ValueError("unexpected link")
    fetch(link, ROOT / "history" / (Path(link).name + ".gz"), 400000)


def main():
    names = set()
    for key, mb in (("train", 165), ("val", 22), ("benchmark", 48)):
        path = ROOT / (key + ".csv.gz")
        fetch(f"benchmark/text/{key}.csv", path, mb * 1000000, CHECKSUM[key])
        if key == "train":
            continue
        with gzip.open(path, "rt", encoding="utf8", newline="") as f:
            for row in csv.DictReader(f):
                if key == "benchmark" or int(row["persona_id"]) % 10 == 0:
                    names.add(row["chat_history_32k_link"])
    if len(names) != 278:
        raise ValueError("unexpected number of histories")
    (ROOT / "history").mkdir(mode=0o700, exist_ok=True)
    with ThreadPoolExecutor(3) as workers:
        list(workers.map(load_history, sorted(names)))


if __name__ == "__main__":
    main()
