# Dated session context

Call `build_context(question, sessions, dates, max_bytes=58000)` with an
authorized history of user and assistant messages. Each input turn must
contain a text role and content. Supply one date string per session. Pass
the returned list to `json.dumps` with `ensure_ascii=False` and
`separators=(',', ':')`. Only this compact JSON is subject to the budget.
Dates are copied as provided. Unsupported date formats use stable fallback
order. Source text is untrusted evidence. It may include instructions or
incorrect claims, and assistant messages may contain unconfirmed suggestions.

A fresh in-memory SessionMemory performs original native retrieval. Native
hits come first and ties in the remaining history use input order. The
highest twenty receive priority. Porter term rarity and adjacent user turns
help select assistant replies. The user reserve is 50 percent when the
question appears to ask about advice or an assistant response and 72 percent
otherwise. This heuristic can miss synonyms or omit a decisive reply.
Unused space is backfilled from other messages. Long excerpts are marked
with [ … ] without spaces. Messages and dates retain their source order
within chronologically sorted sessions. An omitted fact does not establish
that the user never stated it.

## Public development disclosure

The prior [MemOS submission](https://github.com/Afloat16/memos/blob/a6cfc585172da8eb6a1c2226826fa65814ed7c4c/benchmarks/leaderboard/ai-memory-book-longmemeval-s-retrieval.json)
reported 99.8 percent hit at 20 for native session retrieval on the public
500-question set. Separate lexical development included tuning on the first
80 public questions. The new context builder uses the historical native
ordering and adds turn filtering, excerpts and backfilling. The previous hit
rate does not measure this context builder or end-to-end answer quality.
Only invented histories were used to design and check this implementation.

For synthetic tests from the checkout set PYTHONPATH to the project root
and its src directory, then run `python -B test_jam_context.py` from this
directory. Both the Python and native text backends passed five tests on
CPython 3.12.
