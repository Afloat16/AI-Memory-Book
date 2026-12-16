"""Check for actual evidence loss across paired, invented local histories."""

import json

from source_notes import SourceNotes

SAMPLES = [
    (
        "commute",
        "How does the curator commute?",
        "The curator commutes by train.",
        "In summer the curator sometimes commutes by bike.",
    ),
    (
        "employer",
        "Which employer for Alice?",
        "Alice works at Contoso.",
        "Alice works at Fabrikam.",
    ),
    (
        "organization",
        "Where does Nora work?",
        "Nora works at Oslo Labs.",
        "Nora works at Oslo Technology.",
    ),
    (
        "location",
        "Which address for Atlas?",
        "Atlas service moved to Berlin.",
        "Atlas service moved to Paris.",
    ),
    (
        "changed_port",
        "What port does Atlas use?",
        "Atlas service listens on port 80.",
        "Atlas service migrated to port 81.",
    ),
    (
        "unique_documentation",
        "Where is the documentation for Relay?",
        "Relay runs on a local server.",
        "Relay documentation is on the wiki.",
    ),
    (
        "volunteering",
        "What volunteer options does Nora recommend?",
        "Nora recommends animal shelters.",
        "Nora recommends food banks.",
    ),
]


def check(query, first, second, prune):
    provider = SourceNotes("control", prune=prune)
    try:
        for i, text in enumerate([first, second]):
            item = {
                "project": "control",
                "session_id": str(i),
                "messages": [{"role": "user", "content": text}],
                "title": "note",
                "task_title": "note",
            }
            if i == 0:
                item["created_at"] = "2026-02-10"
            provider.ingest(item)
        output = provider.project_notes(query)
        if len(provider.book.export(project="control")) != 2:
            raise ValueError("storage loss")
        rows = dict(output["results"])
        if first not in output["context"]:
            raise ValueError("dated note missing")
        if "1" in rows and not rows["1"].startswith("[undated] "):
            raise ValueError("write time mislabelled")
        return second in output["context"]
    finally:
        provider.book.close()


if __name__ == "__main__":
    summary = {}
    for name, *test in SAMPLES:
        before, after = [check(*test, p) for p in [False, True]]
        if not before:
            raise ValueError(f"control already lost the second statement for {name}")
        summary[name] = {
            "dates_kept_undated": before,
            "dates_prune_kept_undated": after,
        }
    print(json.dumps(summary, indent=2))
