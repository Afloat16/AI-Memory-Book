# Round 12 — literal-anchor recall and live-note backfill development

Stacked on round 11 (87bca6af9e5b8b43f9c9b78ca6498bd873847298). No default
MemoryBook ranking, indexing, benchmark data, evaluator or scoring code is
changed. No model API was used. Results are **local public-set development**,
not submitted, accepted, hidden-set or organizer-ranked scores.

## Opt-in precision policy

`memory_book.anchored_recall.recall(book, query, project=...)` calls ordinary
recall once and checks case-marked literal name words in the returned excerpts.
A missing literal word causes a bounded abstention. A single name retains only
excerpts containing that word; several names preserve the native multi-source
context when all are present. The policy cannot establish archive absence,
infer names from lowercase text, resolve aliases, distinguish all common nouns
from names, or guarantee evidence sufficiency. Aliases, paraphrases and indirect
evidence can be missed; do not enable by default. Semantic, explicit-token and
occurrence requests bypass this policy. Existing native temporal diagnostics
still describe the original native candidate pool, not the selected subset.

The rule uses no gold labels, question IDs, dataset metadata or benchmark-name
routing. Seven authored tests verify scope, unchanged native defaults, exact
source identity, missing words, case normalization, multiple names and occurrence
behavior; both text backends pass.

## ADEBench local public evaluation

Evaluator: adecubed/adebench at 02784f2b66ee4b1632850fd0142fa6c64c5ccaac.
Three fresh databases per arm and per set, 12 completed runs total, same host
Python 3.12.16, compiled native C backend. The merged upstream adapter was used
for baseline; the development-only subclass in `round12_adapter.py` delegates
the same recall call to the opt-in provider API. Its inherited health report
still describes the baseline defaults; the report config correctly names the
development adapter and this README documents the additional policy.

| Set / measure | Native baseline (three) | Literal-anchor (three) |
|---|---:|---:|
| quick Core / 55 | 37.9, 37.9, 37.9 | 40.4, 40.4, 40.4 |
| public2 Core / 55 | 38.8, 38.8, 38.8 | 43.5, 43.5, 43.5 |
| quick abstention PASS / 4 | 2, 2, 2 | 4, 4, 4 |
| public2 abstention PASS / 12 | 2, 2, 2 | 12, 12, 12 |

Door, update and time section scores are unchanged; no status loss on aligned
public door/abstention cases. Time probes have run-specific labels. All twelve
runs had zero ERROR/SKIP in scored sections, with all 55 Core points measured.
The unscored write-back diagnostic still fails 2/2 checks. The public sets were
already exposed during previous rounds; scores do not establish generalization.
Only quick Core is used for the current upstream site rank; its leader is still
well ahead. Do not read the public2 result as a rank. No new submission was made
because upstream PR #8 was already merged and the organizers handle registration.

See [summary](ade-summary.json) and [original JSON reports, logs and imports](ade-raw/).
Native build: `CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace`
from the provider root. Clone and checkout the evaluator at the revision above,
then `bash benchmarks/reports/round12-20261216/reproduce_ade.sh /path/to/adebench /new/output`.
The original runs used the same importer and evaluator commands, with concurrent
independent processes for some trials; the convenience replay is sequential.
No latency-comparison claim. Current host wall-clock dates are preserved in raw
reports. All raw report hashes are retained; the scorer is upstream site.core.

## Live note invalidation

Round 11 could return empty evidence if its top-ranked indexed note was changed
or deleted before sync, despite a valid second note. An invalid UTF-8 file or a
symlink introduced after sync could instead abort retrieval. The revised
CurrentEvidence verifies the initial candidates, then backfills from broader
native recall only after invalid/duplicate hits. Initial valid order is preserved;
at most 50 distinct note identities are inspected. Healthy top hits perform
one native recall. Rule retrieval is unchanged. This is a bounded check under the
single-writer contract, not a race-free hostile-filesystem guarantee.

Independent authored probe: 60 cases per backend, each paired previous vs new:
12 healthy, 12 unsynced changes, 12 deletions, 12 invalid UTF-8, 12 symlinks.
Each backend improved 12/60 to 60/60 (invalidated-note cases 0/48 to 48/48).
The prior backend raised 24 errors in the UTF-8/symlink cases; the candidate
raised none. All 15 targeted tests passed on each backend, with no skips on
this host. Raw results: [native](note-native.json), [Python](note-python.json).
To repeat, use `git show 87bca6af:benchmarks/current_evidence.py > /tmp/round11-current.py`
and `PYTHONPATH=src:. MEMORY_BOOK_TEXT_BACKEND=native python benchmarks/reports/round12-20261216/note_regression.py --baseline /tmp/round11-current.py`
(or force the Python backend). Symlink probes require host symlink support.

The unchanged ColdStack v1 public runner from Afloat16/coldstack preview
2979fa57d4244e16e9971a24d6aa8ba78b549315 was rerun for AI-Memory-Book alone:
100% facts, compactions, valid citations, deletion and cross-project look-alike
checks; 0% stale bleed; mean 16.6 tokens; warm p50 2.46 ms. This is a
single-system regression only and does not replace the prior four-system
comparison. [Raw public run](cold-open/leaderboard.json).
No organizer-held split. No upstream ColdStack submission or unauthorized DCO sign-off.
