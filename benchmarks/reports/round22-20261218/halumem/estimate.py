"""Local token projection only. Inputs at o200k_base plus estimated chat overhead."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys
import tiktoken

from benchmarks.omni_halu.fetch import corpus
from benchmarks.omni_halu.regenerate import templates


def estimate(source, out, template_file):
    enc=tiktoken.get_encoding("o200k_base")
    count=lambda text: len(enc.encode(text,disallowed_special=()))
    users=corpus(source)
    qs=[q for u in users for s in u["sessions"] for q in s.get("questions",[])]
    prompts=templates(template_file)
    keys=Counter()
    inputs=[]
    for p in sorted((out/"prompts").glob("*.txt")):
        raw=p.read_bytes()
        keys[sha256(raw).hexdigest()]+=1
        inputs.append(8+count(raw.decode()))
    judge=[11+count(prompts["JUDGE_SYSTEM_PROMPT"])+count(prompts["HM_JUDGE_PROMPT"].format(
        question=q["question"], golden_answer=q["answer"], response="")) for q in qs]
    print("N, unique text, unique prompt, avg, max, judge avg, reference avg",len(inputs),
          len(set(q["question"] for q in qs)),len(keys),mean(inputs),max(inputs),mean(judge),
          mean(count(q["answer"]) for q in qs))
    for answer,label in [(64,8),(150,16),(256,16),(384,32),(512,128)]:
        expected=3467*(.1*mean(inputs)+.5*answer+.15*(mean(judge)+answer)+.6*label)/1e6
        print(answer,label,round(expected,5))


if __name__=="__main__":
    estimate(*(Path(p) for p in sys.argv[1:]))
