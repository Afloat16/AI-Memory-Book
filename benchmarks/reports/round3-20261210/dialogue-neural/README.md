# Frozen optional neural dialogue candidate

This candidate was frozen on conversations 0–1 before the current full evaluation. `neural-freeze.json` preserves source/model hashes and all development metrics. The underlying public data was used in earlier project rounds; this is a current-round holdout, not a new private benchmark.

Development Hit@10 is 90.0662%, evidence recall 85.9327%, and all-evidence recall 82.1192%. These are development scores only. The first full local inference and three independent CI repeats are pending at the time of this commit; no full-corpus neural score or accepted leaderboard rank is claimed.

Retrieval supplies forty raw utterance candidates, computes local cross-encoder scores for each utterance and its neighboring context, and returns at most ten individual original utterances. It never receives benchmark IDs, answers, evidence labels, or previous QA history.

The frozen model is Apache-2.0 `cross-encoder/ms-marco-MiniLM-L6-v2` revision `233902d25c440f23af6f7d6e94d2946bac0bee0a`, using its quantized ONNX export. Weights are fetched from the immutable revision and verified by SHA-256; they are not committed here. Inference uses CPU only, two threads, 384 tokens, and batches of sixteen. Reader, judge, embeddings, and remote inference APIs are absent.

Run `.github/workflows/dialogue-neural.yml` for three isolated fresh inferences. Each run validates the unchanged MemOS input and scorer, source-coordinate membership and uniqueness, all 1,986 inputs, and independent metrics for the 1,982 scoreable questions.
