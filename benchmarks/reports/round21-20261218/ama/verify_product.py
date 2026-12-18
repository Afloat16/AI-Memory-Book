"""Reproduce reader input digests with the packaged ledger. No predictions or model calls."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from memory_book import event_ledger
from ledger import render as original


def verify(release):
    episodes = []
    pairs_seen = raw_n = coded_n = 0
    for line in Path(release).read_bytes().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["domain"].upper() != "EMBODIED_AI":
            continue
        steps = row['trajectory']
        if [s["turn_idx"] for s in steps] != list(range(len(steps))):
            raise ValueError("changed chronology")
        pairs = [(s["action"], s["observation"]) for s in steps]
        text = event_ledger.render(pairs)
        if text != original(pairs) or event_ledger.restore(text) != pairs:
            raise ValueError("changed source or lost data")
        context = "Goal (quoted): " + row['task'] + "\nIndexed history (quoted):\n" + text
        qs = row['qa_pairs']
        episodes.append([str(row["episode_id"]), [q["question_uuid"] for q in qs],
                         [q["question"] for q in qs], context])
        pairs_seen += len(pairs)
        raw_n += len(json.dumps([[i, a, o] for i, (a, o) in enumerate(pairs)],
                                ensure_ascii=False, separators=(',', ':')).encode())
        coded_n += len(text.encode())
    digest = sha256(json.dumps(episodes, ensure_ascii=False).encode()).hexdigest()
    if digest != "f91315ed69dea8d884632dee7866a557a88f66bdb1f7bd6eb64b6f7c16fda494":
        raise ValueError("reader input mismatch")
    return dict(episodes=len(episodes), steps=pairs_seen, raw=raw_n, coded=coded_n,
                saved_fraction=1-coded_n/raw_n, reader_sha256=digest)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1]), indent=2))
