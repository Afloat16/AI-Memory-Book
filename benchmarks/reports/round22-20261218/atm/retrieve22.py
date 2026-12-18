"""Offline episode-aware reranking of public retrieval candidates."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

REPORTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPORTS / 'round21-20261218' / 'atm'))
import retrieve21 as previous
from retrieve21 import old, signals
from events import intent, lexical, minutes, order, support


def episodes(texts, queries, cities, scores, times):
    """Use the same unlabeled evidence and time context for every question."""
    if scores.shape != (len(queries), len(texts)) or len(texts) != len(cities):
        raise ValueError("unaligned retrieval fields")
    media = np.array([s.startswith('Type: ') for s in texts])
    scenes = [s.split('\nOCR:')[0] for s in texts]
    finance, lodging, stay, credential = old.matches([
        old.ACTIVITY[14], old.CONCEPTS[0][1], old.ACTIVITY[0], old.ACTIVITY[6]
    ], scenes).T
    places = np.asarray(cities)
    days, local = np.divmod(times, 1440)
    overnight = (times > 0) & ((local < 9*60) | (local >= 19*60))
    adjusted = scores.copy()
    for i, query in enumerate(queries):
        def ask(pattern):
            return bool(old.group(pattern).search(query))

        row = scores[i]
        updated = adjusted[i]
        ranked = np.argsort(-row, kind='stable')
        head = ranked[:10]
        photo = ask('images?|photos?|pictures?|photographs?')
        film = ask('videos?|movies?|footage')
        collection = ask('all|every|many|list|different|each|any|show|multiple|including')
        # A request covering both photos and videos may need companion frames.
        # Only the initial scores can seed a burst, preventing chains of votes.
        if photo and film:
            for j in head:
                if media[j] and times[j]:
                    near = media & (times > 0) & (abs(times - times[j]) <= 1)
                    updated[near] = np.maximum(updated[near], .8 * row[j] + .2 * row[near])
        # Session coherence for collections of media or presentations.
        if collection and (ask('images?|photos?|videos?|pictures?|media') or
                           ask(old.CONCEPTS[6][0])):
            dist = np.abs(times[head, None] - times[None, :])
            agreement = np.maximum(1 - dist / 90, 0)
            agreement[times[head] == 0] = 0
            updated += 4 * agreement.mean(axis=0) * (times > 0)
        # When the hits are largely credentials and the request spans events,
        # a second record from the same week is less likely to add an event.
        if (collection and ask('conferences?|workshops?|seminars?|conventions?|symposia')
                and credential[head].mean() >= .5):
            seen = []
            for j in ranked[:100]:
                if not times[j]:
                    continue
                if any(abs(days[j] - d) <= 5 for d in seen):
                    updated[j] -= 3
                else:
                    seen.append(days[j])
        if ask(old.CONCEPTS[0][0]):
            # Separate booking evidence from media documenting the stay.
            if ask(old.ACTIVITY[-1]) and media[head].mean() <= .2:
                updated += 2 * (finance & stay)
            if ask('visit|visits|trip|travel|journey|itinerary|vacation|during'):
                city, count = Counter(places[head]).most_common(1)[0]
                local_stay = media & lodging & (places == city)
                if city and local_stay[head].mean() >= .8:
                    updated += 2 * (media & lodging & overnight)
    return adjusted


def paired(texts, queries, cities, base, times):
    proximity = support(base, times, k=3, width=15)
    original = base + 1.75 * proximity
    adjusted = episodes(texts, queries, cities, original, times)
    ranking = np.asarray(order(adjusted))
    head = ranking[:, :10]
    direct = np.take_along_axis(base + .30 * proximity, head, axis=1)
    ranking[:, :10] = np.take_along_axis(head, np.argsort(-direct, axis=1, kind='stable'), axis=1)
    return {'round21': previous.rerank(base, times), 'candidate': ranking.tolist()}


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
    for signal, weight in zip(signals(texts, queries, cities, base),
                              [4, 2, 6, 6, 3, 3, 3, 2, 2, 4, 4, 2], strict=True):
        base += weight * signal
    return paired(texts, queries, cities, base, times)


def rank(texts, queries, cities, model_dir):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    from embeddings import encode, inputs
    lexical_scores, _ = lexical(texts, queries)
    return combine(texts, queries, cities, lexical_scores, encode(inputs(texts, queries), model_dir))


if __name__ == '__main__':
    json.dump(rank(*json.load(sys.stdin), Path(sys.argv[1])), sys.stdout)
