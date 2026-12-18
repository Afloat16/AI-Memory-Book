# Adding later statements while keeping earlier evidence

This is a retrieval diagnostic on public HaluMem-Medium histories.
Earlier aggregate QA results motivated the focus on updates and basic
facts. No model was called. No QA predictions, reference answers, judge
outputs or private job files were examined. The published QA score remains
unchanged. Improving session coverage alone does not establish answer
accuracy.

## Source and treatment

Use the original [HaluMem-Medium release from IAAR-Shanghai](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/tree/cb04336aa1b732d4b24f5186c552456b4099806e)
under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
We reused a local copy and the input text from an independently rebuilt
copy of the [prior 14,600-byte reader queue](https://github.com/Afloat16/AI-Memory-Book/tree/d225f7adeeb098b22957bdb431046943eae22c82/benchmarks/omni_halu).
Only the retrieved lines of that copy are parsed. The original queue and
earlier submissions remain unchanged.

The follow-up pass receives conversation dates, role and text, the question
and the previous excerpts. It keeps every original turn in source order.
It appends up to 10,000 extra UTF-8 bytes of complete user turns, then
restores chronology. Ranking combines question-term rarity, neighboring
mentions, uncommon terms from relevant user statements, date and explicit
change language. It spreads the initial additions across sessions. No
evidence labels, question categories or update markers enter ranking.
The first candidate was hashed before computing the coverage numbers.
For comparison we also added the most recent complete user turns using
the same 10,000-byte allowance.

## Results

Session coverage requires one or more user turns from **every** source
session identified for a question. It does not require a specific fact
to be included. Counts are hits divided by the number of eligible questions.

| Measure | Original | Recent only | Follow-up |
| --- | ---: | ---: | ---: |
| All identifiable sources | 2203/2596 | 2233/2596 | 2489/2596 |
| Dynamic update | 90/174 | 98/174 | 143/174 |
| Basic fact | 621/736 | 627/736 | 702/736 |
| All explicitly updated sources | 1485/1739 | 1508/1739 | 1680/1739 |
| Earlier source and later update | 383/471 | 384/471 | 429/471 |
| Unique-word turn proxy | 312/369 | 314/369 | 331/369 |
| Mean extra bytes | 0 | 9978.414 | 9977.940 |

Within the earlier-and-later subset, the original excerpts contained
all predecessors but lacked at least one updated source on 20 questions.
Recent-only additions recovered one. The follow-up recovered 17. Only
seven dynamic-update questions had fully traceable predecessors. Their
coverage went from zero to three, so this small subgroup is particularly
uncertain.

Across 3,467 questions, the original 299,903 turns were retained in full,
including 20,572 assistant messages. The follow-up added 199,065 user turns.
Alignment checked earliest and latest possible positions within each
session. The same 298,022 uniquely identifiable source positions remained
fixed. Repeated identical text left 1,881 original positions across 645
questions ambiguous. For those, only role, text, session, multiplicity
and relative order were verified. Forward lookup branches in the metrics
files overcount ambiguity because later messages can constrain a position.
Use `alignment.json` for the actual ambiguity count.

## Eligibility and limitations

* Match each annotated evidence point by exact memory type and content
  within its own user. Exclude 828 boundary questions without annotations,
  26 questions with missing matches, and 17 more with matches spanning
  multiple sessions. All 1,387 source dates were unique within their
  respective users. Multiple points in a single session support session
  coverage but are excluded from update-specific measures.
* Explicit update coverage requires a unique point for every reference
  and at least one matched `is_update` marker. Count only the sessions
  of these updated points. The predecessor measure additionally requires
  every original memory to match an exact unique text in an earlier session.
* As an additional diagnostic, find non-question words from each evidence
  statement that occur in exactly one user turn across the history and in
  its annotated session. Eligible words contain at least four ASCII letters
  or two decimal digits. All qualifying matches for each evidence point
  must agree on one turn. Require every such turn to appear. The 369
  eligible questions are a selected subset. This is a lexical proxy. The dataset provides
  no verified alignment for these inferred turns.
* Longer input may add distractors or increase cost. The comparison with
  the original includes the effect of additional space. The recent-only
  comparison controls for that space but does not cover every alternative.
  The retrieval diagnostics use public development data.

## Reproduction

Use a private Linux directory, Python 3.12 and a local public corpus copy.
Place the follow-up files in a fresh subdirectory called `follow`,
beside `input/HaluMem-Medium.jsonl` and `replica/prompts/`. Use the
earlier credential-free regeneration instructions if the replica is
missing. Do not run the paid transport. This report includes only
aggregates and code. Keep the generated archives private.

```bash
cd follow
umask 077
sha256sum -c initial.sha256
python -B -m unittest -v test_continuation
python -B predict.py
python -B score.py
python -B align.py
python -B control.py > actual.digest
cmp recent.digest actual.digest
python -B -c 'import score; score.run("recent.gz", open("recent.digest").read().strip(), "recent.json")'
```

The prediction script insists on a new output archive. The scoring script
requires a matching digest for the decompressed candidate stream. No
question-specific exceptions or answer-based selection are applied.
