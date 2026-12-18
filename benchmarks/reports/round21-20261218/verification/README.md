# Regression checks on the optional ledger build

[PR 23](https://github.com/Afloat16/AI-Memory-Book/pull/23) adds one source
module to [PR 22](https://github.com/Afloat16/AI-Memory-Book/pull/22).
The earlier submissions pin the exact tested package on PR 22. We separately
built the native extension from f610357cdb85e23dd1f33c30ddc582932ab03f58
and replayed the following checks. We did not submit redundant configurations
for equivalent results.

| Test | New checkout | Comparison with the submitted version |
| --- | --- | --- |
| AMB LegalBench-RAG mini, neutral | [88.50723%](legalbench.json) | [776 matching rows](comparison.json) after excluding latency and empty raw responses |
| MemoryStackBench | [33/33 safety and 18/18 auditability](memory-stack.json) | Identical matched replay except for product revision |
| PrecisionMemBench | [77/77 with 43 active, 12/12 session](precision.json) | Three fresh HTTP runs, identical scoring rows |
| ADEBench citations | [118 spans across 48 prompts](../../round20-20261218/ade/refs.json) | Identical text, references and abstentions on both public sets |
| AMA interaction inputs | [30 episodes](../ama/) | Identical reader inputs, 3,610 events recovered |

These are checks performed by the project. Only the matching
[PR 22 wrapper](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50215993942/job/154871731578)
ran through Docker. PR 23's local PrecisionMemBench wrapper updated the
provider revision and recomputed both source and bundle manifests. Its
service and scoring code stayed the same. The reported latency varies by
host and scheduling. We make no cross-system speed claim.

## Replay

Use the setup from [round 20](../../round20-20261218/) and change the project
checkout to the full PR 23 revision above. For MemoryStackBench, substitute
that revision for the current checkout and verifier revision. For ADEBench,
repeat compare_refs.py. For PrecisionMemBench, use the manifest digest in
[verify_pin.py](verify_pin.py), place the earlier precision directory on
PYTHONPATH for audit.py and use the previous results.json as comparison.
For AMB, run the original evaluator with the heading provider and use the
[submitted archive](https://github.com/Afloat16/agent-memory-benchmark/blob/f2577ec612e3d7c226146f9802e7139a2bea4f17/outputs/legalbench-rag/ai-memory-book-heading/retrieval/mini.json.gz)
and the resulting uncompressed JSON.

```sh
python -B compare_legal.py "$SUBMITTED_GZIP" "$REPLAY_JSON" | diff -u comparison.json -
```
