# Three complete frozen hybrid trials — 2026-12-11

**The unchanged semantic-union candidate improves all three three-run mean
recall metrics against its paired fresh baseline.** The gains are **+0.6223
percentage points in Hit@10, +0.4462 in macro evidence recall@10, and +0.0673
in all-evidence recall@10**. Every trial passes the original complete-corpus
non-regression rule; trial 1 ties on all-evidence recall, and trials 2 and 3
improve all three headline metrics.

The all-evidence gain is small. Previously exposed conversations 2–9 lose
all-evidence successes in **every** trial, and adversarial and single-hop
each lose five complete successes in every trial. These completed results
support preparing the selected frozen configuration's reproducible submission
update, with its costs and regressions retained. They do not establish
statistical significance, an unseen-holdout improvement, or an accepted
leaderboard position.

## Complete-corpus means and variability

Each trial includes all **1,986 original inputs**, of which **1,982** are
scoreable under the unchanged upstream convention. Five disjoint
conversation-pair shards form one trial. The three executions contain 5,958
query executions, including 5,946 scoreable observations, over the same
1,986 unique original questions. They are three trials, not fifteen trials
or 5,946 independently sampled questions.

The table reports arithmetic means over all three complete runs. Values after
± are **sample standard deviations in percentage points**, using denominator
`n - 1` with `n = 3`. They quantify repeat/host variability on this dataset;
they are not confidence intervals or generalization uncertainty estimates.

| Complete-corpus metric | Paired baseline mean ± sample SD | Frozen hybrid mean ± sample SD | Mean paired change |
|---|---:|---:|---:|
| Hit@10 | 88.1097% ± 0.0291 pp | 88.7319% ± 0.0771 pp | +0.6223 pp |
| Macro evidence recall@10 | 82.8899% ± 0.0136 pp | 83.3361% ± 0.0715 pp | +0.4462 pp |
| All-evidence recall@10 | 78.2543% ± 0.0000 pp | 78.3216% ± 0.0771 pp | +0.0673 pp |

The paired baseline is freshly reconstructed from the original separately
preserved first-40 inference block in each job. It uses the same unmodified
lexical candidate policy, cross-encoder and batching as the frozen neural
baseline. The development standalone-baseline comparison had already
verified identical rankings for all 304 development inputs. Baseline latency
is not measured in this shared-quality evaluation.

All three complete outcomes are retained. The score triplets below are
**Hit / macro evidence recall / all-evidence recall**, all at K=10.

| Trial | Fresh baseline | Frozen hybrid | Frozen non-regression gate |
|---|---|---|---|
| 1 | 88.0928% / 82.8776% / 78.2543% | 88.6478% / 83.2660% / 78.2543% | Pass; all-evidence ties |
| 2 | 88.1433% / 82.9045% / 78.2543% | 88.7487% / 83.3333% / 78.3047% | Pass; all three improve |
| 3 | 88.0928% / 82.8877% / 78.2543% | 88.7992% / 83.4090% / 78.4057% | Pass; all three improve |

The result uses the three-run mean, including the first all-evidence tie;
it does not select the highest-scoring run as the submission result. Earlier
submitted neural baseline runs remain separate historical measurements and
are not substituted for this comparison's same-run baselines.

## Paired improvements and losses

Each cell lists improvements / losses among the 1,982 scoreable questions.
The same questions recur across trials, so these columns should not be
summed and described as counts of distinct improved questions.

| Trial | Hit improvements / losses | Evidence-recall improvements / losses | All-evidence improvements / losses | Net all-evidence successes |
|---|---:|---:|---:|---:|
| 1 | 48 / 37 | 81 / 75 | 50 / 50 | +0 |
| 2 | 49 / 37 | 81 / 75 | 49 / 48 | +1 |
| 3 | 50 / 36 | 83 / 74 | 51 / 48 | +3 |

The complete all-evidence success count is 1,551 for every paired baseline,
versus 1,551, 1,552 and 1,554 for the hybrid. The mean gain therefore comes
from zero, one and three net successes per complete run. Model/runtime
variation remains visible: relative to trial 1, baseline ordered retrieval
lists differ on 387 and 215 inputs in trials 2 and 3; hybrid lists differ on
528 and 289. These are rank-list differences, not all scoring changes. Exact
cross-host neural determinism is not claimed.

## Conversations 2–9 regress on complete evidence in all three trials

The 1,680 scoreable questions in conversations 2–9 were excluded from this
round's parameter selection. Earlier project work had already exposed them,
so they remain an exposed regression subset rather than a fresh hidden
holdout. Their three-run means are:

