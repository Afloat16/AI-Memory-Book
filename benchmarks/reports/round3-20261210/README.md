# Round 3: source retrieval and multi-leaderboard evaluation

The section provider is now published for review at AMB fork commit `100c6c0725645b2a3199bf972fb0ad42ded1d0bd`. The unchanged identity provider retains77/77 on the AMB PrecisionMemBench port. The new full LegalBench-RAG run reaches85.8009% mean marked-character recall, up from78.4196%, with a separate current-round509-question check improvement from79.6638% to85.1171%. [Full source audit and all regressions](legalbench-rag/full-report.md).

Original LongMemEval-S uses all500 original questions, including30 abstentions, and the unchanged MemOS scorer. Three fresh runs reproduce native99.8% Hit@20/95.6% all-evidence, and the separate lexical candidate99.6%/96.6%. [Full protocol and limits](longmemeval-s/REPORT.md). These are separate configurations; their best metric columns are not mixed. Artifacts are published at MemOS fork commit `d3912fd6196e42157b0f36a51a897d841d2c40ed`.

The frozen optional neural dialogue route is undergoing its first full local run and three isolated hosted runs. Its development-only results and pinned sources are in [dialogue-neural](dialogue-neural/README.md). No complete neural score or accepted rank is claimed in this intermediate checkpoint.

The [rejected legal neural screen](neural-screen/README.md) preserves every scored development variant. Historical use of these public datasets is disclosed throughout. Official leaderboard acceptance is still external to these local/project measurements.

## Reproduce

```bash
bash benchmarks/replay_sections.sh /absolute/fresh-section-directory
CC=gcc bash benchmarks/replay_longmemeval.sh /absolute/fresh-longmemeval-directory
```

The commands fetch immutable published revisions, rebuild native code, run full retrieval and unchanged scoring, and require exact source/ranking agreement. See the subreports for full counts, dependencies, budgets, development selection, and limitations.
