# First complete semantic-union trial — 2026-12-11

**One complete, source-audited trial passes the frozen non-regression rule.**
Hit@10 rises by 0.5550 percentage points and macro evidence recall@10 by
0.3885 points. All-evidence recall is unchanged, with 50 paired improvements
and 50 losses. The result permits the two unchanged complete repeats under
the original rule; it is not three improved metrics, a significance result,
or an accepted leaderboard position.

The previously exposed conversations 2–9 lose four all-evidence successes.
Development conversations 0–1 gain four and offset that loss in the full
aggregate. This limitation and the added semantic-model cost remain material
when deciding whether to replace the currently submitted neural provider.

## Complete result

[CI run 48711223964](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48711223964)
executed the frozen candidate at source commit
`653dce2fc023fadbf422fb77e62c09f6017edc17`. Five disjoint conversation-pair
jobs form **one trial**, with all 1,986 original inputs and 1,982 scoreable
questions. The unchanged upstream scorer excludes the four evidence-free
questions from recall metrics while retaining their result records.

| Complete-corpus metric | Fresh preserved baseline | Frozen semantic union | Difference |
|---|---:|---:|---:|
| Hit@10 | 88.09283552% (1746/1,982) | 88.64783047% (1757/1,982) | +0.5550 pp |
| Macro evidence recall@10 | 82.87757772% | 83.26603414% | +0.3885 pp |
| All-evidence recall@10 | 78.25428860% (1551/1,982) | 78.25428860% (1551/1,982) | +0.0000 pp |

The first forty lexical candidates retain the original baseline inference
batches. Both rankings use fresh inference from the same job; the baseline
quality comes from that preserved block. This comparison uses the fresh
baseline above. The earlier submitted three-run baseline mean remains a
separate archived measurement, with small hardware-dependent rank/metric
variation already disclosed.

Across scoreable questions, 48 hits improve and 37 are lost; 50 all-evidence
successes improve and 50 are lost. Per-question evidence recall improves on
81 questions and declines on 75. The unchanged complete all-evidence mean
therefore includes genuine individual regressions rather than identical
answers or identical retrieved ranks.

## Previously exposed conversations 2–9

These 1,680 scoreable questions were not used for this round's parameter
selection. They were evaluated in earlier project work, so this is an
exposed regression subset rather than a new hidden holdout.

| Metric on conversations 2–9 | Fresh baseline | Frozen semantic union | Difference |
|---|---:|---:|---:|
| Hit@10 | 87.7381% | 88.1548% | +0.4167 pp |
| Macro evidence recall@10 | 82.3284% | 82.5535% | +0.2252 pp |
| All-evidence recall@10 | 77.5595% | 77.3214% | -0.2381 pp |

Hits increase from 1,474 to 1,481. All-evidence successes decrease from
1,303 to 1,299: 41 paired improvements and 45 losses. The subset has 40 hit
improvements and 33 losses, and 70 evidence-recall improvements versus 66
losses. Development conversations 0–1 contribute the remaining net four
hits and four all-evidence successes. The complete all-evidence tie should
not obscure this difference between the selected development material and
the other previously exposed conversations.

The frozen [promotion rule](hybrid-freeze.json) rejects a candidate if any
of the **three complete-corpus** recall metrics regresses. It did not require
all three to improve strictly or every category/subset to avoid a decline.
The recorded decisions are therefore `passesNonRegression: true` and
`allThreeStrictlyImprove: false`. Applying that original rule allows trials
2 and 3 with the same frozen configuration; it does not remove the subset
and category regressions from the report or automatically promote a provider.

## Category results and remaining weaknesses

Every table cell below shows baseline → candidate. Categories are evaluated
at the same K=10 and use original source evidence IDs.

| Category | Scoreable | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 |
|---|---:|---:|---:|---:|
| Multi-hop | 282 | 80.1418% → 82.2695% | 51.6874% → 53.8884% | 26.2411% → 27.6596% |
| Open-domain | 92 | 52.1739% → 57.6087% | 40.3535% → 45.7801% | 31.5217% → 36.9565% |
| Temporal | 321 | 83.8006% → 84.7352% | 81.0748% → 81.7497% | 78.5047% → 78.8162% |
| Adversarial | 446 | 95.0673% → 93.9462% | 94.9552% → 93.8341% | 94.8430% → 93.7220% |
| Single-hop | 841 | 92.6278% → 92.8656% | 92.2711% → 92.1918% | 91.9144% → 91.3199% |

Multi-hop gains six hits and four complete-evidence successes, reaching
78/282 complete successes. Its **72.3404% incomplete-evidence rate** remains
a substantial weakness. Open-domain gains five hits and five complete
successes but reaches only 34/92 complete successes. Temporal gains three
hits and one complete success. Adversarial retrieval loses five hits and
five complete successes; single-hop gains two hits but loses five complete
successes and slightly reduces average evidence recall. These opposing
changes explain the overall all-evidence tie.

These are retrieval metrics. They do not establish generated answer
accuracy, successful abstention, or performance under a reader/judge model.
No retriever parameters were changed after inspecting this trial.

## Cost and host variation

