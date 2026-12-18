"""Check the frozen aggregate artifact without opening the dataset."""
from hashlib import sha256
from pathlib import Path
import json


def check(artifact):
    prior = "efe1a0e70bddf34e5622a9349be65f55a82fad23fce2c927bfba235c74ad4585"
    assert artifact["prior_adapter_reproduced"]
    assert artifact["context_digest"]["paired"] == prior
    scope = artifact["scope"]
    assert scope == dict(conversations=20, sessions=90, turns=5732, questions=400,
                         no_source_field=40, empty_source_field=5, source_duplicate_occurrences=10)
    result = artifact["result"]
    base = result["paired"]
    assert base["all_sources"] == 289 and base["any_source"] == 345
    assert base["retained_turns"] == 858 and base["source_turns"] == 1094
    assert base["eligible"] == 355 and base["context_bytes"] == 23080556
    parts = list(artifact["by_dimension"].values())
    assert len(parts) == 10
    for name, metrics in result.items():
        for key, expected in metrics.items():
            combine = max if key == "max_bytes" else sum
            assert combine(p.get(name, {}).get(key, 0) for p in parts) == expected
    for part in [result] + parts:
        old, new, change = part["paired"], part["topic_cover"], part.get("paired_changes", {})
        for key in ("eligible", "source_turns", "questions"):
            assert old.get(key, 0) == new.get(key, 0)
        for metric in old, new:
            assert 0 < metric["max_bytes"] <= 58000
            assert metric["context_bytes"] <= metric["questions"] * metric["max_bytes"]
            assert 0 <= metric.get("all_sources", 0) <= metric.get("any_source", 0) <= metric.get("eligible", 0)
            assert 0 <= metric.get("retained_turns", 0) <= metric.get("source_turns", 0)
        for metric, key in (("all_sources", "complete"), ("any_source", "any")):
            assert new.get(metric, 0) - old.get(metric, 0) == change.get(key+"_gained", 0) - change.get(key+"_lost", 0)


if __name__ == "__main__":
    output = Path(__file__).with_name("result.json").read_bytes()
    check(json.loads(output))
    print("Verified aggregates", sha256(output).hexdigest())
