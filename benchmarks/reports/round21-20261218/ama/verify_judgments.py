"""Replay the final file locally with the original evaluator and saved judge decisions."""
from contextlib import redirect_stdout
from io import StringIO
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys


def lines(path):
    return [json.loads(line) for line in Path(path).read_bytes().splitlines() if line.strip()]


def check(hub, questions, submitted, all_decisions, replacement_decisions):
    script = Path(hub) / "utils" / "evaluation_metrics.py"
    if sha256(script.read_bytes()).hexdigest() != '0586637d76b0547f09189078f500b5d0b27ca90ce5b722f4278d8d26f5d783b6':
        raise ValueError("wrong evaluator revision")
    evaluate = runpy.run_path(str(script))["compute_llm_as_judge"]
    choices = json.loads(Path(all_decisions).read_bytes())
    changed = json.loads(Path(replacement_decisions).read_bytes())
    if (len(choices), len(changed)) != (2496, 360):
        raise ValueError("incomplete decisions")
    if sha256(Path(submitted).read_bytes()).hexdigest() != "733e9311e94c27924e979eaf0ae0cebb357a8fc59d3d8d33ef32e576ee528462":
        raise ValueError("wrong candidate")
    prompts = []
    class Replay:
        def query(self, prompt, temperature, max_tokens):
            if temperature != 0 or max_tokens != 2048:
                raise ValueError("changed judge parameters")
            prompts.append(prompt)
            return reply
    passed = count = replaced = 0
    for row, item in zip(lines(questions), lines(submitted), strict=True):
        if str(row["episode_id"]) != item["episode_id"]:
            raise ValueError("misaligned episode")
        for qa, key, answer, flag in zip(row['qa_pairs'], item['question_uuid_list'],
                                        item['answer_list'], item['llm_as_judge_score_list'], strict=True):
            if key != qa['question_uuid']:
                raise ValueError("misaligned question")
            if row['domain'].upper() == 'EMBODIED_AI':
                reply = changed[replaced]
                replaced += 1
            else:
                reply = choices[count]
            with redirect_stdout(StringIO()):
                result = evaluate(question=qa["question"], golden_answer=qa["answer"],
                                  predicted_answer=answer, judge_client=Replay(),
                                  task_description=row["task"], task_type=row["task_type"],
                                  episode_id=item["episode_id"])
            if reply not in ("yes", "no") or result not in (0, 1) or flag is not bool(result):
                raise ValueError("inconsistent judgment")
            passed += int(result)
            count += 1
    if count != len(prompts) or count != 2496 or replaced != 360:
        raise ValueError("not all items evaluated")
    return dict(questions=count, passed=passed, replaced=replaced, exact_flag_matches=count,
                evaluator_sha256=sha256(script.read_bytes()).hexdigest(),
                prompt_array_sha256=sha256(json.dumps(prompts, ensure_ascii=False).encode()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(check(*sys.argv[1:]), indent=2))
