# Round 6: cached context-novelty development screen (2026-12-12)

The immutable starting point is merged main `f128f3094f839942e6755fb8c629ed5b8a6d7714`. This is a new
development branch, not a reopened prior PR or a new submission. The exact
Round 5 control, 105 source-hash development inputs, original feature
receipts, input pins and official metric are fixed in [plan.json](plan.json).
The three new policies change only the positive context-minus-own contribution
according to overlap with selected original turns. First five, candidates,
models and output cap remain unchanged. They are not the previously rejected
native anchors, legal boundaries, cache reuse or coverage shortcut.

The source-only selector and the unchanged official scorer are run in separate
processes. No model inference is performed in this cached screen. It is
historical development only; no score gain, runtime gain, independent holdout
result or leaderboard position is claimed until the actual receipts are
available. Any passing candidate needs the separate frozen full gate and
independent evaluation declared in the plan. No score manifest is changed.

The public standard runner job has a 10-minute limit and retains the full
ranking and per-question scoring receipts (including failed candidates), but
does not upload raw input texts or model files. The prior scientific and
submission records are preserved without alteration.

## Full result recovered on 2026-12-13

The complete candidate **failed** the original first-trial gate. The score-only checksum correction is verified, the independent audit passes, and the conditional repeats are stopped. Current external best scores remain unchanged. See [FINAL-RESULT.md](FINAL-RESULT.md) for exact results, preserved losses and the cross-host prefix drift.
