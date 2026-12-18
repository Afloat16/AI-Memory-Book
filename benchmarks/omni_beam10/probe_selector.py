"""Offline generated long archive. These are source tests, never QA scores."""
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json

if __package__:
    from .selector import MAX_BYTES, Selector
else:
    from selector import MAX_BYTES, Selector


MATERIALS = ("cedar", "porcelain", "canvas", "wax", "linen", "glass", "wool", "zinc",
             "slate", "marble", "ceramic", "iron", "bronze", "oak", "clay", "steel",
             "bamboo", "wicker", "aluminium", "leather")
GOODS = ("carpet", "cabinet", "couch", "stool", "table", "pillow", "basket", "hat")
COLORS = ("blue", "green", "orange", "yellow", "pink", "black")


def generate():
    dates, sessions, tests = [], [], []
    for sid in range(100):
        day = datetime(2024, 1, 1) + timedelta(days=sid)
        dates.append(day.strftime("%Y/%m/%d (%a) %H:%M"))
        session = []
        for i in range(100):
            good = GOODS[(sid + i) % len(GOODS)]
            color = COLORS[(sid + 3 * i) % len(COLORS)]
            item = f"I bought a {color} {good} for apartment {i}. "
            question = item + ("Would the lighting and decor work with my updated dinner plans? " * 6)
            answer = (f"A {color} {good} may work with warm overhead lighting. "
                      "Consider a second arrangement before deciding. " * 40)
            session.extend([dict(role="user", content=question), dict(role="assistant", content=answer)])
        sessions.append(session)
    for i, material in enumerate(MATERIALS):
        sid, pos = i * 3, 2 * (10 + i)
        statements = [
            f"My {material} workshop originally used a violet badge.",
            f"I changed the badge of my {material} workshop to gold.",
            f"The final {material} badge is ruby. The previous design was cancelled.",
        ]
        targets = []
        for j, text in enumerate(statements):
            slot = sid + 15 * j
            sessions[slot][pos]["content"] = text
            sessions[slot][pos + 1]["content"] = f"Understood, a new design for {material}."
            targets.append((dates[slot], pos + 1, text))
        tests.append((f"How did the {material} workshop badge change over time?", targets))
    return sessions, dates, tests


def main():
    sessions, dates, tests = generate()
    selector = Selector(sessions, dates)
    counts = defaultdict(int)
    digest = sha256()
    try:
        for question, targets in tests:
            lines = selector.search(question)
            data = "\n".join(lines).encode()
            if len(data) > MAX_BYTES:
                raise AssertionError("size overrun")
            counts["bytes"] += len(data)
            counts["max_bytes"] = max(counts["max_bytes"], len(data))
            digest.update(sha256(data).digest())
            rows = [json.loads(line) for line in lines]
            actual = [(row["date"], turn["turn"], turn["content"])
                      for row in rows for turn in row["turns"] if turn["role"] == "user"]
            kept = [triple for triple in actual if triple in targets]
            counts["source_targets"] += len(targets)
            counts["source_retained"] += len(kept)
            counts["all_in_order"] += int(kept == targets)
    finally:
        selector.close()
    print(json.dumps(dict(messages=sum(map(len, sessions)), blocks=len(sessions),
                          questions=len(tests), digest=digest.hexdigest(), **counts), sort_keys=True))


if __name__ == "__main__":
    main()
