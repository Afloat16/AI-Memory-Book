# BEAM 100K · archive selector checkpoint

**Incomplete grading. No new score is claimed.** The [earlier complete evaluation](../../round22-20261218/beam100k/) remains the reported result at 75.90 over 400 questions with 878 judgments. This directory records a separate attempt on the same public data with expanded retrieval, extra instructions and a different model. The [workflow and data notes](PIPELINE.md) give the frozen revision, prompts, commands and recovery procedure.

Afloat16 used the original 400 questions and answer template on December 18, 2026. All questions had an answer from gpt-6.2-sol high before any judgment. A reservation guard interrupted the first reader stage at 377. Continuation used all 377 unmodified and filled the other 23 with unchanged settings. Total reader input was 6,731,807 tokens including instructions, and output was 308,097 tokens. The full reader receipt SHA-256 is `c7a7e885bedd38247ad30caf196899e278e5a6ccaa670b0894a8eefdf1c5780e`.

The judge was gpt-4o-mini-2024-07-18 using the unmodified upstream messages and temperature zero. It hit HTTP 429. At this checkpoint we retained all 374 complete question-level judgment lists, including 807 usable responses with no parse failure. There were 819 metered responses. Twelve judgments from unfinished lists were lost on interruption. The partial checkpoint SHA-256 is `4419bc51c938bc570c9054c89b70c0872208c0e76d5c5ef39df8228cc76403b3`. None of these 374 questions is eligible for a retry. The [remaining 71 requests](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50251841758/job/154988844080) are fixed by digest for 26 unresolved positions. No answer is regenerated and no prior score is used to fill missing judgments.

[Partial records](partial.json) include only the completed lists. Run `python -B verify_partial.py` to recompute their atomic scores and bound the full result by assigning 0 and 1 respectively to every unscored question. The possible range is 69.883660 to 76.383660 on a 0–100 scale. Even the upper endpoint rounds to 76.38 at two decimals. This range is a diagnostic and must never appear in a score cell. See [retrieval coverage](coverage.json) for a separate post-freeze check.

### End of the recovery attempt

The [single-worker recovery job](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50251841758/job/154988844080)
received only HTTP 429 responses for its first pending request and stopped
at the transport retry limit. It received no new judgment. The unprocessed
subset remains exactly 71 requests across 26 questions. The saved reader
array, the earlier complete judgment lists and the endpoints above are
unchanged. No alternate model was used.
