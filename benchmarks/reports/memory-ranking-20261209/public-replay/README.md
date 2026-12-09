# Public retrieval regression replay

All eight fixed runs completed on the December 9 source revision. This is a
repeat of the already-observed public material, not a new quality holdout or
an official leaderboard evaluation.

- [Completed workflow](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48225023865)
- Source: `f9e8b8a42954637b1273bc038c9d82ab9a1da2b5`
- Tested merge checkout: `55e5d7ae52829ab0249ca648758cc5bd3d2818fd`
- Both commits have tree `37491620c7b49005b30e4c6af34bead11ee310b8`.
- Original Actions artifact: `16247507309`, 9,097,856 bytes.
- ZIP SHA-256: `268a4b3661a87c9e191ade1d15a2262c4abec33dab8515896d4f636cbe79dae6`.
- Actions reports its expiry as `2027-01-08T04:06:43Z`.

The [independent audit](independent-audit.json) verified the ZIP digest and CRC,
all 75 artifact-manifest files, 43 source files against both the captured source
and the local tested checkout, eight compressed and decompressed trace digests,
exact ordered query IDs, original denominators, and context/result budgets.
All 4,972 method-query records match the retained December 8 per-query
diagnostic metrics and context lengths. Timing is excluded from this historical
comparison; whole prior payload byte equality is not claimed.

| Dataset / partition | Queries per method | Eligible questions | Gold source units | Native full units | Complete-turn-v2 full units |
|---|---:|---:|---:|---:|---:|
| LoCoMo development | 304 | 231 | 309 | 147 | 175 |
| LoCoMo test | 1,682 | 1,305 | 2,054 | 969 | 1,047 |
| LongMemEval development | 100 | 90 | 176 | 53 | 53 |
| LongMemEval test, full original partition | 400 | 380 | 710 | 214 | 223 |
| LongMemEval test, family-clean subset | 389 | 374 | 699 | 213 | 222 |

The family-clean subset excludes 11 test questions whose question family is
also present in development. It is a subset of the 400-question test partition,
not an extra run or an additional independent denominator. Gold-unit totals
apply only to eligible answerable questions, following the frozen scorer.

## What is preserved here

The eight original `summary.json` files, source and trace manifests, source
receipt, run matrix, download receipts, and attribution notice are copied
byte-for-byte. `independent-audit.json` and this README are additional audit
documents.

`artifact-manifest.json`, `source-manifest.json`, and `trace-manifest.json`
describe the **complete original Actions artifact**, not just this directory.
That artifact contains all original full traces and its captured source tree;
download it from the workflow while it remains available. This directory does
not duplicate raw benchmark text or the complete source snapshot. The pinned
source, dataset hashes, original protocol, and workflow remain available for
reproduction after artifact expiry.
