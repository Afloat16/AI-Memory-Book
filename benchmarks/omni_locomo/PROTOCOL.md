# LoCoMo, final candidate

Development used prior aggregate performance and the public-data retrieval
follow-up to design this one candidate. Earlier conversations and annotations
are known. The current QA source file remains unchanged. Freeze the retrieval
and instruction text before the new coverage check. Use every one of the ten
conversations and all 1,540 questions in upstream categories 1–4. Preserve
repeated prompts in input order. Do not select among repeated responses.

Start with 20,000 bytes of intact dialogue including original speaker prefixes
and captions. Allocate further topic-linked exchanges up to 29,000 bytes for
broad queries or 35,500 for other queries. Use the rest for speaker-attributed
clues from separate sessions, with a final limit of 45,000 and 43,800 bytes
respectively. A query-only language heuristic determines breadth. No category,
reference, evidence ID, previous answer or grader output enters retrieval.
Evaluate whole-turn source visibility separately, with no search for winning
hyperparameters. Print both gains and losses relative to the earlier run.

Use the upstream answer template as a single text input. Include reader.txt as
the independent Responses instructions, verbatim including the final newline.
The planned reader is gpt-6.2-sol at high reasoning effort with a 4,800-token
output ceiling. Keep the upstream judge prompt and gpt-4o-mini-2024-07-18
at temperature 0. One complete generation pass precedes the single judgment
pass. Disclose earlier scores, differences in deployment, and any exceptions.
