"""Queue or replay a backend-generated answer for an offline OmniMemEval run."""
import hashlib
import json
import os
from pathlib import Path

from memory_book.calendar_evidence import annotate

last_id = None


def prompt(question, question_date, contexts):
    hints = annotate(contexts, question_date)
    return json.dumps(dict(history=contexts, calendar_hints=hints, as_of=question_date,
                           question=question), ensure_ascii=False, separators=(",", ":"))


def answer(question, question_date, contexts):
    """Sequential only. No API credentials or labels are required at search."""
    global last_id
    root = Path(os.environ["OMNI_DIR"])
    raw = prompt(question, question_date, contexts).encode()
    last_id = hashlib.sha256(raw).hexdigest()
    path = root / "prompts" / (last_id + ".json")
    mode = os.environ["OMNI_STAGE"]
    if mode == "prepare":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return "pending"
    if mode != "replay" or path.read_bytes() != raw:
        raise ValueError("unrecognized stage or changed input")
    rows = json.loads((root / "results.json").read_bytes())
    (text,) = [row["answer"] for row in rows if row["key"] == last_id]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("missing response")
    return text
