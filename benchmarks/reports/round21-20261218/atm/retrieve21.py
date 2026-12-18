"""Extend the public retrieval policy with visit boundaries and ordinal day anchors."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

import numpy as np

REPORTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPORTS / 'round20-20261218' / 'atm'))
import retrieve20 as old
from events import intent, lexical, minutes, order, support


def signals(texts, queries, cities, base):
    ts = minutes(texts)
    days = ts // 1440
    media = np.array([s.startswith('Type: ') for s in texts])
    video = np.array([s.startswith('Type: video') for s in texts])
    slides, badges, travel, receipts = old.matches([
        r'slides?|diagrams?|research|lecture|presentation|graphs?|projection|presenting|projector|equation|scientific|projected',
        r'badge|lanyard|identification|conference pass|name tag|nametag|credential',
        r'flight|airport|board\w*|depart\w*|arriv\w*|airplane|airline|itinerary|terminal|check[- ]?in',
        r'receipt|ticket|invoice|fare|passenger|baggage',
    ], [s.split('\nOCR:')[0] for s in texts]).T
    keyed = [old.named(q) for q in queries]
    wanted = set().union(*keyed)
    postings, places = defaultdict(list), defaultdict(list)
    for j, (s, city) in enumerate(zip(texts, cities, strict=True)):
        for word in wanted.intersection(old.tokens(s)):
            postings[word].append(j)
        for word in wanted.intersection(old.tokens(city)):
            places[word].append(j)
    home = Counter(s for s in cities if s).most_common(1)
    away = media & (np.asarray(cities) != (home[0][0] if home else ''))
    transit, ticket, flight = old.matches([
        r'passport|flight|boarding|ticket|airplane|aerial|runway|airport|luggage|traveler|station|terminal',
        r'receipt|ticket|invoice|flight|passenger|baggage|departure|arrival',
        r'flight|boarding|airline|plane|airplane|airway|airport|tarmac|aviation|airlines|terminal|cabin|luggage|passenger|baggage|departures?|arrivals?',
    ], [s.split('\nOCR:')[0] for s in texts]).T
    out = np.zeros((12, len(queries), len(texts)), np.float32)
    for i, query in enumerate(queries):
        def ask(pattern):
            return bool(old.group(pattern).search(query))

        best = np.argmax(base[i])
        day = days[best]
        place, explicit = np.zeros((2, len(ts)), bool)
        for word in sorted(keyed[i]):
            if 1 <= len(places[word]) <= 800:
                place[places[word]] = True
            if 1 <= len(postings[word]) <= 800:
                explicit[postings[word]] = True

        # When a name occurs in correspondence only, seek media in a nearby window.
        if (1 <= explicit.sum() <= 8 and not (media & explicit).any()
                and ask('images?|photos?|pictures?|videos?|media|visit|during|together')):
            nearby = np.min(abs(days[:, None] - days[explicit]), axis=1) <= 3
            out[0, i] = (nearby & media) | explicit
        # Look for distinct event credentials, not necessarily a lecture.
        if (ask('conferences?|symposia|conventions?|workshops?') and
                ask('all|attended|each|every|how many') and
                not ask('talks?|slides?|lectures?|presentations?|posters?')):
            out[1, i] = media & badges
        if (ask('videos?|motion|footage|time[- ]?lapse') and ask('day|date|when')
                and not ask('images?|photos?|pictures?') and video[best]):
            out[2, i] = video & (days == day)
        if ask('before|after|earlier|later') and ask(old.ACTIVITY[2]+'|'+old.ACTIVITY[3]):
            out[3, i] = (abs(ts-ts[best]) <= 12 * 60) & (travel | receipts)
        # A first/last request refers to active days. A sparse setup day can be noisy.
        if (ask('slides?|presentations?|papers?|talks?|lectures?|posters?') and
                ask('list|during|first|second|last|all') and media[best]):
            local = media & slides & (abs(days-day) <= 4)
            counts = Counter(days[local])
            threshold = max(3, max(counts.values(), default=0) / 3)
            candidates = sorted(d for d, n in counts.items() if n >= threshold)
            if candidates:
                if ask('first'):
                    day = candidates[0]
                elif ask('last'):
                    day = candidates[-1]
                elif ask('second') and len(candidates) > 1:
                    day = candidates[1]
                out[4, i] = local & (days == day)
        # Include arrival and departure evidence for each matching visit.
        if place.any() and ask('duration|days?|long|cities|places|locations|countries'):
            selected = np.flatnonzero(place)
            selected = selected[np.argsort(ts[selected], kind='stable')]
            bouts = np.split(selected, np.flatnonzero(np.diff(days[selected]) > 3) + 1)
            for b in bouts:
                if len(b) < 2:
                    continue
                out[5, i, b[[0, -1]]] = 1
                edge = (days >= days[b[0]]-5) & (days < days[b[0]])
                out[6, i] += edge * (~media) * travel
        if ask('nights?') and ask(r'stay|stayed|book\w*|how many'):
            out[7, i] = (~media) & old.matches([old.ACTIVITY[0]], texts)[:, 0]
        # Travel references can predate an excursion. Identify the closest
        # cluster from city metadata and favor related transit evidence.
        geo = ask('cities|locations|countries')
        if (ask(r'days?|duration|cities|locations|travel\w*') and not ask('nights?')
                and (geo or ask('duration|departure|arrive|arrival'))):
            anchor_day = days[best]
            anchors = np.flatnonzero(away & (abs(days-anchor_day) <= 60))
            if len(anchors):
                seq = anchors[np.argsort(ts[anchors], kind='stable')]
                groups = np.split(seq, np.flatnonzero(np.diff(days[seq]) > 5) + 1)
                nearest = min(groups, key=lambda b: np.min(abs(days[b]-anchor_day)))
                beg, end = days[nearest[0]], days[nearest[-1]]
                if geo:
                    out[8, i] = (days >= beg) & (days <= end) & media & transit
                if ask('duration|departure|arrive|arrival'):
                    out[9, i] = (days >= beg-30) & (days < beg) & (~media) & ticket
        if place.any() and ask('cities|places|locations|countries|days?'):
            chosen = np.flatnonzero(place)
            seq = chosen[np.argsort(ts[chosen], kind='stable')]
            for b in np.split(seq, np.flatnonzero(np.diff(days[seq]) > 3) + 1):
                if len(b) < 2:
                    continue
                if ask('stay|stayed|staying'):
                    before = (days >= days[b[0]]-5) & (days <= days[b[0]])
                    out[10, i] += before * (~media) * (ticket | flight)
                if geo:
                    freq = Counter(cities[j] for j in b)
                    out[11, i, b] = [1 / freq[cities[j]] for j in b]
    return out


def rerank(scores, times):
    proximity = support(scores, times, k=3, width=15)
    ranking = np.asarray(order(scores + 1.75 * proximity))
    head = ranking[:, :10]
    direct = np.take_along_axis(scores + .30 * proximity, head, axis=1)
    ranking[:, :10] = np.take_along_axis(head, np.argsort(-direct, axis=1, kind='stable'), axis=1)
    return ranking.tolist()


def combine(texts, queries, cities, lexical_scores, vectors):
    n = len(queries)
    if vectors.shape != (n + len(texts), 384) or not np.isfinite(vectors).all():
        raise ValueError("unexpected embeddings")
    sim = vectors[:n] @ vectors[n:].T
    times = minutes(texts)
    base = (.25 * lexical_scores + intent(texts, queries) + 15 * sim
            + .75 * old.baseline.modality(texts, queries)
            + .35 * old.baseline.coverage(texts, queries) + old.baseline.topics(texts, queries))
    for signal, weight in zip(old.calendar_scores(texts, queries, cities),
                              [.5, 1, 1, 2, 1, 2, 2, -3, 1, 3], strict=True):
        base += weight * signal
    previous = rerank(base, times)
    for signal, weight in zip(signals(texts, queries, cities, base),
                              [4, 2, 6, 6, 3, 3, 3, 2, 2, 4, 4, 2], strict=True):
        base += weight * signal
    return {'round20': previous, 'candidate': rerank(base, times)}


def rank(texts, queries, cities, model_dir):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    from embeddings import encode, inputs
    lexical_scores, _ = lexical(texts, queries)
    return combine(texts, queries, cities, lexical_scores, encode(inputs(texts, queries), model_dir))


if __name__ == '__main__':
    json.dump(rank(*json.load(sys.stdin), Path(sys.argv[1])), sys.stdout)
