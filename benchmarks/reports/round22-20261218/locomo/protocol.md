# Wide shared dialogue audit

The initial 20,000-byte history audit reached 1,315/1,540 questions with
all cited speaker turns. It motivated a single, broader development test.
Five independent synthetic tests passed on native and Python backends,
including strict expansion of an invented archive without losing an existing
turn, adjacent speaker questions and recurring cross-session terms.

Use the pinned original LoCoMo revision with all ten conversations and 1,540
non-adversarial questions in OmniMemEval order. Preserve the first pass
of the smaller version and spend up to 25,000 additional UTF-8 bytes on
linked exchanges. Enforce a 45,000-byte raw history and 48,000-byte
reader text ceiling. Use original speakers, utterances, captions, dates and
questions. Include the unchanged official prompt. Run the new configuration
once. Do not tune on the results. Seal the queue before scoring.

Report all questions, questions with any or all exact dated source turns,
unresolved references, retained references and token estimates. Count
unknown references as misses. Count items without references in the overall
denominator. Evidence coverage is a public development metric only.
No answer generation, judge API or submission is part of this audit.
