"""Handwritten development probes. No benchmark data or external services."""

import json

from memory_book import MemoryBook, current_snapshot, fact_recall

# All queries see one shared register. IDs are neutral input indices and
# match nothing in the question. Day values define intended write order.
NOTES = [
    (1, "Harbor Ridge supervisor: Alice Stone."),
    (3, "Harbor Ridge supervisor is now Javier Grant."),
    (2, "Harbor Ridge supervisor = Gene Willis."),
    (5, "Harbor Gate supervisor is Vera Field."),
    (6, "Elm Ridge supervisor is Luca Dell."),
    (2, "Redwood studio = North Building."),
    (7, "Redwood studio changed to East Tower."),
    (4, "Redwood studio: King Square."),
    (6, "Juniper support email is help@juniper.one."),
    (8, "Juniper support email: care@juniper.one."),
    (2, "Quill west desk: Level 2."),
    (8, "Quill west desk updated to Level 4."),
    (4, "Quill east desk: Level 1."),
    (3, "access.worker timeout = 500 ms."),
    (8, "access.worker timeout: 1250 ms."),
    (7, "access.worker.proxy timeout: 30 ms."),
    (2, "主楼门禁时间：早晨六点。"),
    (5, "主楼门禁时间改为早晨八点。"),
    (4, "雨季巡逻组：向日葵。"),
    (6, "雨季巡逻组更新为蒲公英。"),
    (6, "Olive shift lead: Diego Parker."),
    (6, "Olive shift lead: Maya Fox."),
    (4, "Canyon level is blue."),
    (8, "Canyon level is orange."),
    (3, "Sparrow status: active."),
    (7, "Sparrow status: maybe closed."),
    (6, "Nightfall operates the north shuttle on Saturdays."),
    (5, "Moss Hall venue is the auditorium."),
    (6, "Moss Hall venue moved across the street to the gym."),
    (1, "Beryl can accept packages on Fridays."),
    (6, "Beryl no longer accepts any packages."),
    (2, "Oil reserve location: West Dock."),
    (5, "Oil reserve location: South Ferry."),
    (1, "The ceramics workshop host is Fang."),
    (2, "The ceramics workshop host is Yuki."),
]

# Group, query, all required indices, forbidden indices, output limit.
# With no required indices, only a completely empty context counts.
PROBES = [
    ("update", "Who is the Harbor Ridge supervisor?", [1], [0, 2, 3, 4], 5),
    ("update", "Where is the Redwood studio?", [6], [5, 7], 5),
    ("update", "What is the Juniper support email?", [9], [8], 5),
    ("update", "Which desks are assigned to Quill east and west?", [11, 12], [10], 5),
    ("update", "What is the access.worker timeout?", [14], [13, 15], 5),
    ("update", "主楼门禁时间是什么？", [17], [16], 5),
    ("update", "雨季巡逻组现在是哪组？", [19], [18], 5),
    ("update", "What is the oil reserve location?", [32], [31], 5),
    ("small_limit", "Where is the Redwood studio?", [6], [5, 7], 1),
    ("small_limit", "Who is the Harbor Ridge supervisor?", [1], [0, 2, 3, 4], 1),
    ("small_limit", "What is the Quill west desk?", [11], [10, 12], 1),
    ("small_limit", "Who is the Olive shift lead?", [], [], 1),
    ("small_limit", "What is the Juniper support email?", [9], [8], 1),
    ("missing", "Who is the Elm Gate supervisor?", [], [], 5),
    ("missing", "Where is the \"north dock\"?", [], [], 5),
    ("missing", "Who is the Elm Harbor supervisor?", [], [], 5),
    ("missing", "When is access.proxy available?", [], [], 5),
    ("missing", "What is the Mellor status?", [], [], 5),
    ("history", "Compare current and previous Redwood studio locations.", [5, 6, 7], [], 5),
    ("history", "What was the earlier Canyon level?", [22], [], 5),
    ("history", "主楼门禁时间历史记录", [16, 17], [], 5),
    ("control", "When does Nightfall operate the shuttle?", [26], [], 5),
    ("control", "Who is the Olive shift lead?", [20, 21], [], 5),
    ("control", "What is the Sparrow status?", [24, 25], [], 5),
    ("control", "What is the current Canyon level?", [23], [22], 5),
    ("control", "Who is the ceramics workshop host?", [34], [33], 5),
    ("prose", "Where is the Moss Hall venue?", [28], [27], 5),
    ("prose", "Can Beryl accept packages?", [30], [29], 5),
]


def run(mode):
    with MemoryBook(":memory:", segmentation=mode) as book:
        for i, (day, text) in enumerate(NOTES):
            book.ingest(dict(project="team", session_id=str(i), title="Record",
                             task_title="Record", created_at=f"2026-05-{day:02d}",
                             messages=[{"role": "user", "content": text}]))
        records = {}
        for policy, lookup in (("native", MemoryBook.recall), ("snapshot", current_snapshot.recall),
                               ("facts", fact_recall.recall)):
            summary, failures = {}, []
            for i, (group, query, need, avoid, limit) in enumerate(PROBES):
                result = lookup(book, query, project="team", budget_chars=2400,
                                limit=limit, use_cache=False)
                visible = set()
                context = result["context"]
                if len(context) > 2400 or len(result["results"]) > limit:
                    raise ValueError("budget violation")
                for hit in result["results"]:
                    ref, = hit["source_refs"]
                    idx = int(ref["session_id"])
                    if (ref["project"] != "team" or hit["text"] != "USER: " + NOTES[idx][1]
                            or hit["text"] not in context or f'[{hit["id"]}]' not in context):
                        raise ValueError("unverified source or context")
                    visible.add(idx)
                passed = (set(need) <= visible and visible.isdisjoint(avoid)
                          if need else not context and not visible)
                counts = summary.setdefault(group, [0, 0])
                counts[0] += passed
                counts[1] += 1
                if not passed:
                    failures.append(dict(probe=i, seen=sorted(visible)))
            records[policy] = dict(passed=len(PROBES) - len(failures), total=len(PROBES),
                                   groups=summary, failures=failures)
    return records


if __name__ == "__main__":
    rows = {mode: run(mode) for mode in ("session", "turn", "adaptive")}
    if all(r == rows["session"] for r in rows.values()):
        rows = {"identical_modes": list(rows), "per_mode": rows["session"]}
    print(json.dumps(rows, indent=2))
