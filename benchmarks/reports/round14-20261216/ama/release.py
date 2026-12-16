"""Fetch the checksum-pinned public AMA-Bench test release, only in memory."""
import hashlib
import json
from urllib.request import urlopen

DATA_SHA = "45c36052e1520d87ad9de4114f71c9df42d4aac9cf158c0c353e800b653d65ff"
REVISION = "a5777378066f53229a94557a7b192435cd027909"
N_BYTES = 50_451_919
URL = (
    "https://huggingface.co/datasets/AMA-bench/AMA-bench/resolve/"
    + REVISION + "/test/open_end_qa_set.jsonl"
)


def fetch():
    for attempt in range(3):
        try:
            with urlopen(URL, timeout=90) as stream:
                data = stream.read(N_BYTES + 1)
            break
        except OSError:
            if attempt == 2:
                raise
    if len(data) != N_BYTES or hashlib.sha256(data).hexdigest() != DATA_SHA:
        raise ValueError("Unexpected AMA-Bench test release")
    return [json.loads(line) for line in data.splitlines() if line.strip()]