| Metric on conversations 2–9 | Baseline mean | Hybrid mean | Difference |
|---|---:|---:|---:|
| Hit@10 | 87.7381% | 88.2738% | +0.5357 pp |
| Macro evidence recall@10 | 82.3363% | 82.6660% | +0.3296 pp |
| All-evidence recall@10 | 77.5595% | 77.4405% | -0.1190 pp |

Complete-evidence retrieval is worse in every execution:

| Trial | Baseline all-evidence | Hybrid all-evidence | Difference | Paired improvements / losses |
|---|---:|---:|---:|---:|
| 1 | 77.5595% (1303/1,680) | 77.3214% (1299/1,680) | -0.2381 pp | 41 / 45 |
| 2 | 77.5595% (1303/1,680) | 77.5000% (1302/1,680) | -0.0595 pp | 42 / 43 |
| 3 | 77.5595% (1303/1,680) | 77.5000% (1302/1,680) | -0.0595 pp | 42 / 43 |

Development conversations 0–1 supply net four, two and four additional
all-evidence successes, respectively, offsetting those subset losses in the
complete-corpus figures. This pattern limits the strength of a broad
improvement claim. It is disclosed before a submission replacement and is
not removed by reporting only the aggregate result.

The [pre-evaluation freeze](hybrid-freeze.json) rejects a candidate if any
of the three **complete-corpus** metrics regresses. It does not require every
subset or category to improve. Applying that unchanged rule makes all three
trials eligible; changing the scope of the rule after observing the results
would misrepresent the original selection procedure.

## Category means

Values are baseline → hybrid, averaging the three complete runs. The
verification JSON also retains every per-run category score and its sample
standard deviation.

| Category | Scoreable per trial | Hit@10 mean | Macro evidence recall@10 mean | All-evidence recall@10 mean |
|---|---:|---:|---:|---:|
| Multi-hop | 282 | 80.2600% → 82.5059% | 51.7740% → 54.0657% | 26.2411% → 27.7778% |
| Open-domain | 92 | 52.1739% → 57.2464% | 40.3535% → 45.7801% | 31.5217% → 37.3188% |
| Temporal | 321 | 83.8006% → 85.1506% | 81.0748% → 82.0267% | 78.5047% → 79.0239% |
| Adversarial | 446 | 95.0673% → 93.9462% | 94.9552% → 93.8341% | 94.8430% → 93.7220% |
| Single-hop | 841 | 92.6278% → 92.8656% | 92.2711% → 92.1918% | 91.9144% → 91.3199% |

Multi-hop all-evidence successes rise from 74 in every baseline to 78, 78
and 79 in the three hybrid runs. Its mean is still only **27.7778%** complete
evidence. Open-domain rises from 29 complete successes to 34, 34 and 35.
Temporal rises from 252 to 253, 254 and 254. Adversarial falls from 423 to
418 in every trial, and single-hop falls from 773 to 768 in every trial.
Single-hop macro evidence recall also decreases despite its slightly higher
hit rate. The stronger multi-hop and open-domain results do not erase these
consistent losses.

These metrics measure original evidence-ID retrieval. They do not measure
generated-answer correctness or successful abstention. The original
question/evidence/category mapping and all individual losses are preserved.

## Measured costs and mixed hardware

The candidate adds the project's pinned semantic model to the existing local
cross-encoder. This adds **127,535,388 bytes** of ONNX weights and tokenizer
data. Inference uses the frozen two cross-encoder threads and one semantic
thread. No reader, judge or remote inference API participates.

Candidate per-query search timing ends before baseline-quality
postprocessing and excludes model initialization and source indexing.
Baseline timing is **unmeasured (`null`)** in every run and its per-question
rows omit latency. The full trial series consequently cannot establish a
paired speedup or slowdown against the baseline.

| Trial | Candidate mean, ms | Candidate p50, ms | Candidate p95, ms | Sum of shard indexing, seconds | Sum of worker elapsed time, seconds |
|---|---:|---:|---:|---:|---:|
| 1 | 904.47 | 802.92 | 1849.63 | 93.456 | 1895.295 |
| 2 | 1055.63 | 980.79 | 1837.15 | 101.767 | 2204.348 |
| 3 | 824.81 | 845.82 | 1093.11 | 75.675 | 1719.520 |

