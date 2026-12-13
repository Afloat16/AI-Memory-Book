"""Two preregistered source-only variable-width policies for legal excerpts.

Source routing, v2 lexical/section scoring, density adjustment and immutable
source slices are retained. Only per-slot budget allocation changes. No IDs,
filenames, labels, gold spans or previous queries enter this module.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
import math
from benchmarks import amb_sections_v2_provider as previous

POLICIES = ("frontload-150", "sqrt-relevance")


def adjusted_scores(question, blocks, length, budget, k):
    scores = previous._scores(question, blocks)
    density = previous.baseline.DENSITY * min(1, max(0, (length / max(1, budget) - 2) / 2))
    radius = budget / max(1, k)
    ordered = sorted((center, score) for score, center in scores)
    points = [center for center, _ in ordered]
    adjusted = []
    for score, center in scores:
        a = bisect_left(points, center - radius)
        b = bisect_right(points, center + radius)
        local = sum(value * (1 - abs(location - center) / radius)
                    for location, value in ordered[a:b])
        adjusted.append((score + density * local, center))
    return sorted(adjusted, key=lambda value: (-value[0], value[1]))


def allocation(policy, usable, slots, selected_count, ranked, gaps):
    """Width from source-only relevance. Fixed bounds preserve all five slots."""
    nominal = max(1, usable // slots)
    if policy == "frontload-150":
        return max(1, int(usable * 1.5 / (slots + .5))) if selected_count == 0 else nominal
    if policy != "sqrt-relevance":
        raise ValueError("Unknown allocation policy")
    # Estimate the next independent excerpt regions from the same relevance
    # list. Nearby anchors within one nominal width do not get extra votes.
    chosen = []
    for score, center in ranked:
        if any(a <= center < b for a, b in gaps) and all(abs(center - c) >= nominal for _, c in chosen):
            chosen.append((max(0.0, score), center))
            if len(chosen) == slots:
                break
    merits = [math.sqrt(score) for score, _ in chosen]
    if not merits or sum(merits) == 0:
        return nominal
    mean = sum(merits) / len(merits)
    factor = min(1.5, max(.75, merits[0] / mean))
    # Keep enough token positions for every remaining output slot.
    return min(max(1, int(nominal * factor)), max(1, usable - (slots - 1)))


def windows(text, index, question, k, budget, counter, *, policy):
    if policy not in POLICIES:
        raise ValueError("Unknown allocation policy")
    if type(k) is not int or type(budget) is not int or k < 0 or budget < 0:
        raise ValueError("Nonnegative integer limits required")
    offsets, blocks = index
    length = len(offsets) - 1
    if not k or not length or not budget or not text.strip():
        return []
    if length <= budget:
        return [(0, len(text))]
    ranked = adjusted_scores(question, blocks, length, budget, k)
    centers = [center for _, center in ranked]
    gaps, selected, remaining = [(0, length)], [], budget
    for _ in range(min(k, budget)):
        if not gaps or remaining <= 0:
            break
        slots = k - len(selected)
        usable = max(1, remaining - 3 * (slots - 1))
        target = allocation(policy, usable, slots, len(selected), ranked, gaps)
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
            start = max(a, min(center - width // 2, b - width))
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
