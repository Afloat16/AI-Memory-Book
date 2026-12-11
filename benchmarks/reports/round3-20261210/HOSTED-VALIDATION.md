# Round 3 hosted validation completed

The frozen Round 3 jobs completed on 2026-12-10. This record links the actual hosted executions and preserves their observed variation. It completes the pending hosted-validation status in the original report snapshots.

## Sources and replay status

The section and original LongMemEval jobs ran at `fb86bde26618f4d60eb0d5a395768b6f9e99e6dc`. All 15 checks attached to that source revision succeeded, including core Python 3.10 and 3.12–3.15, three installer platforms, MCP, browser reader, container, AMB, section and original LongMemEval checks. Full check URLs and structured measurements are in [hosted-validation.json](hosted-validation.json).

The three neural jobs ran at `e2c58e5ff9f330b7cf051ca57124b35c464f25f5`. The next commit changed none of their frozen source, model, replay or audit files. Its only neural-workflow change limited the pull-request trigger to opened/reopened events; the runtime steps stayed the same. These are earlier runs of unchanged neural code, not new executions at the later revision.

## Neural dialogue retrieval

[Hosted workflow with all three completed jobs](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48510514667).

Every job ingested the original ten conversations and evaluated all 1,986 inputs. The unchanged MemOS scorer computes retrieval metrics for the 1,982 questions with evidence. Each independent audit checked source membership and uniqueness, a maximum of ten individual original utterances per result, and exact agreement with the scorer's metrics.

| Hosted repeat | Hit@10 | Evidence recall@10 | All-evidence recall@10 | Hit gains / losses vs baseline |
|---|---:|---:|---:|---:|
| [1](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48510514667/job/149027265423) | 88.0928% | 82.8566% | 78.2038% | 117 / 6 |
| [2](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48510514667/job/149027266364) | 88.0928% | 82.8877% | 78.2543% | 118 / 7 |
| [3](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48510514667/job/149027265900) | 88.0928% | 82.8877% | 78.2543% | 118 / 7 |

The baseline was 82.4924% Hit@10, 77.2001% evidence recall and 72.6034% all-evidence recall in all three jobs. Neural ranked-output hashes differ between repeat 1 and repeats 2–3. The observed neural result is therefore a range across runs, even though the rounded Hit rate agrees. The cause of this variation has not been established; no bit-for-bit cross-run reproducibility claim is made.

For conversations 2–9, the current-round check contains 1,680 scoreable questions. Neural Hit@10 was 87.6786–87.7381%, compared with the unchanged baseline's 82.0833%; neural all-evidence recall was 77.5000–77.5595%, compared with 71.9643%. These public conversations had appeared in prior project rounds. They are not a new private test. Frozen development scores remain separate from these fresh-inference measurements.

The structured record retains all reported metrics and paired regressions for every repeat. Each linked job uploaded its original per-question receipts and independent comparison; their artifact links are retained with the job records. No new local neural execution is claimed here.

## Section retrieval

The [fresh section replay](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48513109344/job/149036129638) passed all six synthetic contracts and verified all 776 questions, all 714 original stored documents, the source audit and exact score 0.8580086302274574 (85.8009% mean marked-character recall). The wrapper already pins AMB revision `100c6c0725645b2a3199bf972fb0ad42ded1d0bd`.

## Original LongMemEval-S

The [fresh LongMemEval replay](https://github.com/Afloat16/AI-Memory-Book/actions/runs/48513109344/job/149036130183) completed three runs for each method. All 500 questions, including 30 abstention examples, were retained. Rankings and metrics matched the references exactly across all three repeats. The wrapper already pins MemOS revision `d3912fd6196e42157b0f36a51a897d841d2c40ed`.

| Configuration | Hit@20 | Evidence recall@20 | All-evidence recall@20 |
|---|---:|---:|---:|
| Unchanged native retrieval | 99.8% | 97.9700% | 95.6% |
| Frozen optional lexical retrieval | 99.6% | 98.2667% | 96.6% |

Each complete row describes one configuration. The two configurations' best columns are not combined.

## Historical records

The section and LongMemEval subreports and their bundle manifests preserve the original audited snapshots and checksums. Their earlier statements about pending publication pins or a pending network bootstrap describe that earlier checkpoint. The immutable revisions and successful hosted replays linked above complete those steps. Original freezes, source code, scorer code, development history and reference measurements remain intact.

These results establish project retrieval measurements. Upstream submission acceptance and any official leaderboard placement remain separate.
