"""Create private answer inputs and a separate reference queue. No model calls."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import json
import os
from pathlib import Path
import sys

from .audit import assess, decode
from .control import historical
from .inputs import clean, compact, digest, read, templates
from .retrieval import ThreadWindows, budget


def generate(task):
    track, (sessions, dates, questions) = task
    baseline = historical(track, sessions, dates, questions)
    memory = ThreadWindows(sessions, dates, "exchanges" if track == "beam" else "updates")
    arms = {"previous": baseline, "fixed": [], "expanded": []}
    for question, prior in zip(questions, baseline, strict=True):
        for mode in ("fixed", "expanded"):
            cap = budget(track, question, mode == "expanded")
            rows = memory.search(question, cap, archive=prior, retain_all=mode == "expanded")
            text = "\n".join(rows)
            if not text or len(text.encode()) > cap or len(rows) > 200:
                raise ValueError("invalid history")
            if mode == "expanded" or track == "beam":
                old = decode(prior, dates, sessions, track)
                new = decode(text, dates, sessions, None)
                if not old <= new:
                    raise ValueError("complete source turn dropped")
            arms[mode].append(text)
    return arms


def message(spec, track, question, history):
    context = spec["CONTEXT_TEMPLATE"].format(memories=history)
    template = spec["BEAM_ANSWER_PROMPT" if track == "beam" else "HM_ANSWER_PROMPT"]
    return template.format(question=question, context=context)


def reference(track, item):
    if track == "beam":
        return dict(rubric=item["rubric"])
    return dict(golden_answer=item["answer"], difficulty=item["difficulty"])


def judges(track, spec):
    if track == "beam":
        return dict(system="You are a precise and fair evaluation judge.",
                    user=spec["BEAM_RUBRIC_ITEM_JUDGE_PROMPT"], ordering=spec["BEAM_EVENT_ORDERING_JUDGE_PROMPT"])
    return dict(system=spec["JUDGE_SYSTEM_PROMPT"], user=spec["HM_JUDGE_PROMPT"])


def canonical(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def report(track, groups, spec, batches, out):
    totals = {arm: defaultdict(Counter) for arm in ("previous", "fixed", "expanded")}
    changes = {arm: defaultdict(Counter) for arm in ("fixed", "expanded")}
    summaries = {}
    keys = {arm: [] for arm in totals}
    jobs, previous_jobs = [], []
    for folder in ("reader", "scoring"):
        (out / folder).mkdir(mode=0o700)
    for group_index, (group, streams) in enumerate(zip(groups, batches, strict=True)):
        results = {}
        for arm in totals:
            results[arm] = list(assess(track, group, streams[arm], previous=arm == "previous"))
            for category, metrics in results[arm]:
                for bucket in ("total", category):
                    totals[arm][bucket].update(metrics)
        for j, (category, item) in enumerate(group[1]):
            for arm in totals:
                text = message(spec, track, item["question"], streams[arm][j])
                keys[arm].append(digest(text))
                if arm != "previous":
                    before, now = results["previous"][j][1], results[arm][j][1]
                    for metric in ("all", "source_hits", "all_details", "detail_hits", "full_user_sessions"):
                        if metric in before:
                            delta = now[metric] - before[metric]
                            changes[arm][metric]["up" if delta > 0 else "down" if delta < 0 else "same"] += 1
                if arm == "expanded":
                    with (out / "reader" / f"{len(jobs):04d}.txt").open("xb") as f:
                        f.write(text.encode())
            common = dict(index=len(jobs), group=group_index, category=category, question=item["question"],
                          **reference(track, item))
            jobs.append(dict(**common, key=keys["expanded"][-1]))
            previous_jobs.append(dict(**common, key=keys["previous"][-1]))
        print(track, len(jobs), file=sys.stderr, flush=True)
    template = judges(track, spec)
    if track == "beam":
        previous_hash = digest(canonical([previous_jobs, template]))
        if previous_hash != "e94fa065efc9472d5793f68c61326178a8bc04eb28eff6fdb0c82525ac9ccb88":
            raise ValueError("BEAM archive control drift")
    elif (totals["previous"]["total"]["all"], totals["previous"]["total"]["history_bytes"]) != (2588, 85209727):
        raise ValueError("HaluMem control drift")
    for arm, values in totals.items():
        summaries[arm] = dict(counts=values, ordered_prompt_sha256=digest("".join(keys[arm])),
                              unique_prompts=len(set(keys[arm])))
    (out / "scoring" / "private_jobs.json").write_text(canonical(jobs), encoding="utf-8")
    (out / "scoring" / "template.json").write_text(canonical(template), encoding="utf-8")
    (out / "reader" / "instructions.txt").write_bytes(Path(__file__).with_name(track + ".txt").read_bytes())
    return dict(track=track, profiles=summaries, paired=changes, selected="expanded",
                queue_sha256=digest(canonical([jobs, template])),
                instructions_sha256=digest((out / "reader" / "instructions.txt").read_bytes()),
                judgments_required=sum(1 if track == "halu" or j["category"] == "event_ordering"
                                       else len(j["rubric"]) for j in jobs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=("beam", "halu"))
    parser.add_argument("source", type=Path)
    parser.add_argument("prompts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    spec = templates(args.prompts)
    groups = read(args.track, args.source)
    args.output.mkdir(mode=0o700)
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool:
        batches = pool.map(generate, [(args.track, clean(args.track, g)) for g in groups])
        result = report(args.track, groups, spec, batches, args.output)
    text = json.dumps(result, sort_keys=True, indent=2) + "\n"
    (args.output / "report.json").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
