"""Run the checksum-pinned AMA prompt builder in a credential-free step."""
from contextlib import redirect_stdout
from io import StringIO
from hashlib import sha256
import json
from pathlib import Path
import runpy

path = Path("evaluation_metrics.py")
if sha256(path.read_bytes()).hexdigest() != '0586637d76b0547f09189078f500b5d0b27ca90ce5b722f4278d8d26f5d783b6':
    raise ValueError("wrong AMA judge source")
compute = runpy.run_path(str(path))['compute_llm_as_judge']
prompts = []


class Collector:
    def query(self, prompt, temperature, max_tokens):
        if temperature != 0 or max_tokens != 2048:
            raise ValueError('unexpected interface')
        prompts.append(prompt)
        return 'no'


reader = json.loads(Path('reader.json').read_bytes())
gold = json.loads(Path('gold.json').read_bytes())
for i, ((eid, ids, questions, _), (task, kind, refs)) in enumerate(zip(reader, gold, strict=True)):
    answers = json.loads(Path(f'results/{i:03}.json').read_bytes())
    if eid != answers['episode_id'] or ids != answers['question_uuid_list']:
        raise ValueError("changed questions")
    for q, a, ref in zip(questions, answers['answer_list'], refs, strict=True):
        with redirect_stdout(StringIO()):
            compute(question=q, golden_answer=ref, predicted_answer=a, judge_client=Collector(),
                    task_description=task, task_type=kind, episode_id=eid)
if len(prompts) != 360:
    raise ValueError('incomplete prompts')
Path('prompts.json').write_text(json.dumps(prompts, ensure_ascii=False))
