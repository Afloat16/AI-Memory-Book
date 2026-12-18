"""Local streaming reader for BEAM-10M by Tavakoli et al. (CC BY-SA 4.0)."""
from pathlib import Path
import duckdb
from benchmarks.omni_beam10.fetch import FILES, validate


def conversations(source):
    # Project only the three columns consumed by OmniMemEval. Keep one
    # conversation alive at the Python boundary and honor physical split order.
    for name, size, digest in FILES:
        path = Path(source) / name
        validate(path, size, digest)
        with duckdb.connect(config={"threads": 1, "preserve_insertion_order": True}) as db:
            result = db.execute("SELECT conversation_id, chat, probing_questions FROM read_parquet(?)", [str(path)])
            while (record := result.fetchone()) is not None:
                yield dict(conversation_id=record[0], chat=record[1], probing_questions=record[2], _scale="10m")
                del record


def dated_sessions(turns):
    """Split a single, ordered BEAM message list on nonempty date changes.

    Keep any initial undated prefix with the first explicit anchor, matching
    OmniMemEval's first-nonempty session rule. Keep every turn exactly once.
    """
    start = 0
    current = None
    for idx, message in enumerate(turns):
        anchor = message.get("time_anchor")
        if not anchor:
            continue
        if current and current != anchor:
            yield turns[start:idx]
            start = idx
        current = anchor
    if turns:
        if current is None:
            raise ValueError("session has no timestamp")
        yield turns[start:]
