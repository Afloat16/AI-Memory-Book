"""Compare every historical reader prompt with its public audit, without inference."""
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
import sys
from unittest.mock import patch

from benchmarks.omni_beam import paired
from benchmarks.omni_halu.selector import Selector
from .control import Reuse
from .inputs import clean, compact, digest, read, templates


def originals(task):
    track, texts, (sessions, dates, questions) = task
    if track == "beam":
        wrapper = Reuse()
        try:
            with patch.object(paired, "SessionMemory", wrapper):
                histories = ["\n".join(map(compact, paired.build_context(q, sessions, dates)))
                             for q in questions]
        finally:
            if wrapper.memory is not None:
                wrapper.memory.close()
    else:
        memory = Selector(sessions, dates)
        try:
            histories = ["\n".join(memory.search(q)) for q in questions]
        finally:
            memory.close()
    return [digest(texts[1].format(question=q, context=texts[0].format(memories=history)))
            for q, history in zip(questions, histories, strict=True)]


def check(track, data, prompts, audit):
    spec = templates(prompts)
    texts = spec["CONTEXT_TEMPLATE"], spec["BEAM_ANSWER_PROMPT" if track == "beam" else "HM_ANSWER_PROMPT"]
    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        batches = pool.map(originals, [(track, texts, clean(track, g)) for g in read(track, data)])
        keys = [key for group in batches for key in group]
    rows = json.loads(Path(audit).read_bytes())["records"]
    if [(r["index"], r["key"]) for r in rows] != list(enumerate(keys)):
        raise ValueError("historical reader inputs disagree")
    print(track, len(keys), "matched", digest("".join(keys)))


if __name__ == "__main__":
    check(*sys.argv[1:])
