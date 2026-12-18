# LongMemEval-S with the original judge

The original judge classified **462/500 (92.4%)** answers as correct.
The [JamJet comparison](https://jamjet.dev/benchmarks/engram-longmemeval/)
lists Chronos at 478/500. A higher raw count requires at least 479.
No official result is claimed. The [prior entry](https://github.com/jamjet-labs/engram/issues/20)
used a different reader and packer and scored 449/500.

This second scoring protocol uses the **same 500 frozen answers** as
[OmniMemEval](../omni). We decided to add this check after seeing the
OmniMemEval score. The two prompts are materially different. The original
uses the question category and an abstention branch at judgment time.
Both prompts passed 462 items and both failed 20. Only OmniMemEval passed
18 others. Each prompt was run once on every answer. No best-of selection.
Public data, prior error counts and retrieval diagnostics informed development.
This is not a blind test or a claim of eligibility for the second result.

| Category | Original correct | Questions |
| --- | ---: | ---: |
| Single-session user | 68 | 70 |
| Single-session assistant | 56 | 56 |
| Single-session preference | 26 | 30 |
| Temporal reasoning | 122 | 133 |
| Multi-session | 116 | 133 |
| Knowledge update | 74 | 78 |

## Verification and reproduction

Run `python -B recount.py` here to check question ID, order, prediction
hash and every label against the parallel audit. See the
[original judge run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50222598852/job/154893465710)
and [transport](https://github.com/Afloat16/AI-Memory-Book/tree/921562160ac37f42fc3dfb5b64c7054d1406265c/benchmarks/jam22).
The harness verifies the SHA-256 of the
[original Python source](https://github.com/xiaowu0162/LongMemEval/blob/9e0b455f4ef0e2ab8f2e582289761153549043fc/src/evaluation/evaluate_qa.py)
before loading its prompt function. It keeps the upstream yes-substring
rule. Each gpt-4o-mini-2024-07-18 request contains one user message,
temperature 0, n=1, max_tokens=10. All 500 requests succeeded in one
attempt with 102,280 prompt and 509 completion tokens. Public records
include hashes and verdicts, without the actual answers.

For a clean independent run first follow [reader reproduction](../omni/PIPELINE.md).
Use the same frozen reader prompts and all new predictions in their original
order. In a private work directory, set JUDGE to the absolute path of
benchmarks/jam22 at the transport revision. The following command only
prepares requests. It requires no credentials.

```bash
set -eu
umask 077
curl -fsSL https://raw.githubusercontent.com/xiaowu0162/LongMemEval/9e0b455f4ef0e2ab8f2e582289761153549043fc/src/evaluation/evaluate_qa.py -o evaluate_qa.py
PYTHONPATH="$JUDGE" python -B - "$LME_DATA" "$OMNI_DIR/results.json" <<'PY'
from pathlib import Path
import json, sys
from official_mini import load_prompt, payload
fn = load_prompt('evaluate_qa.py')
source, results = (json.loads(Path(p).read_bytes()) for p in sys.argv[1:])
assert len(source) == len(results) == 500
with open('judge.jsonl', 'x') as f:
    for example, row in zip(source, results, strict=True):
        f.write(json.dumps(payload(fn, example, row['answer']), ensure_ascii=False) + '\n')
PY
sha256sum judge.jsonl
```

The actual queue SHA-256 was
`270ac825b4d366353316b64ff7578ef5b863da3868745a61aaa222246dce4d9b`.
For a new prediction set, bind the local copy of paid.py to the new digest
before making any calls. Verify prices and rate limits before proceeding.
This next step incurs charges.

```bash
sed "s/270ac825b4d366353316b64ff7578ef5b863da3868745a61aaa222246dce4d9b/$(sha256sum judge.jsonl | cut -d' ' -f1)/" "$JUDGE/paid.py" > run_judge.py
read -r -s -p 'OpenAI project key ' key
OPENAI_API_KEY="$key" python -ISB run_judge.py
unset key
```
