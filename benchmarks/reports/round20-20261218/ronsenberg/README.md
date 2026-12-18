# Agent Memory Benchmarks · score thresholds on 18 December 2026

At the [current upstream revision](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/41b0027954b5b083998f20c5d2e0a32789bb2e2d/RESULTS.md),
the highest observed judge accuracy at k=10 was 73.9% on LoCoMo (1,986
questions) and 78.7% on LongMemEval xs-shared (151 questions). Both values
belong to Fraise 0.4.4. LoCoMo has ten k=10 rows, nine judged and eight
distinct projects. LongMemEval has eight judged rows from seven projects.
The highest observed memory lift at k=10 was 52.2% for Cognee and 70.9%
for LangMem respectively. The [axis maxima](maxima.json) also show the
actual number of hits seen per question at each k.

The [methodology](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/41b0027954b5b083998f20c5d2e0a32789bb2e2d/METHODOLOGY.md)
defines multiple axes, discourages comparisons across unequal hits per
question and explicitly withdrew retrieval-only scoring. No single
winner or universal tiebreak is defined. The measured rows use Claude
Haiku 5.5 for questions and judging. An offline search test cannot be
compared to their answer accuracy. The [inclusion issue](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311)
remains open. No scored AI-Memory-Book entry is claimed.

To reproduce, download the pinned RESULTS.md and run the following locally.

```sh
python audit.py RESULTS.md > check.json
cmp check.json maxima.json
```
