# AMA-Bench · 71.36% on the public test set

We measured **71.36%** with a single judge configuration. This exceeds
starhop's published 68.09208% by **3.26792 percentage points** on the same
24-cell formula. It is a development comparison with a different reader
backbone. We have no organizer score for this candidate. Our December 17
submission remains separate. The [Space](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/app.py#L1136-L1140)
allows one submission per user per week and recomputes official scores.

## What changed

A diagnostic review of public errors found that visiting a location,
operating on it and moving something into it were often conflated. We
added an [action index](ledger.py) over direct objects, verbs,
transfer sources and destinations. The indexed history retains all
observations and separates repeated action menus from executed actions.
A new reader instruction distinguishes these operations. This is a
joint retrieval and prompt change. We inspected public examples and scores
during design, so this is not an estimate on unseen data.

We fixed the [whole interaction-domain run](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50216513190)
before generating new predictions. It replaces all 30 interaction episodes
(360 questions) with GPT-6.2 Sol high and keeps all 178 other episodes from
the same reader plus their original GPT-5.4 regrade. We regenerated every
interaction answer without reference answers or previous predictions.
Only the subsequent, isolated evaluation stage combines predictions and
references. We did not choose between replies or judge versions per question.
No other domain or grader changed. The frozen policy uses the public domain
label to choose the representation.

| Metric | Before indexing | After indexing |
| --- | ---: | ---: |
| Interaction A | 50.82% | 100.00% |
| Interaction B | 81.11% | 83.33% |
| Interaction C | 62.67% | 71.33% |
| Interaction D | 47.46% | 61.02% |
| Interaction mean | 60.515% | 78.920% |
| All 24 cells | 68.2925% | 71.3600% |
| Raw passes | 1,734 | 1,787 |

The [final validator output](indexed-score.json) has 208 episodes and
2,496 scored questions, no gaps and no skipped episodes. The paired
[check](indexed-check.json) found 65 gains and 12 losses. With the
same seed and domain-stratified episode resampling described below,
9,970 of 10,000 draws exceeded the fixed public leader. The central
95% range was 69.11% to 73.68%. This cannot account for different
models or official regrading. Software and Game still trail starhop by
4.53 and 2.43 points respectively.

For private reproduction use the six-domain regrade, question metadata,
decrypted interaction predictions and raw yes/no decisions, in original order.

```sh
python -B assemble.py "$REGRADED" "$QUESTIONS" "$NEW_ROWS" "$NEW_DECISIONS" "$FINAL"
python -B check.py "$REGRADED" "$FINAL" "$QUESTIONS" "$BOARD" index | diff -u indexed-check.json -
```

The final SHA-256 is
`733e9311e94c27924e979eaf0ae0cebb357a8fc59d3d8d33ef32e576ee528462`.
The [reader receipt](reader-usage.json) and [judge receipt](state-judge-usage.json)
contain counts and conservative limits in microdollars. The two stages
used 30 reader and 360 judge calls. Credentials, predictions, prompts with
references and individual decisions are excluded from this report.

## Baseline regrade on frozen answers

The original [round 19 reader](../../round19-20261218/ama/) used GPT-6.2 Sol
and a separate, batched GPT-6.1 Terra self-judge. The 70.50% self-score was
sensitive to the choice of judge. We regraded the **same 2,496 answers** at
one call per question with the
[AMA-Hub evaluator](https://github.com/AMA-Bench/AMA-Hub/blob/ddfd319e0be33424288c13806f1eafc63e625b59/utils/evaluation_metrics.py)
and GPT-5.4. This produced **68.2925%**. The raw fraction was 1,734/2,496.
We checked every string, question ID, order and episode against the original file.
Only judge booleans changed. The two judges disagreed on 350 questions, with
151 gains and 199 losses.

[Published verified rows](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/data/agent.jsonl)
use Qwen3-32B. The highest 24-cell mean in this snapshot was starhop at
68.09208%. The observed difference of 0.20042 points is **not a controlled
comparison**. We used a different answering model. We do not have the organizer's
private adjudication, token settings or paired outcomes for the leader. Public
data informed development. Our developer-side regrade is not a leaderboard result.

The [job](https://github.com/Afloat16/AI-Memory-Book/actions/runs/50214893484/job/154868108957)
used the [precommitted model order and transport](https://github.com/Afloat16/AI-Memory-Book/tree/48c01a7f22764b3a35330a3bb6837df94af1f442/benchmarks/ama_judge20).
Neither the initial GPT-5 mini attempt nor the versioned mini attempt returned a
judgment. The first available judge was gpt-5.4-2026-03-05. All 2,496 decisions
were literal yes or no. We supplied the public evaluator with its original
question, gold answer, prediction, task description, task type and episode ID.
The Responses transport used reasoning effort none and max output 2,048.
This differs from the minimal setting in the generic upstream GPT-5 client.
No reference answers entered the reader.

## Sensitivity and reproduction

We used the Space's [validator and scorer](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/submission.py)
and independently recomputed the mean of 24 cells rounded to four decimals.
See [development-score.json](development-score.json) and [check.json](check.json).
Across 10,000 episode resamples with replacement within the six domains, the
2.5th and 97.5th percentiles were 65.99% and 70.66%. Only 5,788 draws exceeded
the fixed public reference. This measures sensitivity to episode composition.
It does not estimate the probability of winning or account for the uncertainty
of the reference score. Eleven cells were higher, two equal and eleven lower.

The two private answer files are deliberately omitted. Given the originals,
the pinned public test JSONL and published agent.jsonl, reproduce the check with

```sh
python -B check.py "$BEFORE" "$REGRADED" "$QUESTIONS" "$BOARD" | diff -u check.json -
python -B verify.py "$QUESTIONS" EMBODIED_AI | diff -u verified.json -
```

The second command is independent of predictions and checks the
[experimental history index](https://github.com/Afloat16/AI-Memory-Book/tree/78c0400987ffb1f9e781853ae31fbd341905633a/benchmarks/ama_state20).
All 3,610 action and observation pairs were recovered exactly. Repeated menu
suffixes within an episode were stored once. The indexed JSON occupied 953,019
bytes compared with 2,196,773 bytes of indexed raw triples.
