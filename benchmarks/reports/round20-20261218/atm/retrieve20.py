"""Offline retrieval using related activities, dates and conference neighborhoods."""
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys

import numpy as np

REPORTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPORTS / 'round19-20261218' / 'atm'))
import retrieve19 as baseline
from events import intent, lexical, minutes, order, support

def tokens(s):
    return re.findall(r'[a-z0-9]+',s.casefold())


def named(query):
    avoid = {"today", "help", "which", "this", "remember", "name", "what",
             "where", "during", "after", "can", "when", "before", "how", "show", "list",
             "what", "was", "provide", "find", "give", "please", "the", "tell", "did",
             "email", "photos", "images", "could", "look", "retrieve", "ids", "what"}
    return {w.casefold() for w in re.findall(r'\b[A-Z][A-Za-z0-9]{2,}\b', query)
            if w.casefold() not in avoid}


def group(a):
    return re.compile(r'\b(?:' + a + r')\b',re.I)

ACTIVITY = (
    r"hotels?|hostels?|accommodation|resort|check[- ]?in|lodging|inn|suite|room|beds?|stay(?:ed|ing)?|nights?",
    r"lunch|dinner|meal[s]?|breakfast|cafe|restaurant|eating|food|dining|brunch|dish(?:es)?|buffet|salad|sandwich|sushi|noodles?|soup|rice|platter",
    r"airport|airlines?|travel(?:led)?|departures?|arrivals?|boarding|flight|transport|tickets?|station|arrived|passport",
    r"taxi|cabs?|uber|fare|driver|rides?|rideshare|meter",
    r"shops?|stores?|bought|retail|receipt|purchases?|paid|payment|invoice|shopping|bill|spend|cost|pay|price|spent",
    r"conference|lecture|poster|symposium|session|workshop|convention|research|academic|presentation|talk",
    r"identification|lanyard|badge[s]?|card|credentials?|pass|ID|nametag",
    r"presentation|talk|poster|slides?|projector|projected|papers?|inference|research|diagrams?|presentation",
    r"kitten|cats?|feline|kitty",
    r"dogs?|pupp(?:y|ies)|canine",
    r"peek(?:ing|s)?|sneak(?:ing|y)|hiding|hidden|crouch(?:ing|ed)|partially|concealed",
    r"video|motion|timelapse|footage|clip|recording",
    r"weather|cloudy|hail|rain|hailstorm|rainy|storm|snow",
    r"bridge|bridges|suspension",
    r"receipt|total|price|currency|paid|pay|spent|transaction|spending|expense|reimburs\w*|invoice|payment|cost|purchase",
    r"booking|itinerary|reservations?|dates?|days|stay|nights|duration|departure|arrival|checkin|checkout"
)

CONCEPTS = (
    (r"hotel|hotels|accommodation|lodging|stay(?:ed|ing)?|nights?",r"hotel|hostel|resort|inn|suite|lobby|lodge|hotelroom|accommodation|room|check[- ]?in|breakfast|bedroom|bathroom"),
    (r"food|lunch|dinner|breakfast|meals?|dish|dining|restaurant", ACTIVITY[1]),
    (r"travel\w*|airport|dates?|departure|flight|fly|arrival|arrived|duration|cities|countries|nights?|stayed",ACTIVITY[2]),
    (r"taxi|fare|cab|uber|rides?",ACTIVITY[3]),
    (r"payment|bill|spend|cost|pay|paid|spent|reimburs\w*", ACTIVITY[-2]),
    (r"conference|convention|seminar|badge[s]?|lanyard", r"lanyard|nametag|badges?|conference pass|registration desk|credential"),
    (r"papers?|slides?|presentations?|talk|lecture",r"diagrams?|slides?|research|projector|graphs?|projection|presenting|equation|screen|scientific|models?|presentation"),
    (r"hidden|hiding|sneak\w*|peek\w*", ACTIVITY[10]),
    (r"weather|hail\w*|rain\w*|storm\w*|outdoors?", ACTIVITY[12]),
    (r"bridges?|suspension", ACTIVITY[13]),
    (r"tea|coffee|cafe|café|drinks?|juice|cup|milk", r"tea|coffee|caf[eé]|drinks?|cup|milk|shop|juice|snack|boba|beverage|straw")
)

def matches(patterns, texts):
    rules = [group(p) for p in patterns]
    return np.asarray([[bool(rule.search(s)) for rule in rules] for s in texts])


