"""A second invented suite written after the counter was finalized.

Use the existing transparent date baseline and the same four-day range.
Two natural-language cases deliberately exceed the documented grammar.
"""

from collections import Counter
import json

from activity_tally import tally
from compare import START, END, build, baseline


CASES = [
    ("late_day_update", "rolled dice", "roll dice", (2, 6), [
        "I rolled dice 3 times today.", "Yesterday, I rolled dice three times!",
        "Correction: I rolled dice twice two days ago.", "I rolled dice four times today."]),
    ("negative_part", "checked the meter", "check the meter", (None, None), [
        "The meter works.", "I did not check the meter today at 10:00.",
        "The wire is intact.", "I can check the meter tomorrow."]),
    ("multiple_windows", "packed a box", "pack a box", (1, None), [
        "No supplies.", "I packed a box twice today before dinner.",
        "I packed a box twice yesterday after dinner.", "Tomorrow is delivery day."]),
    ("speaker_isolation", "played the flute", "play the flute", (1, 2), [
        ("assistant", "I played the flute once today."),
        'The coach said "I played the flute yesterday."',
        "I played the flute twice today.", "Yesterday, I played the flute twice."]),
    ("cross_year", "gave a tour", "give a tour", (3, 6), [
        "I gave a tour once today.", "Yesterday I gave a tour once.",
        "I gave a tour three times today.", "I gave a tour twice today after breakfast."]),
    ("ambiguous_frequency", "walked by the pier", "walk by the pier", (2, None), [
        "I walked by the pier once today.", "I walked by the pier yesterday.",
        "I walked by the pier today.", "I did not walk by the pier today."]),
    ("no_direct_report", "wrote to the mayor", "write to the mayor", (None, None), [
        "I hope to write to the mayor today.", "I could write to the mayor tomorrow.",
        "Did I write to the mayor yesterday?", "If I wrote to the mayor today, would it help?"]),
    ("unresolved_revision", "bought a stamp", "buy a stamp", (None, None), [
        "I bought a stamp once today.", "I did not buy a stamp yesterday.",
        "I bought a stamp twice today.", "The shop is closing."]),
    ("multiple_turns", "tested the pump", "test the pump", (3, 7), [
        "I tested the pump twice today.", "I tested the pump 3 times today.",
        "A note. I tested the pump twice today. Thanks!", "I tested the pump twice yesterday."]),
    ("correction_without_recount", "called the bank", "call the bank", (1, None), [
        "I called the bank twice today.", "Correction: I called the bank yesterday.",
        "I did not call the bank today.", "I might call the bank tomorrow."]),
    ("spelled_month", "opened the greenhouse", "open the greenhouse", (1, 1), [
        "Stormy morning.", "I opened the greenhouse once on December 29, 2027.",
        "The weather has improved.", "Plants are dry."]),
    ("conjunction", "submitted a drawing", "submit a drawing", (2, 2), [
        "I have paper.", "Drawing started.", "New pencils.",
        "I submitted a drawing once yesterday and I submitted a drawing once today."]),
]


def run():
    results = []
    counts = {"before": Counter(), "after": Counter()}
    for case, past, base, expected, rows in CASES:
        history = build(rows)
        old = baseline(history, past, base)
        result = tally(history, past, base, since=START, as_of=END)
        new = result.day_count, result.occurrences
        for method, output in (("before", old), ("after", new)):
            counts[method]["both_exact"] += int(expected == output)
            counts[method]["exact_active_days"] += int(expected[0] == output[0])
            counts[method]["exact_occurrences"] += int(expected[1] == output[1])
            counts[method]["unwarranted_numeric_outputs"] += sum(
                a is None and b is not None for a, b in zip(expected, output))
        results.append(dict(scenario=case, expected=expected, before=old, after=new))
    return dict(histories=len(results), counts=counts, cases=results)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
