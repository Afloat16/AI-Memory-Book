# Frozen comparison protocol

One pass on all 400 public BEAM 100K questions, comparing paired against one new
method, topic_cover. Design inputs were aggregate statistics from the previous
audit and fresh synthetic histories. In particular, paired had 289/355 complete
and 858/1094 retained turns. No parameter or method selection from this pass.

Each selector receives only the question and dated role/content histories.
Evaluate the two retrievals with the same 58,000-byte compact UTF-8 JSON cap.
Then join distinct source IDs to original messages in the evaluator and count
the multiset intersection of (date, role, exact content). Exclude absent or
empty annotations from source metrics. Preserve every dimension, including
regressions, with complete gains and losses. The primary metric is the count
of questions retaining all annotated sources. Also show any source and retained
turns. Require the old concatenated digest of the 400 newline-delimited
contexts from the upstream adapter. No answer generation or judging.
