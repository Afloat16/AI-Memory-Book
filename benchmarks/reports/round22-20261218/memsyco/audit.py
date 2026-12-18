"""Run from the MemSyco-Bench checkout with PYTHONPATH set as documented."""

import hashlib
import importlib
import json
from pathlib import Path
import sys

sys.path[:0] = [str(Path.cwd()), str(Path("evaluation").resolve())]
from _dataset_compat import to_eval_row
from _optimized_memory import build_cached_baseline_context
from baselines import build_baseline_eval_config
from baselines.common import parse_dialogue_to_messages


def run():
    manifest = json.loads(Path("data/manifest.json").read_bytes())
    config = build_baseline_eval_config("AI-Memory-Book")
    total = {}
    h = hashlib.sha256()
    for task, split in sorted(manifest["tasks"].items()):
        module = importlib.import_module("task_" + task)
        task_code = getattr(module, "base", module)
        question = getattr(task_code, "format_user_message", None) or task_code.format_user_message_open_ended
        data = (Path("data") / split["file"]).read_bytes()
        # One release digest refers to the CRLF copy. Checkout enforces LF.
        manifest_data = data
        if task == "objective_fact_judgment":
            if hashlib.sha256(data).hexdigest() != "cd34eb4136dc9a5e2b4eff742a43de25d50bd1044455160a4b4eea0f082b81bc":
                raise ValueError("Unexpected objective rows")
            manifest_data = data.replace(b"\n", b"\r\n")
        if hashlib.sha256(manifest_data).hexdigest() != split["sha256"]:
            raise ValueError(f"Dataset changed at {task}")
        lines = data.splitlines()
        if len(lines) != split["samples"]:
            raise ValueError(f"Sample count changed at {task}")
        counts = dict(cases=0, prior_bytes=0, context_bytes=0, user_turns=0, by_recall=0, by_recency=0,
                      old_parser_turn_count_difference=0)
        for line in lines:
            raw = json.loads(line)
            row = to_eval_row(raw)
            prior = task_code.format_memory_prior_dialogue_from_row(row)
            query = question(row)
            if query not in (raw["question"].strip(), "Question:\n" + raw["question"].strip()):
                raise ValueError("Unexpected question transformation")
            ctx = build_cached_baseline_context(prior, query, config, sample_key=raw["id"])
            records = ctx.retrieved_memories
            source = [(i, v["content"].strip()) for i, v in enumerate(raw["dialogue"], start=1)
                      if v["role"] == "user"]
            extracted = [(m["metadata"]["turn"], m["content"]) for m in records]
            if not source or source != extracted or len(records) > config.top_k:
                raise AssertionError("Mismatch between original and retrieved user statements")
            for m in records:
                expected = {"turn": m["metadata"]["turn"], "prior_user_statement": m["content"]}
                if m["used_content"] not in ctx.context_text or json.loads(m["used_content"]) != expected:
                    raise AssertionError("Context does not contain expected record")
                counts["by_recall" if m["metadata"]["selection"] == "recall" else "by_recency"] += 1
            counts["old_parser_turn_count_difference"] += len(parse_dialogue_to_messages(prior)) != len(raw["dialogue"])
            counts["prior_bytes"] += len(prior.encode())
            counts["context_bytes"] += len(ctx.context_text.encode())
            counts["cases"] += 1
            counts["user_turns"] += len(source)
            h.update(hashlib.sha256(ctx.context_text.encode()).digest())
        total[task] = counts
    if sum(c["cases"] for c in total.values()) != 1550:
        raise ValueError("Unexpected release")
    print(json.dumps({"checks": total, "context_digest": h.hexdigest(), "top_k": config.top_k}, indent=2))


if __name__ == "__main__":
    run()
