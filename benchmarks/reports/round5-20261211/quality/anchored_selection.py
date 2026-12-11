"""Optional original-source anchors from an independent native retrieval rank.

This selector consumes ordered source coordinates only. It cannot access
questions, benchmark identifiers, categories, answers or evidence annotations.
The full hybrid prefix is preserved except for a predeclared tail budget.
"""
from __future__ import annotations


def select_anchored(hybrid, native, *, native_anchors: int, limit: int = 10):
    if type(native_anchors) is not int or native_anchors not in (0, 1, 2, 3):
        raise ValueError("native_anchors must be one of the predeclared values")
    if type(limit) is not int or not 0 <= limit <= 10:
        raise ValueError("limit must be an integer between zero and ten")
    lists = []
    for values in (hybrid, native):
        coordinates = [tuple(value) for value in values]
        if any(len(value) != 2 or any(type(x) is not int or x < 0 for x in value)
               for value in coordinates):
            raise ValueError("source coordinates must be nonnegative integers")
        if len(set(coordinates)) != len(coordinates):
            raise ValueError("duplicate source coordinates")
        lists.append(coordinates)
    hybrid, native = lists
    if not limit:
        return []
    prefix = max(min(5, limit), limit - native_anchors)
    selected = list(hybrid[:prefix])
    for coordinate in [*native[:native_anchors], *hybrid, *native[:native_anchors]]:
        if coordinate not in selected and len(selected) < limit:
            selected.append(coordinate)
    return selected
