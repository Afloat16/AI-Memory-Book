"""Bounded source-boundary alignment for the unchanged sections-v2 ranker.

Only original text, v2 scores, caller limits and a fixed boundary policy are
used. Source routing, glossary, section scores and nominal window widths stay
unchanged. Every returned interval is a disjoint slice of the original text.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
import re

from benchmarks import amb_sections_v2_provider as previous

_parts = previous._parts
_route = previous._route
_scores = previous._scores


def source_index(text, counter):
    """Retain the original lexical index and add source-only boundary offsets."""
    offsets, blocks = previous._index(text, counter)
    paragraph_chars = {0, len(text)}
    paragraph_chars.update(match.end() for match in re.finditer(r"\n[ \t]*\n+", text))
    sentence_chars = set(paragraph_chars)
    sentence_chars.update(
        match.end()
        for match in re.finditer(r"[.!?;][\"'”’\)\]]*\s+", text)
    )
    length = len(offsets) - 1
    boundaries = {
        "paragraph": tuple(sorted({min(length, bisect_left(offsets, char)) for char in paragraph_chars})),
        "sentence": tuple(sorted({min(length, bisect_left(offsets, char)) for char in sentence_chars})),
    }
    return offsets, blocks, boundaries


def _distance(points, value):
    position = bisect_left(points, value)
    return min((abs(points[i] - value) for i in (position - 1, position) if 0 <= i < len(points)), default=0)


def aligned_start(origin, center, lower, upper, width, points, max_shift):
    """Minimize truncated source units, with the original center still inside.

    Candidate shifts are bounded by a fixed token distance and one quarter of
    the current width. Ties prefer the smallest shift, then the earliest span.
    The original start is always eligible; no score or evaluator label enters.
    """
    if not max_shift or width <= 1:
        return origin
    shift = min(max_shift, width // 4)
    first = max(lower, origin - shift, center - width + 1)
    last = min(upper - width, origin + shift, center)
    if first >= last:
        return origin
    candidates = {origin}
    for target_first, target_last, subtract in ((first, last, 0), (first + width, last + width, width)):
        a, b = bisect_left(points, target_first), bisect_right(points, target_last)
        candidates.update(point - subtract for point in points[a:b])
    return min(
        (start for start in candidates if first <= start <= last),
        key=lambda start: (_distance(points, start) + _distance(points, start + width), abs(start - origin), start),
    )


def windows(text, index, question, k, budget, counter, *, mode, max_shift):
    """Use the original v2 order and packing rule with one bounded start shift."""
    if mode not in ("paragraph", "sentence") or max_shift not in (0, 32, 64, 128):
        raise ValueError("Unknown predeclared boundary policy")
    offsets, blocks, all_boundaries = index
    points = all_boundaries[mode]
    length = len(offsets) - 1
    if not k or not length or not budget or not text.strip():
        return []
    if length <= budget:
        return [(0, len(text))]
    scores = _scores(question, blocks)
    base = previous.baseline
    density = base.DENSITY * min(1, max(0, (length / max(1, budget) - 2) / 2))
    radius = budget / max(1, k)
    ordered = sorted((center, score) for score, center in scores)
    score_points = [center for center, _ in ordered]
    adjusted = []
    for score, center in scores:
        a = bisect_left(score_points, center - radius)
        b = bisect_right(score_points, center + radius)
        local = sum(value * (1 - abs(location - center) / radius) for location, value in ordered[a:b])
        adjusted.append((score + density * local, center))
    centers = [center for _, center in sorted(adjusted, key=lambda value: (-value[0], value[1]))]
    gaps, selected, remaining = [(0, length)], [], budget
    for _ in range(min(k, budget)):
        if not gaps or remaining <= 0:
            break
        target = max(1, (remaining - 3 * (k - len(selected) - 1)) // (k - len(selected)))
        threshold = min(target, max(b - a for a, b in gaps))
        candidate = next(((center, a, b) for center in centers for a, b in gaps
                          if a <= center < b and b - a >= threshold), None)
        if candidate is None:
            a, b = max(gaps, key=lambda gap: gap[1] - gap[0])
            center = (a + b) // 2
        else:
            center, a, b = candidate
        width = min(target, b - a)
        while width:
            origin = max(a, min(center - width // 2, b - width))
            start = aligned_start(origin, center, a, b, width, points, max_shift)
            stop = start + width
            left, right = offsets[start], offsets[stop]
            piece = text[left:right]
            usage = counter.count("\n\n".join([text[x:y] for x, y in selected] + [piece]))
            if not piece.strip():
                width = 0
                break
            if usage <= budget:
                break
            width -= max(1, usage - budget)
        if not width:
            break
        selected.append((left, right))
        remaining = budget - usage
        gaps.remove((a, b))
        gaps.extend((x, y) for x, y in ((a, start), (stop, b)) if x < y)
    return selected