def calendar_scores(texts, queries, cities):
    """Learn lexical associations from the supplied collection, never target labels."""
    n = len(texts)
    if n != len(cities) or any(type(x) is not str for x in texts + queries + cities):
        raise ValueError("unaligned text and city fields")
    times = minutes(texts)
    days = times // 1440
    years = np.array([date.fromordinal(d).year if d else 0 for d in days])
    media = np.array([s.startswith('Type: ') for s in texts])
    video = np.array([s.startswith('Type: video') for s in texts])
    # Use the most frequent city as a home proxy only for travel associations.
    common = Counter(s for s in cities if s).most_common(1)
    away = media & (np.array(cities) != (common[0][0] if common else ""))
    keys = [named(q) for q in queries]
    wanted = set().union(*keys)
    postings = defaultdict(list)
    for j, text in enumerate(texts):
        for word in wanted.intersection(tokens(text)):
            postings[word].append(j)
    feats = matches(ACTIVITY, texts)
    rates = feats.mean(axis=0)
    concepts = matches([a for a, _ in CONCEPTS], queries)
    detail = matches([b for _, b in CONCEPTS], [s.split('\nOCR:')[0] for s in texts])
    companions = matches([r'kitten|cats?|kitty|feline', r'dogs?|puppies|puppy|canine',
                          r'children|child|baby|toddler'], texts)
    # Separate channels make the ordering of floating point operations explicit.
    signals = np.zeros((10, len(queries), n), dtype=np.float32)
    for i, query in enumerate(queries):
        cue = np.array([bool(group(p).search(query)) for p in ACTIVITY])
        activity = feats[:, cue].sum(axis=1)
        related = detail[:, concepts[i]].sum(axis=1)
        explicit = [int(y) for y in re.findall(r'\b(?:19|20)\d\d\b', query)]
        allowed = (np.isin(years, explicit)
                   if explicit and not group('today|now').search(query) else (days > 0))
        if explicit and not group('today').search(query):
            signals[2, i] = np.isin(years, explicit)

        rare = np.zeros(n, bool)
        entity = np.zeros(n, bool)
        exact = np.zeros(n, bool)
        event = np.zeros(n, bool)
        companion = group('he|she|his|her|him|their|them|with me|together').search(query)
        for word in sorted(keys[i]):
            hits = postings[word]
            if not hits:
                continue
            if len(hits) < 400:
                entity[hits] = True
            if len(hits) < 80:
                rare[hits] = True
            if len(hits) < 8:
                exact[hits] = True
            if 2 <= len(hits) <= 40 and companion:
                count = companions[hits].sum(axis=0)
                use = (count >= 2) & (count / len(hits) > companions.mean(axis=0) * 3)
                signals[9, i] += companions[:, use].sum(axis=1)
            # Match acronym-like tokens. Derive the date from nearby records.
            if len(hits) <= 300 and len(word) >= 4 and any(
                sum(c.isupper() for c in term) >= 2
                for term in re.findall(r'\b\w+\b', query) if term.casefold() == word
            ):
                event[hits] = True
        if entity.any():
            scope = rare if rare.any() else entity
            if explicit and not group('today').search(query):
                scoped = scope & np.isin(years, explicit)
                if scoped.any():
                    scope = scoped
            local = scope & media
            anchors = np.unique(times[(local if local.any() else scope) & (times > 0)])
            if len(anchors):
                ix = np.searchsorted(anchors, times)
                gap = np.minimum(abs(times - anchors[(ix - 1).clip(min=0)]),
                                 abs(times - anchors[ix.clip(max=len(anchors)-1)]))
                signals[0, i] = np.exp(-gap / 240) * activity
            if 2 <= rare.sum() <= 60:
                freq = feats[rare].mean(axis=0)
                use = ((freq - rates) / np.sqrt(rates + .02) > .65) & (freq >= .35) & ~cue
                if use.any():
                    signals[1, i] = feats[:, use].mean(axis=1)
        if group(r'images?|videos?|photos?|pictures?|media|captures?|captured|took|seen|recall|show').search(query):
            signals[3, i] = related * media
        if exact.any():
            signals[4, i] = exact
            signals[4, i] += np.isin(days, days[exact]) * (related > 0)
        # Anchor multi-day events at the day with the densest five-day window.
        centers = days[event & media & allowed]
        if len(centers):
            count = Counter(centers)
            chosen = max(sorted(count), key=lambda d: sum(count[x] for x in range(d-2, d+3)))
            signals[5, i] = (np.abs(days - chosen) <= 4) * (1 + related) * media
            signals[6, i] = (np.abs(days - chosen) <= 14) * away * detail[:, 2]
        photo = bool(group(r'images?|photos?|photographs?|pictures?').search(query))
        film = bool(group(r'videos?|time[- ]?lapse|footage').search(query))
        if film:
            signals[7 if photo else 8, i] = video
    return signals


def combine(texts, queries, cities, lexical_scores, vectors):
    n = len(queries)
    if vectors.shape != (n + len(texts), 384) or not np.isfinite(vectors).all():
        raise ValueError('unexpected embeddings')
    sim = vectors[:n] @ vectors[n:].T
    times = minutes(texts)
    base = (.25 * lexical_scores + intent(texts, queries) + 15 * sim
            + .75 * baseline.modality(texts, queries)
            + .35 * baseline.coverage(texts, queries) + baseline.topics(texts, queries))
    old = baseline.select(base, times)
    for signal, weight in zip(calendar_scores(texts, queries, cities),
                              [.5, 1, 1, 2, 1, 2, 2, -3, 1, 3], strict=True):
        base += weight * signal
    proximity = support(base, times, k=3, width=15)
    ranking = np.asarray(order(base + 1.75 * proximity))
    head = ranking[:, :10]
    direct = np.take_along_axis(base + .30 * proximity, head, axis=1)
    ranking[:, :10] = np.take_along_axis(head, np.argsort(-direct, axis=1, kind='stable'), axis=1)
    return {'round19': old, 'candidate': ranking.tolist()}


def rank(texts, queries, cities, model_dir):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    from embeddings import encode, inputs
    lexical_scores, _ = lexical(texts, queries)
    return combine(texts, queries, cities, lexical_scores, encode(inputs(texts, queries), model_dir))


if __name__ == '__main__':
    json.dump(rank(*json.load(sys.stdin), Path(sys.argv[1])), sys.stdout)
