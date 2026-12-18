"""Independent invented histories for the dated activity counter.

All expected counts are written into the scenarios. There is no benchmark
input, reader, label file or API dependency.
"""

from collections import Counter
from datetime import date, timedelta
import json

from activity_tally import tally
from memory_book.calendar_evidence import annotate


START = "2027-12-29"
END = "2028-01-01"


# Each list position represents a separate consecutive source day.
# The first date is Wednesday. A fifth entry arrives after the cutoff.
CASES = [
    ("daily", "practiced cello", "practice cello", (4, 4), [
        "I practiced cello once today.", "I practiced cello once today.",
        "I practiced cello once today.", "I practiced cello once today."]),
    ("echo", "cycled to work", "cycle to work", (2, 3), [
        "I cycled to work once today.", "I cycled to work once yesterday.",
        "I cycled to work twice today.", "Yesterday I cycled to work twice."]),
    ("same_count", "fed the cat", "feed the cat", (3, 6), [
        "Today I fed the cat twice.", "I fed the cat twice today.",
        "I fed the cat twice today.", "I fed the cat twice yesterday."]),
    ("plan", "ran a load", "run a load", (1, 2), [
        "I will run a load tomorrow.", "Maybe I can run a load today.",
        "I did not run a load today.", "I ran a load twice today."]),
    ("later_retraction", "rode the ferry", "ride the ferry", (2, 3), [
        "I rode the ferry twice today.", "Correction: I did not ride the ferry yesterday.",
        "Today, I rode the ferry once.", "I rode the ferry twice today."]),
    ("changed_number", "checked the kiln", "check the kiln", (2, 5), [
        "I checked the kiln four times today.", "Correction: I checked the kiln 3 times yesterday.",
        "I checked the kiln twice today.", "Yesterday I checked the kiln twice."]),
    ("source_cutoff", "used the studio", "use the studio", (1, 1), [
        "I used the studio twice yesterday.", "Any news?", "I used the studio once today.",
        "Busy tomorrow.", "I used the studio once yesterday."]),
    ("inconsistent_amount", "watered the basil", "water the basil", (2, None), [
        "I watered the basil twice today.", "I watered the basil three times yesterday.",
        "I watered the basil once today.", "I watered the basil once yesterday."]),
    ("opposite_claims", "called my sister", "call my sister", (None, None), [
        "I called my sister once today.", "I didn't call my sister yesterday.",
        "I called my sister once today.", "Will she call back?"]),
    ("no_user_evidence", "scanned the shelves", "scan the shelves", (None, None), [
        "If I scanned the shelves yesterday, would it help?",
        'A manual says "I scanned the shelves today."', "Did I scan the shelves yesterday?",
        ("assistant", "I scanned the shelves twice today.")]),
    ("negative_only", "used the printer", "use the printer", (0, 0), [
        "I did not use the printer today.", "I didn’t use the printer today.",
        "I didn't use the printer today.", "I did not use the printer today."]),
    ("weekly_subtotal", "went jogging", "go jogging", (None, None), [
        "I went jogging once today.", "Wet weather.", "It cleared up.",
        "I went jogging three times this week."]),
    ("two_assertions", "baked bread", "bake bread", (3, 4), [
        "I baked bread once today.", "Lovely weather.",
        "I baked bread twice yesterday. Today, I baked bread once!", "The kitchen is quiet."]),
    ("undated_echo", "took a photograph", "take a photograph", (None, None), [
        "I took a photograph.", "My film arrived.", "I took a photograph once today.",
        "Did I take a photograph yesterday?"]),
    ("weekday", "played chess", "play chess", (2, 4), [
        "I played chess three times today.", "I played chess three times last Wednesday.",
        "I played chess once today.", "Yesterday, I played chess once."]),
    ("unspecified_frequency", "walked to campus", "walk to campus", (3, None), [
        "I walked to campus today.", "I walked to campus yesterday.",
        "I walked to campus today.", "I walked to campus today."]),
    ("future_language", "called the workshop", "call the workshop", (1, 1), [
        "I'll call the workshop tomorrow.", "I might call the workshop today.",
        "I called the workshop once today.", "I will call the workshop tomorrow."]),
    ("absolute_dates", "borrowed a camera", "borrow a camera", (2, 2), [
        "Nothing new.", "I borrowed a camera once on 2027-12-29.",
        "On 2027-12-31, I borrowed a camera once.", "No updates."]),
    ("extra_modifier", "visited the library", "visit the library", (1, 1), [
        "I brought a bag.", "Ready.", "I visited the library once yesterday after lunch.",
        "They have great books."]),
    ("mixed_quoted_message", "helped at the shelter", "help at the shelter", (1, 1), [
        "The weather was nice.", 'The sign said "Welcome". I helped at the shelter once today.',
        "I am free this weekend.", "Happy new year!"]),
]


def build(rows):
    out = []
    for i, row in enumerate(rows):
        role, body = row if isinstance(row, tuple) else ("user", row)
        out.append(dict(date=(date.fromisoformat(START) + timedelta(days=i)).isoformat(),
                        turns=[dict(role=role, content=body)]))
    return out


def baseline(history, past, base):
    """Existing date hints, plus a transparent distinct-day counting rule."""
    days = set()
    for i, j, _, _, day, _ in annotate(history, END):
        source = history[i]
        text = source["turns"][j]["content"].casefold()
        if (past in text or base in text) and source["date"] <= END and START <= day <= END:
            days.add(day)
    count = len(days) if days else None
    return count, count


def compare():
    counts = {"before": Counter(), "after": Counter()}
    changes = Counter()
    cases = []
    for name, past, base, expected, rows in CASES:
        history = build(rows)
        assert len(history) >= 4
        before = baseline(history, past, base)
        result = tally(history, past, base, as_of=END, since=START)
        after = result.day_count, result.occurrences
        for label, output in (("before", before), ("after", after)):
            counter = counts[label]
            counter["exact_active_days"] += int(expected[0] == output[0])
            counter["exact_occurrences"] += int(expected[1] == output[1])
            counter["both_exact"] += int(expected == output)
            counter["unwarranted_numeric_outputs"] += sum(
                wanted is None and value is not None for wanted, value in zip(expected, output))
            counter["unanswered_known_values"] += sum(
                wanted is not None and value is None for wanted, value in zip(expected, output))
        changes[("both_wrong", "gained", "lost", "both_correct")[
            2 * int(before == expected) + int(after == expected)]] += 1
        cases.append(dict(scenario=name, expected=expected, before=before, after=after))
    return dict(histories=len(cases), counts=counts, paired_both_exact=changes, cases=cases)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, sort_keys=True))
