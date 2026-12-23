# Evidence coverage under fixed byte limits

All measurements are contributor diagnostics on previously exposed public
sets. They measure retrieval. The published QA scores remain unchanged.
The two selectors are optional checkout modules. Use one index per authorized
archive, rebuild on changes and discard the snapshot when changing users.

## HaluMem-Medium

[Full aggregates](halu.json) · [previous coverage](https://github.com/Afloat16/AI-Memory-Book/blob/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/halumem/coverage.json)

| Question group | Mapped questions | All source sessions visible before | Now |
| --- | ---: | ---: | ---: |
| Basic fact | 736 | 702 | 731 |
| Dynamic update | 174 | 143 | 172 |
| Generalization and application | 736 | 716 | 736 |
| Conflict | 760 | 752 | 759 |
| Multi-hop inference | 190 | 180 | 190 |
| All | 2,596 | 2,493 | 2,588 |

All 3,467 queries ran with a limit of 200 sessions and 24,600 UTF-8 bytes,
including JSON delimiters. No result was empty. The diagnostic excludes
828 items without evidence labels, 26 unmapped and 17 ambiguous items.
It checks role, text, order and multiplicity against the source. A session
counts when at least one of its original user messages survives. Searching
more distinct sessions can improve this measure even if the reader still
misses the decisive detail. No answer or grade was generated. The new
retriever delivered 487,188 user turns in 85,209,727 bytes compared with
488,994 user turns in 85,217,204 bytes previously.

[DatedIndex](../../round24/dated.py) uses a per-user inverted index, rare
prefixes, related terms from matching user statements, corrections and
dates. Related replies can point to a nearby user statement. Repeated hits
within one session have diminishing weight, leaving room for later changes.
Advice questions can include a reply together with its prompt. The English
lexical matching can miss paraphrases and mistake a hypothetical change
for a correction. It does not decide which claim is true.

## LoCoMo

[Per-category counts](locomo.json) · [previous coverage](https://github.com/Afloat16/AI-Memory-Book/blob/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/locomo/paired.json)

On the same 1,540 non-adversarial items, complete evidence rose from
1,470 to 1,476. At least one hit rose from 1,522 to 1,523. The delivered
history retained 2,286 of 2,363 references, gaining 12 and losing none.
Both policies fit a 45,000-byte cap. Total bytes rose from 68,128,934 to
69,289,927 because the new policy fills unused headroom. The cap is on
bytes, and no equivalent token count or latency is assumed.

[DialogueIndex](../../round24/dialogue.py) holds a single conversation
snapshot. It first reconstructs the old selection. Where a numbered speaker
legend saves space, the index spends the difference and unused room on
additional intact turns. The legend counts toward the cap. Ambiguous numeric
continuation prefixes disable compaction. The audit reconstructs named turns
and checks each reference at its source date. A preliminary audit inserted
extra newlines within multiline turns and rejected its baseline at 1,456.
Preserving internal line breaks restored the published counts for all three
baseline metrics. The scorer also checks for lost hits on every item.

## Reproduction

Use Python 3.12 on Linux in a private checkout of this branch with GCC
and SQLite FTS5. Run from the project root. The scripts enforce dataset
checksums and accept only local files. Keep input and derived text private.

```bash
set -eu
umask 077
DATA="$(mktemp -d)"
export PYTHONPATH="$PWD:$PWD/src" MEMORY_BOOK_TEXT_BACKEND=native LC_ALL=C.UTF-8
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
curl -fsSL https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json -o "$DATA/locomo.json"
curl -fsSL https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/resolve/cb04336aa1b732d4b24f5186c552456b4099806e/HaluMem-Medium.jsonl -o "$DATA/medium.jsonl"
python -B -m benchmarks.round24.locomo "$DATA/locomo.json"
python -B -m benchmarks.round24.halu "$DATA/medium.jsonl"
```

[LoCoMo, Maharana et al.](https://github.com/snap-research/locomo) is
CC BY-NC 4.0. [HaluMem, IAAR-Shanghai](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem)
is CC BY-NC-ND 4.0. These are noncommercial research evaluations.
