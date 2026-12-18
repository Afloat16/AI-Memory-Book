"""Offline state/action visibility probe. Never reads benchmark questions or answers."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from benchmarks.longmemeval_v2 import MemoryBookBackend


# Two bounded slices of trajectories.jsonl at release f152293, 24 MB total.
DIGESTS = {
    "head": "9d72717c70fc1411014df42faedb68d5b4338e808c207e0e5297fc6147bab40c",
    "tail": "5cb6a7ea0e5dfb95cad1159574d61a24b2f2afe32f18ab39b5cc2d8db66bac90",
    "manifest": "9b5301defb23a088a5f06e45ff8d5f35e569d78305a66d492046a9fff9b46593",
}


def checked(path, key):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGESTS[key]:
        raise ValueError(f"Unexpected {key} SHA-256")
    return raw


def probes(records):
    """One query per distinct changed UI excerpt with a recorded action."""
    seen = set()
    for record in records:
        previous = set()
        identity = hashlib.sha256(record["id"].encode()).hexdigest()
        for index, state in enumerate(record["states"]):
            lines = [re.sub(r"^\[[^]]+\]\s*", "", line.strip())
                     for line in state["accessibility_tree"].splitlines()]
            novel = [s for s in lines if s not in previous and len(s.split()) >= 3]
            previous = set(lines)
            cue = " ".join(" ".join(novel).split()[:24])
            if not state["action"] or not cue or cue in seen:
                continue
            seen.add(cue)
            yield f"{identity}/state/{index}", state["action"], cue


def run(records, packing):
    backend = MemoryBookBackend({"image_policy": "text_only", "packing": packing})
    stats = dict(queries=0, source_hits=0, source_hits_with_exact_action_visible=0,
                 returned_action_states=0, returned_action_states_visible=0,
                 trace_annotations=0, chars=0)
    actions = {f"{hashlib.sha256(r['id'].encode()).hexdigest()}/state/{i}": s["action"]
               for r in records for i, s in enumerate(r["states"]) if s["action"]}
    digest = hashlib.sha256()
    try:
        for record in records:
            backend.insert(record)
        for target, action, cue in probes(records):
            context = backend.query(cue)
            md = backend.post_query_hook(query=cue, query_image=None, memory_context=context)
            text = "".join(item["value"] for item in context)
            if len(text) > backend.memory_params["budget_chars"]:
                raise ValueError("Context overflow")
            digest.update(json.dumps([md["source_page_ids"], md["source_refs"]],
                                     sort_keys=True).encode())
            sessions = {ref["session_id"] for ref in md["source_refs"]}
            stats["queries"] += 1
            stats["chars"] += len(text)
            stats["source_hits"] += target in sessions
            stats["source_hits_with_exact_action_visible"] += target in sessions and action in text
            visible = sessions.intersection(actions)
            stats["returned_action_states"] += len(visible)
            stats["returned_action_states_visible"] += sum(actions[s] in text for s in visible)
            stats["trace_annotations"] += sum(s["action_included"]
                                               for s in md["packing_diagnostics"].get("states", []))
    finally:
        backend.close()
    stats["source_digest"] = digest.hexdigest()
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in DIGESTS:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    ids = {tid for group in json.loads(checked(args.manifest, "manifest")).values() for tid in group}
    lines = (checked(args.head, "head").split(b"\n")[:-1] +
             checked(args.tail, "tail").split(b"\n")[1:])
    records = [r for line in lines if line and (r := json.loads(line))["id"] in ids]
    result = {"kind": "offline UI history probes only", "budget_chars": 24000}
    for domain in ("web", "enterprise"):
        subset = [r for r in records if r["domain"] == domain]
        row = result[domain] = {"trajectories": len(subset),
                               "states": sum(len(r["states"]) for r in subset)}
        for mode in ("native", "state_trace"):
            row[mode] = run(subset, mode)
        if not row["native"]["queries"] or row["native"]["source_digest"] != row["state_trace"]["source_digest"]:
            raise ValueError(f"Missing probes or changed retrieval in {domain}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
