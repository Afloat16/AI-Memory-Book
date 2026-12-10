"""Post-selection synthetic stress cases for short English notes.

The author knew the algorithm. These examples are neither blinded nor part of
an official test. Run with both subject and identity providers installed.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
from memory_bench.memory import get_memory_provider
from memory_bench.models import Document

NOTES = [
    ("a", "resin_workshop CobaltFin CF lacquer studio Uses the riverside building.", "U", "blue"),
    ("b", "resin_workshop CobaltFin CF lacquer studio Uses the summit building.", "U", "red"),
    ("c", "resin_workshop CobaltFin CF lacquer studio Uses a separate wing.", "V", "blue"),
    ("d", "resin_workshop CobaltFin CF lacquer studio Historical record of the old entrance.", "U", "blue"),
    ("e", "crane_roster north shift relief duty Debating the rotation pattern.", "U", "blue"),
    ("f", "drain_pump_requires_fuse pump fuse water return drain pump requires a fuse.", "U", "blue"),
    ("g", "fuse supplies the cutting bench.", "U", "blue"),
    ("h", "rail_spur route 32 rail yards Goes past the river.", "U", "blue"),
    ("i", "vendor_pickup freight dispatch small parcel Uses the street gate.", "U", "blue"),
    ("j", "Caldera (aka Ember) manages the monthly rehearsal.", "U", "blue"),
    ("k", "The volunteer assigned to the wood lathe is Jacinta.", "U", "blue"),
    ("l", "When the curtain falls, ask Nora to bring the hand truck.", "U", "blue"),
    ("m", "Spare gloves are stored near the emergency ladder.", "U", "blue"),
    ("n", "The gallery's new guide is Lev.", "U", "blue"),
]
CASES = {
    "scope_and_state": [
        ("Tell me about CobaltFin", "U", "blue", "a"),
        ("CF", "U", "red", "b"),
        ("lacquer studio", "V", "blue", "c"),
        ("CF", "V", "red", ""),
        ("lacquer studio", "W", "blue", ""),
        ("north shift", "U", "blue", ""),
    ],
    "heading_and_relation": [
        ("water return", "f"), ("drain pump", "f"), ("fuse", "g"),
        ("route 32", "h"), ("route", ""), ("freight", "i"),
        ("small parcel", "i"), ("Ember", "j"), ("monthly rehearsal", ""),
        ("riverside building", ""), ("pump", ""), ("cutting bench", ""),
    ],
    "spelling": [
        ("Caldear", "j"), ("coblatfin", "a"), ("freihgt", "i"),
        ("fusee", "g"), ("CFI", ""), ("Caldezz", ""),
    ],
    "free_prose": [
        ("wood lathe", "k"), ("hand truck", "l"), ("gloves", "m"),
        ("new guide", "n"), ("gallery", "n"), ("volunteer", "k"),
    ],
}


def request(query, scope):
    words = re.findall(r"[a-z0-9]+", query.lower())
    phrases = [words[i:i+n] for n in (1, 2, 3) for i in range(len(words) - n + 1)]
    return {"any": [["scope:" + scope]], "none": ["state:historical", "state:open_question"],
            "narrow_any": [{"resolve": kind,
                            "tags": ["name:" + " ".join(p) for p in phrases if min(map(len, p)) >= m]}
                           for kind, m in (("exact", 1), ("fuzzy", 4))]}


def run(variant):
    engine = get_memory_provider("ai-memory-book-" + variant)
    result = {}
    with TemporaryDirectory() as tmp:
        engine.prepare(Path(tmp))
        engine.ingest([Document(k, text, owner, tags=["scope:" + scope]) for k, text, owner, scope in NOTES])
        for group, cases in CASES.items():
            counts = {"cases": len(cases), "exact": 0, "extra": 0, "missing": 0}
            for case in cases:
                query, user, scope, goal = case if len(case) == 4 else (case[0], "U", "blue", case[1])
                docs, _ = engine.retrieve(query, user_id=user, filters=request(query, scope))
                found = {d.id for d in docs}
                counts["exact"] += int(found == set(goal))
                counts["extra"] += len(found - set(goal))
                counts["missing"] += len(set(goal) - found)
            result[group] = counts
    return result


if __name__ == "__main__":
    print(json.dumps({variant: run(variant) for variant in ("subject", "identity")}, indent=2))
