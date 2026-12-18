# BEAM 10M · source check for the compact selector

[Earlier synthetic comparison](README.md) held the budget fixed for both
98,000-byte variants. The new selector found 197 of 228 literal spans
versus 155 with the original ordering at the same limit. It retained
all required spans in order on 14 of 30 synthetic questions versus one.
We then checked this selector on the public data. The earlier public QA
result of 60.31 and all its inputs remain unchanged.

The [development criteria](policy.md) preceded this source comparison.
All originally selected records were preserved. On 175 eligible questions
the number of marked turn positions returned rose from 305 to 431 out of
1,307, an improvement of 9.64 percentage points. Complete coverage
increased from 62 to 79 questions. Multi-session reasoning increased
from 6 to 13 complete questions out of 20. Ordering stayed at 0/19
complete, despite 136 of 741 marked positions returned, up from 62.
One ordering question had an incomplete annotation. The two weakest
dimensions gained seven fully covered questions in total. Neither
threshold was met. We did not purchase another QA run.

Every public question was retrieved. [Context checksums](public.json)
and [source arithmetic](comparison.json) are separate from answer
quality. The new budget is over twice the original 38,000 bytes. The
synthetic same-budget comparison does not isolate that effect on public
data. A returned turn can be shortened and its decisive fact omitted.

We also checked the extended input through [OmniMemEval](https://github.com/Afloat16/OmniMemEval/tree/3fc4db621d72d8f9aa3e5c9f6c1607d6a7be7450).
The standard reader messages totaled 19,757,205 UTF-8 bytes with a
maximum of 98,956. The SHA-256 of the ordered context hashes matched
`313810d062cdb1584aad50e8b67ccc71bd69c271cbdfe171f8a5224991a6794b`.
No reader or judge calls were sent.

Use the [original BEAM-10M sources and dependencies](../follow/EXTENSION.md)
and the same BOOK and DATA paths. From a fresh copy of this directory
run the commands below. Keep coordinate logs private.

```bash
set -eu
export PYTHONPATH="$BOOK:$BOOK/src" LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1
export MEMORY_BOOK_TEXT_BACKEND=native
sha256sum -c freeze.sha256
python -B measure.py "$DATA" > check-public.json
cmp public.json check-public.json
python -B ../follow/evaluate_sources.py "$DATA" baseline.jsonl extended.jsonl > check-comparison.json
cmp comparison.json check-comparison.json
```
