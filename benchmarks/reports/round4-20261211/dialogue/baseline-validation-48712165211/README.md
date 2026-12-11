# Supplemental original-neural regression — run 48712165211

Three standalone jobs of the **original frozen neural dialogue retriever**
completed after PR #10 triggered its existing validation workflow. This is
supplemental original-provider evidence. It adds no hybrid trial, replaces
none of the hybrid experiment's paired fresh baselines, and does not replace
or combine with the previously submitted three-run neural mean.

[Workflow 48712165211](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48712165211)
has head `ada93ff57ef7b20dba440a98da718c48e91d54c6`. Each isolated job runs
all 1,986 original inputs; the unmodified upstream scorer counts 1,982
questions with evidence and retains the four empty-evidence records. The
`trial: 1` labels inside individual artifacts are the original harness's
one-run argument; archive repeat numbers distinguish the three separate jobs.

## Exact new neural results

| Supplemental job | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 | Neural search p50 | Reported host CPU |
|---|---:|---:|---:|---:|---|
| 1 | 88.09283552% | 82.85655518% | 78.20383451% | 1006.56 ms | AMD EPYC 7763 64-Core Processor |
| 2 | 88.09283552% | 82.88766853% | 78.25428860% | 338.92 ms | AMD EPYC 9V45 96-Core Processor |
| 3 | 88.09283552% | 82.85655518% | 78.20383451% | 991.90 ms | AMD EPYC 7763 64-Core Processor |

Each file also contains a separately executed **lexical** provider, called
`baseline` in the original harness. Its three metric values remain
82.49243189% Hit, 77.20012616% macro evidence recall and 72.60343088%
all-evidence in every new job. This naming must not be confused with the
**neural** paired baseline used in the separate hybrid experiment.

## Comparison with the previous standalone three-run record

The previous record is [the archived hosted audit](../../../round3-20261210/dialogue-neural/hosted-receipt-audit-20261211.json).
All three supplemental jobs are included in the following new means; there
is no best-of-three selection. Sample SD uses `n−1` over these three jobs.

| Neural metric | Previous three-run mean | New supplemental three-run mean | New sample SD | New minus previous |
|---|---:|---:|---:|---:|
| Hit@10 | 88.09283552% | 88.09283552% | 0.000000 pp | +0.000000 pp |
| Macro evidence recall@10 | 82.87729742% | 82.86692630% | 0.017963 pp | -0.010371 pp |
| All-evidence recall@10 | 78.23747057% | 78.22065254% | 0.029130 pp | -0.016818 pp |

The new hit rate agrees with the prior mean. Macro and all-evidence recall
are slightly lower. Both quality levels observed here already appeared in
the earlier three-run record, with a different frequency of each. The old
submitted means remain historical results rather than being silently
recomputed or replaced.

The recorded processors and search timings differ. Jobs 1 and 3 have equal
quality metrics; job 2 has slightly higher macro/all-evidence recall and a
lower measured p50. This association does not establish the cause of rank
variation. These standalone timings are not substituted for the unmeasured
neural baseline latency in the hybrid shared-quality runs.

## Independent verification

[verification.json](verification.json) records the checks:

- All three original ZIP byte lengths and SHA-256 values match the live
  GitHub artifact API. All twelve extracted files match their archive bytes.
- Recorded core/upstream revisions, retriever/harness and model identities
  agree across jobs and with the original frozen sources. No parameter or
  inference-source change is introduced by this audit.
- A fresh offline invocation of the original upstream `aggregateMetrics`
  implementation verifies every original question, gold/category identity,
  conversation source membership, unique result ID and K=10 bound for all
  six complete variant outputs.
- Recomputed at5, at10, category, development/subset and latency statistics
  exactly match `measurement.json`; the at10 results also match the preserved
  `independent-comparison.json`. Per-question relevant-count fields, output
  hashes and ordered-rank hashes agree.

The data is pinned to SHA-256
`79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`,
and the unchanged official scorer to
`b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8`.
Core and MemOS revisions remain `856775d4e0d7fde81fb7ccc922b9922dff2cdd7f`
and `aa01c7e9efddf81a2b0ab75747315ca7431a7ebc`. This audit performs no new
inference. Historical `heldout29` names in the old artifact schema do not
make previously exposed public conversations a fresh hidden holdout.

## Original evidence

- [Artifact API identities](artifact-api-receipts.json).
- [Original job 1 ZIP](neural-repeat-1.zip), [job 2 ZIP](neural-repeat-2.zip),
  and [job 3 ZIP](neural-repeat-3.zip).
- [Separately published hybrid three-trial report](../FINAL-THREE-TRIALS.md).

The original ZIPs and both prior/hybrid result sets remain unchanged. No
additional leaderboard score or accepted rank is claimed by this archive.
