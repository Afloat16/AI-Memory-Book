# Transcript integrity check

This offline diagnostic examines the actual reader messages. It accepts only
the original per-question template, the shared speaker heading, source session
timestamps, original turns including any captions and the omission marker.
It checks chronological order, validates internal gaps and handles source
turns with embedded line breaks. The upstream formatter strips trailing
whitespace at the very end of the history in 18 messages. Identical repeated
turns are matched to the earliest consistent position.

Across 1,540 inputs, 386,414 speaker turns appeared. This counts appearances
including repeated turns across questions. Of these, 110,942 had captions.
These numbers describe the input material alone. They say nothing about
whether an answer was correct.

Use the same environment and private work directory as the LoCoMo pipeline.
Set INTEGRITY to this subdirectory. After local preparation, run these
commands without credentials.

```bash
cd "$work"
python -B "$INTEGRITY/check_transcripts.py" locomo10.json wide > totals.json
diff -u "$INTEGRITY/totals.json" totals.json
```