The full trial uses three different reported CPU models. These are host
model strings, not claims that the jobs were allocated every listed core.
The pooled candidate search latency over all 1,986 inputs is **904.47 ms
mean, 802.92 ms median, and 1,849.63 ms p95**. The pooled distribution mixes
hardware and conversation content; it should not be presented as a
single-machine provider latency.

| Conversations | Inputs / scoreable | Reported CPU model | Mean candidate search, ms | Indexing, seconds |
|---|---:|---|---:|---:|
| 0–1 | 304 / 302 | AMD EPYC 9V45 96-Core Processor | 537.05 | 6.899 |
| 2–3 | 453 / 453 | AMD EPYC 9V74 80-Core Processor | 829.31 | 17.452 |
| 4–5 | 400 / 400 | AMD EPYC 7763 64-Core Processor | 1697.67 | 42.045 |
| 6–7 | 429 / 429 | AMD EPYC 9V74 80-Core Processor | 850.61 | 18.324 |
| 8–9 | 400 / 398 | AMD EPYC 9V45 96-Core Processor | 533.39 | 8.737 |

Baseline latency is **unmeasured (`null`)** in this shared-quality execution;
its per-question rows contain no latency field. Candidate timings end before
baseline-quality postprocessing. They exclude model initialization and
source indexing. Consequently this full trial does not measure a baseline
speedup/slowdown ratio. The earlier development feature-generation ratio is
separate evidence and is not substituted for missing full-run timing.

The sum of the five worker wall-clock durations is 1,895.295 seconds,
including 93.456 seconds of indexing and 5.362 seconds of model initialization.
These sums are neither end-to-end workflow duration nor CPU-seconds because
the jobs run concurrently. Setup, package installation, downloads and Actions
scheduling are outside those worker clocks. The extra semantic model adds
127,535,388 bytes of weights and tokenizer data, beyond the existing
cross-encoder. Cross-encoder and semantic inference retain their frozen
thread counts of two and one respectively; all inference is local CPU work.

Python is 3.12.16; ONNX Runtime is 1.24.3, tokenizers 0.22.2, and NumPy 2.4.3
in every shard. Node is 24.22.3 in four shards and 24.23.0 in the 6–7 shard,
within the frozen Node 24 major-version requirement. Kernel revisions and
CPU models also differ and remain preserved in the raw receipts.

## Independent provenance and scoring verification

[first-trial-verification.json](first-trial-verification.json) records a
second independent audit, without further inference or retrieval tuning:

- All six ZIP byte lengths and SHA-256 values match the current GitHub
  artifact API, and all 41 extracted files match their archived bytes.
- All five shard source receipts bind the same source/core/upstream commits,
  freeze, dataset, scorer, source hashes and actual workflow hash. Model file
  lengths, digests and immutable download URLs match the frozen identities.
- All eight frozen retrieval/harness files and 32 pinned core source files
  match their recorded hashes. Runtime receipts, worker metadata and package
  snapshots match the frozen inference versions. Merged provenance exactly
  matches the five individual receipts.
- A fresh invocation of the unchanged frozen aggregator, using the pinned
  upstream scorer and original dataset, enforces 1,986 unique question IDs,
  ten-conversation coverage, exact gold/category identity, source membership,
  unique returned IDs and at most ten results per question.
- The independently rescored `measurement.json` and both full question files
  are **byte-identical** to the CI output and the earlier parent-agent rescore.
  The independent scoring host used Node 24.24.0; no model was executed by it.
- Missing baseline latency, recorded candidate latency, paired improvements
  and losses, and the stated promotion decision were independently checked.

Model byte checks occurred in the archived CI guards before inference. This
secondary audit verifies their receipts and archive integrity; it does not
claim a new inference run or a live reinspection of machines after the jobs
finished.

The freeze SHA-256 remains
`4507d22393a20ce7401e81186c464161d34bdebb0213c0cf2be8c37b1593b16a`.
The core is pinned to `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`, and the
MemOS dataset/scorer to `aa01c7e9efddf81a2b0ab75747315ca7431a7ebc`.
The complete result JSON SHA-256 is
`4d2935ecd36860b335a502693a74f27d1cfca6e8d3fd0c733c22715a0544ad25`.
The verification record includes both per-question output hashes and all
individual archive identities.

## Preserved artifacts and next gate

The [artifact metadata](hosted-artifacts-20261211/trial-1-artifacts.json)
retains original IDs, digests, byte lengths and source commit:

- [Complete trial bundle](hosted-artifacts-20261211/trial-1-complete.zip).
- [Conversations 0–1](hosted-artifacts-20261211/trial-1-shard-01.zip),
  [2–3](hosted-artifacts-20261211/trial-1-shard-23.zip),
  [4–5](hosted-artifacts-20261211/trial-1-shard-45.zip),
  [6–7](hosted-artifacts-20261211/trial-1-shard-67.zip), and
  [8–9](hosted-artifacts-20261211/trial-1-shard-89.zip).
- [Frozen algorithm and development history](README.md) and
  [exact candidate configuration](hybrid-freeze.json).

Run the two further complete trials with unchanged parameters, preserve all
shards and outcomes, and report the three-run means and variability before
any submission replacement. A repeat must remain one complete corpus;
five shards cannot be counted as five independent trials. Small gains on
reused public data, a global all-evidence tie, and the documented category
losses do not support statistical significance or a claim of multiple
accepted first-place results.
