# PersonaMem v2 · 4,153 of 5,000 correct

Afloat16 · December 23, 2026 · [Method and commands](METHODS.md) ·
[Scores](scores.json) · [Per-question audit](audit.jsonl) ·
[Paired counts](pairs.json) · [History ablation](ablation.json)

The local supervised reader scored **83.06%**, up **28.70 percentage
points** with exactly the same 5,000 prompt hashes and option order as
[Round 22](https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/pm).
All 200 public benchmark users were covered. One answer per question,
no errors, retries or exclusions. There were 1,647 wrong-to-right changes,
212 right-to-wrong changes and 3,141 unchanged verdicts.

| Preference | Previous | Correct | Accuracy |
| --- | ---: | ---: | ---: |
| Anti-stereotypical | 43.86% | 704 / 855 | 82.34% |
| Ask to forget | 57.82% | 776 / 1,048 | 74.05% |
| Health and medical | 66.20% | 513 / 568 | 90.32% |
| Neutral | 48.95% | 714 / 858 | 83.22% |
| Sensitive | 92.17% | 505 / 511 | 98.83% |
| Stereotypical | 37.34% | 417 / 533 | 78.24% |
| Therapy | 43.22% | 524 / 627 | 83.57% |
| Overall | 54.36% | 4,153 / 5,000 | **83.06%** |

## What did retrieval contribute?

After scoring, we ran a separate [control](../../../round24/ablation.py)
on all 5,000 items with the same fitted weights, suppressing all history
at the input to feature computation. That reader still answered
**4,061/5,000 (81.22%)** correctly. Adding the retrieved turns changed
364 choices and corrected 205 errors while introducing 113, a net gain of
92 correct answers or **1.84 points**. On 46 items both choices were wrong.
No reranking, retraining or selection followed this check.

The new answer model learns strong regularities in how options are written.
This result measures multiple-choice accuracy with supervision. It provides
little evidence for an equivalent improvement in general memory quality,
privacy or the ability to erase stored information. The public benchmark
was seen during previous rounds. Only the separate training split supplied
fitting labels, with overlapping user IDs and histories excluded.

## Verification

For a standard-library check from the project root, use the historical
worktree created in [METHODS.md](METHODS.md) as PREV.

```bash
PM="$PREV/benchmarks/reports/round22-20261218/pm"
R=benchmarks/reports/round24-20261223/pm
python -B -m benchmarks.round24.verify_persona "$PM" "$R" | diff - "$R/pairs.json"
```

This verifies counts and input alignment. Use the pinned dataset and
upstream matching code in METHODS.md to check the verdicts. The audit
contains the index, preference category, prompt fingerprint, answer letter
and correctness flag. No raw text, prompts, model files or answer keys
are included. Dataset attribution and license are in METHODS.md.
