"""Synthetic caller-side identity lookup under scope and state constraints."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from memory_bench.memory import get_memory_provider
from memory_bench.models import Document

SAMPLES = [
    ("1", "orchard_measurements survey harvest count ripe apples Uses a portable scale."),
    ("2", "drone_charging SkyRing SR charger Uses the greenhouse."),
    ("3", "loft_depends_on_battery loft battery night supply Loft requires a battery."),
    ("4", "battery powers the lights."),
    ("5", "grain_yield_forecast grain yield grain output Uses last season."),
    ("6", "grain is weighed in bags."),
    ("7", "irrigation_plan drip pipe flow control Requires new materials."),
    ("8", "orchard_measurements count Historical orchard survey."),
    ("9", "controller (aka Helios) directs the pump."),
    ("10", "delivery_schedule pickup service road transport Uses the farm lane."),
    ("11", "archive_code starlight letterbox Uses a codebook in the pantry."),
    ("12", "router_configuration GreenBeam relay bridge Requires a fresh battery."),
]
CASES = [
    ("survey", "1"), ("harvest count", "1"), ("ripe apples", "1"),
    ("skyring", "2"), ("sr", "2"), ("charger", "2"),
    ("loft", "3"), ("night supply", "3"), ("battery", "4"),
    ("grain yield", "5"), ("grain output", "5"), ("grain", "6"),
    ("drip", "7"), ("flow control", "7"), ("helios", "9"),
    ("pickup service", "10"), ("road transport", "10"),
    ("letterbox", "11"), ("greenbeam", "12"), ("relay bridge", "12"),
    ("greenhouse", None), ("materials", None), ("lane", None), ("pantry", None),
]


def check(variant):
    engine = get_memory_provider("ai-memory-book-" + variant)
    with TemporaryDirectory() as tmp:
        engine.prepare(Path(tmp))
        engine.ingest([Document(k, v, "L", tags=["scope:green"]) for k, v in SAMPLES])
        scores = {"exact": 0, "hits": 0, "extra": 0, "total": len(CASES),
                  "required": sum(x is not None for _, x in CASES)}
        for query, expected in CASES:
            filters = {"any": [["scope:green"]], "none": ["state:historical", "state:open_question"],
                       "narrow_any": [{"resolve": "exact", "tags": ["name:" + query]}]}
            docs, _ = engine.retrieve(query, user_id="L", filters=filters)
            found = {d.id for d in docs}
            goal = set() if expected is None else {expected}
            scores["exact"] += int(found == goal)
            scores["hits"] += len(found & goal)
            scores["extra"] += len(found - goal)
        return scores


if __name__ == "__main__":
    import sys
    print(json.dumps({name: check(name) for name in sys.argv[1:]}, indent=2))
