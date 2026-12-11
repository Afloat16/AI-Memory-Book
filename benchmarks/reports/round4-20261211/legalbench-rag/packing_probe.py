"""Bounded development probes for source-window allocation, with no label input."""
from bisect import bisect_left, bisect_right
import math

from benchmarks import amb_sections_v2_provider as selected

_parts = selected._parts
_route = selected._route
_index = selected._index


def pack(text, index, question, k, budget, counter, *, distance_penalty=0,
         novelty_penalty=0, passage_fraction=1):
    offsets, blocks = index
    length = len(offsets) - 1
    if not k or not length or not budget or not text.strip():
        return []
    if length <= budget:
        return [(0, len(text))]
    k = max(1, math.ceil(k * passage_fraction))
    scores = selected._scores(question, blocks)
    density = selected.baseline.DENSITY * min(1, max(0, (length / max(1, budget) - 2) / 2))
    radius = budget / max(1, k)
    ordered = sorted((center, score) for score, center in scores)
    points = [center for center, _ in ordered]
    adjusted = []
    for score, center in scores:
        a = bisect_left(points, center - radius)
        b = bisect_right(points, center + radius)
        local = sum(value * (1 - abs(location - center) / radius) for location, value in ordered[a:b])
        adjusted.append((score + density * local, center))
    query_terms = set(selected._words(question))
    positions = [block[0] for block in blocks]
    facets = {}
    for _, center in adjusted:
        block = blocks[min(len(blocks) - 1, bisect_left(positions, center))]
        facets[center] = query_terms & block[1].keys()
    gaps, chosen, remaining, centers, covered = [(0, length)], [], budget, [], set()
    for _ in range(min(k, budget)):
        if not gaps or remaining <= 0:
            break
        target = max(1, (remaining - 3 * (k - len(chosen) - 1)) // (k - len(chosen)))
        threshold = min(target, max(b - a for a, b in gaps))
        eligible = []
        for score, center in adjusted:
            for a, b in gaps:
                if a <= center < b and b - a >= threshold:
                    proximity = max((max(0, 1 - abs(center - prior) / (2 * target))
                                     for prior in centers), default=0)
                    redundant = len(facets[center] & covered) / max(1, len(facets[center]))
                    value = score * (1 - distance_penalty * proximity) * (1 - novelty_penalty * redundant)
                    eligible.append((-value, center, a, b))
                    break
        if not eligible:
            a, b = max(gaps, key=lambda gap: gap[1] - gap[0])
            center = (a + b) // 2
        else:
            _, center, a, b = min(eligible)
        width = min(target, b - a)
        while width:
            start = max(a, min(center - width // 2, b - width))
            stop = start + width
            left, right = offsets[start], offsets[stop]
            piece = text[left:right]
            usage = counter.count("\n\n".join([text[x:y] for x, y in chosen] + [piece]))
            if not piece.strip():
                width = 0
                break
            if usage <= budget:
                break
            width -= max(1, usage - budget)
        if not width:
            break
        chosen.append((left, right))
        centers.append((start + stop) / 2)
        covered.update(query_terms & set(selected._words(piece)))
        remaining = budget - usage
        gaps.remove((a, b))
        gaps.extend((x, y) for x, y in ((a, start), (stop, b)) if x < y)
    return chosen
