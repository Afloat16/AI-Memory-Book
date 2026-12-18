"""Fetch only the two immutable, public BEAM-10M shards. No credentials."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

REV = "9b2096193fe74e2837e4713e483351e19817773c"
BASE = f"https://huggingface.co/datasets/Mohammadta/BEAM-10M/resolve/{REV}/data/"
FILES = [
    ("10M-00000-of-00002.parquet", 153844664, "31d96fd47ec56221d202e68792f26c00e49467dd4b36ee105c36ebd19ef78ad5"),
    ("10M-00001-of-00002.parquet", 189980875, "a4f13fe25af51d57405ae41008689c31d1421377f3efde56a024b441deb2ee65"),
]


def validate(path, size, digest):
    with path.open("rb") as f:
        if path.stat().st_size != size or file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"wrong size or checksum for {path}")


def fetch(root, spec):
    name, size, digest = spec
    target = root / name
    if target.exists():
        validate(target, size, digest)
        return
    temp = root / (name + ".part")
    failures = 0
    while not temp.exists() or temp.stat().st_size < size:
        start = temp.stat().st_size if temp.exists() else 0
        end = min(size - 1, start + (8 << 20) - 1)
        req = Request(BASE + name, headers={"Range": f"bytes={start}-{end}"})
        try:
            with urlopen(req, timeout=80) as r:
                if r.status != 206 or r.headers["Content-Range"] != f"bytes {start}-{end}/{size}":
                    raise ValueError("unexpected range response")
                data = r.read(end + 1 - start)
                if len(data) != end + 1 - start:
                    raise ValueError("short read")
                with temp.open("ab") as f:
                    f.write(data)
            print(name, end + 1, flush=True)
            failures = 0
        except OSError:
            failures += 1
            if failures >= 5:
                raise
            time.sleep(2 ** failures)
    validate(temp, size, digest)
    temp.replace(target)


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda spec: fetch(dest, spec), FILES))