The **mean of the three run p50 values is 876.51 ms**, with sample SD
92.82 ms. The mean of the run mean latencies is 928.30 ms, with sample SD
117.24 ms. These values are distinct from pooling all 5,958 timed queries:
that pooled distribution has p50 **883.40 ms**, p95 **1,755.64 ms**, and mean
928.30 ms. The mean of the run p95 values is 1,593.30 ms. The separate
statistics are retained to prevent a mean of medians being described as a
pooled median.

The 15 jobs report four CPU models: AMD EPYC 7763, EPYC 9V45, EPYC 9V74 and
Intel Xeon Platinum 8573C. Models vary within trials. CPU model strings are
not claims about allocated core counts, and the pooled timing cannot be
presented as a measurement on one standardized host. Worker-duration sums
are neither end-to-end workflow elapsed time nor CPU-seconds: jobs run
concurrently and setup, installation, model download and scheduling occur
outside those clocks. Individual hardware and timing receipts remain in the
verification JSON and original archives.

## Independent audit and execution identity

The initial [first-trial checkpoint](FIRST-TRIAL.md) and its
[verification record](first-trial-verification.json) are preserved unchanged.
[final-three-trial-verification.json](final-three-trial-verification.json)
adds the independent repeat audits, all three means/sample SDs, paired losses,
subset/category scores, costs and output identities.

| Execution | CI run | Source commit | Complete trials |
|---|---|---|---:|
| Initial candidate | [48711223964](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48711223964) | `653dce2fc023fadbf422fb77e62c09f6017edc17` | 1 |
| Unchanged repeats | [48713461777](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48713461777) | `fd77b6cd10d8f687376f473e2b0240e7ba8816a0` | 2 and 3 |

The commits differ because the repeat workflow packages the two subsequent
executions. The eight frozen retrieval/harness files are identical, and the
same freeze, models, core, data and scorer are used. The freeze SHA-256 is
`4507d22393a20ce7401e81186c464161d34bdebb0213c0cf2be8c37b1593b16a`.
Core source remains pinned to `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`;
MemOS data/scorer remain at `aa01c7e9efddf81a2b0ab75747315ca7431a7ebc`.

The independent repeat audit verifies:

- All 12 new ZIP byte lengths and digests against the live Actions artifact
  API, and every one of their 82 extracted files against archive bytes.
  Combined with the preserved initial audit, all 18 ZIPs and 123 original
  extracted files are covered.
- Both complete runs contain five disjoint correct conversation pairs. Their
  source receipts bind trial/run identity, native backend, actual workflow
  hash, all source/core hashes, dataset and scorer identities, exact model
  byte lengths/hashes/immutable URLs, and pinned inference-package versions.
- The eight frozen source files and 32 core source files match their freeze.
  All ten repeat-shard runtime snapshots and worker-reported versions agree
  with Python 3.12, ONNX Runtime 1.24.3, tokenizers 0.22.2, NumPy 2.4.3 and
  Node 24 requirements. Actual minor versions remain recorded.
- Fresh independent invocations of the unchanged aggregator and official
  scorer reproduce each repeat's summary and both complete 1,986-row output
  files **byte-for-byte**. The initial independently reproduced files are
  checked against the preserved first-trial verification hashes.
- The aggregator checks every original question and gold/category identity,
  conversation coverage, source membership, result uniqueness, the K=10
  bound, scoreable counts and timing-field semantics before scoring.
  Independent paired counts agree with the CI reports and gate decisions.

No new neural inference was run for this audit. The model byte guards were
executed on the original CI machines before inference; this independent
review checks their immutable receipts and archive content, not the state
of machines after completion.

## Preserved artifacts and publication scope

All three artifact manifests retain original artifact IDs, archive sizes,
SHA-256 values, source commits and locations:

- [Trial 1 metadata](hosted-artifacts-20261211/trial-1-artifacts.json) and
  [complete bundle](hosted-artifacts-20261211/trial-1-complete.zip).
- [Trial 2 metadata](hosted-artifacts-20261211/trial-2-artifacts.json) and
  [complete bundle](hosted-artifacts-20261211/trial-2-complete.zip).
- [Trial 3 metadata](hosted-artifacts-20261211/trial-3-artifacts.json) and
  [complete bundle](hosted-artifacts-20261211/trial-3-complete.zip).

Each manifest links its five original shard archives. The selected
configuration and rejected development configurations remain in the
[development report](README.md); the source parameters have not changed
between selection and any complete trial.

Use the complete three-run mean for the reproducible submission update and
retain the prior baseline submission. Publish the category/subset declines,
the small all-evidence gain, hardware variability and unmeasured baseline
latency with the improved mean scores. Upstream acceptance and any official
leaderboard position remain separate from a completed local/hosted result.
