# Frozen retrieval comparison

All 500 public LongMemEval-S histories enter both arms once. Input projection
is question, role, text and date. Each arm gets 58,000 compact UTF-8 JSON bytes
per history, excluding the separate question. Use the same session retrieval
code from AI-Memory-Book f610357cdb85e23dd1f33c30ddc582932ab03f58 and the
native backend in both arms. The comparator is the original jam_context.py
at 4c3a00ea8a67eeed40ef13ae29f40a64d9259b68. Freeze each history stream
before scoring. No reader, judge, API key or new QA submission.

Primary outcome is the number of non-abstention questions retaining all
marked turns by exact date, role, and full body with multiplicity. Exclude
unmarked and abstention questions from that denominator. Also count paired
changes and retained turns. Publish both arms regardless of outcome.
Previous public development and evaluation make this a development audit.
Do not select a reader run or interpret these numbers as answer accuracy.
