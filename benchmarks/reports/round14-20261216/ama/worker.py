"""One fresh in-memory AI-Memory-Book per projected trajectory."""
import hashlib
import json
from time import perf_counter_ns

from memory_book import MemoryBook
from memory_book._text_backend import BACKEND_NAME

BUDGET = 2400
LIMIT = 5


def encode(value):
    if value is None:
        return "null"
    if not isinstance(value, str):
        raise TypeError("Expected text or null")
    # Preserve lines, whitespace and the null/empty distinction. Escape NUL
    # and literal backslashes unambiguously for SQLite and the provider.
    return "text " + value.replace("\\", "\\\\").replace("\x00", "\\0")


def render(pairs):
    messages, turns = [], []
    for action, observation in pairs:
        a, b = "Action: " + encode(action), "Observation: " + encode(observation)
        messages.extend([{"role": "user", "content": a}, {"role": "tool", "content": b}])
        turns.append(f"USER: {a}\n\nTOOL: {b}")
    return messages, turns


def check_hit(db, hit, turns):
    row = db.execute("SELECT content FROM pages WHERE id=?", (hit["id"],)).fetchone()
    if not row or not hit["source_refs"]:
        raise ValueError("Page or provenance missing")
    page = row[0]
    for ref in hit["source_refs"]:
        i, a, b = ref["turn_index"], ref["turn_start"], ref["turn_end"]
        x, y = ref["start"], ref["end"]
        if not (ref["project"] == "trace" and ref["session_id"] == "run"
                and 0 <= i < len(turns) and ref["message_indices"] == [2*i, 2*i+1]
                and 0 <= a < b <= len(turns[i]) and 0 <= x < y <= len(page)
                and any(lo <= x < y <= hi for lo, hi in hit["excerpt_spans"])
                and page[x:y] == turns[i][a:b] and page[x:y] in hit["text"]):
            raise ValueError("Broken source span")


def measure(data):
    if BACKEND_NAME != "native":
        raise RuntimeError("Build and select the native backend first")
    pairs, questions = data
    messages, turns = render(pairs)
    payload = dict(project="trace", session_id="run", title="Trajectory",
                   task_title="Trajectory", created_at="2000-01-01T00:00:00+00:00",
                   messages=messages)
    digest = hashlib.sha256()
    calls = []
    with MemoryBook(":memory:") as book:
        book.db.execute("PRAGMA temp_store=MEMORY")
        t = perf_counter_ns()
        ingested = book.ingest(payload)
        ingest_ns = perf_counter_ns() - t
        if ingested["skipped"] or ingested["turns"] != len(turns):
            raise ValueError("Ingestion incomplete")
        for question in questions:
            t = perf_counter_ns()
            reply = book.recall(question, project="trace", use_cache=False,
                                budget_chars=BUDGET, limit=LIMIT)
            elapsed = perf_counter_ns() - t
            hits, context = reply["results"], reply["context"]
            if not (len(hits) <= LIMIT and len(context) == reply["context_chars"] <= BUDGET
                    and not reply["cache_hit"] and bool(context) == bool(hits)):
                raise ValueError("Invalid recall envelope")
            for hit in hits:
                check_hit(book.db, hit, turns)
                if not hit["text"] or hit["text"] not in context:
                    raise ValueError("Excerpt missing from context")
            refs = [h["source_refs"] for h in hits]
            digest.update(json.dumps([context, refs], sort_keys=True,
                                     ensure_ascii=False).encode() + b"\n")
            calls.append((elapsed, len(hits), len(context), sum(map(len, refs))))
    return ingest_ns, ingested["pages"], calls, digest.digest()
