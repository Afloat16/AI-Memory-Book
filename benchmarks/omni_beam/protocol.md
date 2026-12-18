# BEAM 100K development plan

Freeze the selector, fixed reader instructions and tests before using the
public input queue. Preserve every paired-selector message from the previous
58,000-byte history. Use up to 70,000 UTF-8 bytes in total with explicit
original indices and clipped replies shown as excerpts. Keep all user
statements whole. Compute source retention only after retrieval, comparing
complete messages against dated references without credit for excerpts.
Report gains, losses and changes of input volume. No public reference,
identifier, annotations, category or previous answer may enter retrieval
or answer generation. The published aggregate weaknesses motivated this
work. The benchmark is public and results are development measurements.

Independently rebuild all 400 upstream inputs. Use the upstream question
and message unchanged, with a single extra general instruction shared by
every request. Use gpt-6.2-sol high for the entire corpus with one response
per question. Use a separate pass of the original upstream judge, unchanged
prompts and metrics, with one judgment per required item. Keep and report
the previous result separately. No best-of selection within or across runs.
