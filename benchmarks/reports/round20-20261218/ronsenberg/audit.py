"""Extract maxima for each published dataset and k without comparing unlike axes."""
import hashlib
import json
from pathlib import Path
import sys
from collections import defaultdict

data = Path(sys.argv[1]).read_bytes()
digest = "79ea07bfbb3fcbb3e7d9f7ff07426f38b234e78bcc2d6e63e64487eb743a4a01"
if hashlib.sha256(data).hexdigest() != digest:
    raise ValueError("unexpected upstream report")

groups = defaultdict(list)
for line in data.decode().splitlines():
    fields = [cell.strip() for cell in line.split("|")[1:-1]]
    if len(fields) == 20 and fields[0] in ("locomo", "longmemeval"):
        groups[(fields[0], fields[1], int(fields[4]))].append(fields)

output = []
for (dataset, variant, k), rows in sorted(groups.items()):
    judged = [r for r in rows if r[15] and r[16]]
    models = {r[8] for r in judged} | {r[9] for r in judged}
    if models != {"anthropic:claude-haiku-5-5"}:
        raise ValueError("inconsistent model settings")
    result = dict(dataset=dataset, variant=variant, k=k, rows=len(rows),
                  judged_rows=len(judged), systems=len({r[2] for r in judged}),
                  question_agent_and_judge=models.pop())
    for name, column in [("judge_accuracy", 15), ("memory_lift", 16)]:
        top = max(float(r[column]) for r in judged)
        result[name] = [dict(system=r[2], version=r[3], value=top, hits_per_query=float(r[14]))
                        for r in judged if float(r[column]) == top]
    output.append(result)
print(json.dumps(output, indent=2, sort_keys=True))
