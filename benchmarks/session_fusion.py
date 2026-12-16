"""Fuse two ranked session lists, using only their positions and equality."""


def fuse(personal, native, *, limit=20):
    """Keep the personal leader, then combine agreement with strong solo hits.

    Both inputs are distinct session keys in retrieval order. Deduplicate
    before truncating each list. Stable first appearance breaks ties without
    comparing key values. The smoothing scale grows with the result budget.
    """
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    if not limit:
        return []
    scores = {}
    leader = []
    for position, ranking in enumerate((personal, native)):
        seen = set()
        for key in ranking:
            if key in seen:
                continue
            seen.add(key)
            if position == 0 and len(seen) == 1:
                leader.append(key)
            scores[key] = scores.get(key, 0.0) + 1 / (limit / 4 + len(seen))
            if len(seen) == limit:
                break
    remaining = (key for key in scores if key not in leader)
    return leader + sorted(remaining, key=scores.get, reverse=True)[:limit - len(leader)]


def rerank(personal, native, *, limit=20):
    """Reorder only the primary shortlist, preserving its first hit and set."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    if not limit:
        return []
    primary = {}
    for key in personal:
        primary[key] = None
        if len(primary) == limit:
            break
    primary = list(primary)
    allowed = set(primary)
    combined = fuse(primary, native, limit=limit)
    return list(dict.fromkeys([key for key in combined if key in allowed] + primary))


def backfill(personal, native, *, limit=20):
    """Fill only unused slots with distinct native hits, preserving the reranked prefix."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    if not limit:
        return []
    secondary = {}
    for key in native:
        secondary[key] = None
        if len(secondary) == limit:
            break
    ranked = rerank(personal, secondary, limit=limit)
    return list(dict.fromkeys([*ranked, *secondary]))[:limit]


def retrieve(memory, question, session_ids, *, limit=20, fill=False):
    """Rank an existing SessionMemory. External keys are opaque and may repeat."""
    if len(session_ids) != memory.count:
        raise ValueError("Expected one session ID per input session")
    features = memory.features(question)
    primary = memory.rank(features, {"session1": .25, "window1": .35,
                                     "user1": .2, "bm25": .2})
    ranker = backfill if fill else rerank
    return ranker((session_ids[i] for i in primary),
                  (session_ids[i] for i in memory.native(question)), limit=limit)
