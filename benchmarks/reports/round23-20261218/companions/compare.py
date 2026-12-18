"""Deterministic synthetic activity histories derived from a contact ledger.

The shared-activity records predate their textual rendering. Nothing from
an external corpus, previous reader, model judge or answer key is loaded.
"""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import re

from companions import companions


ACTIONS = [("made tea", "make tea"), ("visited the garden", "visit the garden"),
           ("rode bikes", "ride bikes"), ("had lunch", "have lunch")]
PEOPLE = [("Evelyn", "Evie"), ("Mina", "Min"), ("Daniel", "Dan"),
          ("Renée", "Ren"), ("Patrick", "Pat"), ("Kenji", "Ken")]
NAMES = {surface: str(i) for i, pair in enumerate(PEOPLE) for surface in pair}
STYLES = ("clean", "other_speakers", "quoted_plans", "correction",
          "declared_paraphrase", "ambiguous_day")


def synthetic(i, style):
    random = Random(20031 + i)
    when = date(2019, 1, 1) + timedelta(days=37 * i)
    if style == "ambiguous_day":
        when = when.replace(day=10)
    speaker = "caller"
    people = random.sample(list(range(len(PEOPLE))), 5)
    a, b, c, other, bystander = map(str, people)
    act, bare = ACTIONS[i % len(ACTIONS)]
    underlying = {(0, a), (0, b), (1, b), (2, c)}
    # All transformations except ambiguity have a known final set.
    if style == "correction":
        underlying.remove((0, a))
    expected = tuple(sorted({who for _, who in underlying}))
    if style == "ambiguous_day":
        expected = None  # No date establishes if a fourth person counts.
    reference = tuple(sorted(((when + timedelta(days=offset)).isoformat(), who)
                             for offset, who in underlying))
    names = {k: PEOPLE[int(k)][random.randrange(2)] for k in (a, b, c, other, bystander)}
    alias = next(v for v in PEOPLE[int(a)] if v != names[a])
    sessions = []

    def add(offset, text, who=speaker, role="user"):
        sessions.append({"date": (when + timedelta(days=offset)).isoformat(),
                         "turns": [{"role": role, "speaker": who, "content": text}]})

    add(0, f"I {act} with {names[b]} & {names[a]} today.")
    add(1, f"Yesterday, {alias} and I {act}.")
    add(2, f"{names[b]} and I {act} yesterday.")
    if style == "declared_paraphrase":
        add(2, f"Today I got together with {names[c]} and we {act}.")
    else:
        add(2, f"I {act} with {names[c]} today.")
    add(3, f"I {act} with {names[b]} two days ago.")
    add(3, f"I {act} with {names[other]} today.", role="assistant")
    if style == "other_speakers":
        add(1, f"I {act} with {names[bystander]} today.", who="guest")
        add(1, f"I {act} with {names[other]} today.", who=None)
    elif style == "quoted_plans":
        add(1, f'“I {act} with {names[bystander]} today.”')
        add(1, f"If I {act} with {names[other]} tomorrow, would it work?")
    elif style == "correction":
        add(3, f"Correction: I didn't {bare} with {alias} three days ago.")
    elif style == "ambiguous_day":
        add(3, f"I {act} with {names[other]} this month.")
    random.shuffle(sessions)
    return sessions, expected, reference, speaker, act, bare, when.isoformat(), (when + timedelta(days=3)).isoformat()


def mention_union(sessions, owner, action):
    # Same alias directory, activity and authorized scope as the candidate.
    contacts = set()
    for session in sessions:
        for row in session["turns"]:
            body = row["content"]
            if row["role"] == "user" and (owner is None or row["speaker"] == owner) and action in body:
                contacts.update(identity for token, identity in NAMES.items()
                                if re.search(r"\b" + re.escape(token) + r"\b", body))
    return tuple(sorted(contacts))


def run():
    expected_hash = Path("freeze.sha256").read_text().split()[0]
    if sha256(Path("companions.py").read_bytes()).hexdigest() != expected_hash:
        raise RuntimeError("counter differs from the frozen version")
    breakdown = {}
    total = Counter()
    for style in STYLES:
        rows = Counter()
        for i in range(36):
            sessions, gold, dates, owner, past, base, first, last = synthetic(i, style)
            before = mention_union(sessions, None, past)
            scoped = mention_union(sessions, owner, past)
            report = companions(sessions, owner, past, base, NAMES, since=first, as_of=last)
            rows["default_exact"] += int((report.people if report.certain else None) == gold)
            report = companions(sessions, owner, past, base, NAMES, since=first, as_of=last,
                                introductions=["got together with"])
            proposal = report.people if report.certain else None
            rows["histories"] += 1
            rows["all_user_union_exact"] += int(before == gold)
            rows["owner_union_exact"] += int(scoped == gold)
            rows["attributed_exact"] += int(proposal == gold)
            if gold is not None:
                rows["known"] += 1
                rows["attributed_person_dates_exact"] += int(report.certain and report.person_days == dates)
            else:
                rows["unresolved"] += 1
                rows["unwarranted_count"] += int(report.count is not None)
            for ref in report.citations:
                row = sessions[ref.session]["turns"][ref.turn]
                assert row["speaker"] == owner and row["role"] == "user"
                assert 0 <= ref.start < ref.end <= len(row["content"])
        breakdown[style] = dict(rows)
        total.update(rows)
    return dict(experiment="synthetic", totals=dict(total), families=breakdown)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
