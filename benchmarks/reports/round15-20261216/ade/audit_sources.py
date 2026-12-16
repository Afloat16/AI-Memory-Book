"""Read-only source-boundary checks over the two public development worlds."""

import json
from collections import Counter
from pathlib import Path

from examples.ai_memory_book_import import load_catalog, payloads


def audit(s):
    if not __debug__:
        raise RuntimeError("Enable Python assertions for this audit.")
    base = Path("sets") / s
    raw = json.loads((base / "world.json").read_bytes())
    payload_list = list(payloads(raw, "p"))
    role_order = [
        (group, item)
        for group in ("cards", "facts", "corrections", "aliases", "episodes")
        for item in raw[group]
    ]
    role_for = {
        "cards": "record",
        "facts": "record",
        "corrections": "instruction",
        "aliases": "index",
        "episodes": "record",
    }
    roles = {
        row["session_id"]: k
        for (k, _), row in zip(role_order, payload_list, strict=True)
    }
    dates = {
        row["session_id"]: row["created_at"][:10] if row.get("created_at") else None
        for row in payload_list
    }
    with load_catalog(base / "world.json", "p") as book:
        seen = Counter()
        absent = Counter()
        retained = Counter()
        counts = Counter()
        assert len(book.records()) == len(payload_list)
        for row in payload_list:
            sid = row["session_id"]
            stored = book.source(sid)
            assert row["messages"] == stored["messages"]
            assert stored["catalog"]["role"] == role_for[roles[sid]]
            assert stored["catalog"]["source_date"] == dates[sid]
        for question in json.loads((base / "cases/questions.json").read_bytes()):
            q = question["question"]
            unscoped = book.recall(q, current=True, scoped=False)
            scoped = book.recall(q, current=True)
            counts["questions"] += 1
            excluded = scoped["catalog_exclusions"]
            assert set(excluded.values()) <= {
                "other_topic",
                "instruction",
                "unrequested_index",
            }
            assert [
                h for h in unscoped["results"] if h["id"] not in excluded
            ] == scoped["results"]
            for hit in unscoped["results"]:
                sid = hit["source_refs"][0]["session_id"]
                group = roles[sid]
                assert hit["source_date"] == dates[sid]
                seen[group] += 1
                if hit["id"] in excluded:
                    absent[group + "/" + excluded[hit["id"]]] += 1
                else:
                    assert hit["display_text"] in scoped["context"]
                    assert hit["text"] in hit["display_text"]
                    retained[group] += 1
                if group != "episodes":
                    counts["semantic_before"] += 1
                    counts["dated_before"] += bool(dates[sid])
                    if hit["id"] not in excluded:
                        counts["semantic_after"] += 1
                        counts["dated_after"] += bool(dates[sid])
        return {
            "counts": counts,
            "before": seen,
            "after": retained,
            "exclusions": absent,
        }


if __name__ == "__main__":
    print(
        json.dumps(
            {s: audit(s) for s in ("quick", "public2")}, indent=2, sort_keys=True
        )
    )
