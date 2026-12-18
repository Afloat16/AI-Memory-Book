# Optional speaker-aware supplement

The selector retains the exact previous reader history as its prefix.
It considers source lines absent from that history and appends no more
than 5,000 UTF-8 bytes. Question terms identify speakers and topics.
Personal statements carry additional weight for preference and inference
questions. Nearby questions, replies and topical words shared with other
utterances provide additional clues. Date labels and explicit omission
markers count against the extra budget. The approach works best on named,
English-language dialogue and can add distractions or misinterpret a name.

## Frozen public source comparison

Seven synthetic tests passed with both Python and native text processing.
The first synthetic pass caught two problems. The selector now separates
words expressing preference from specific topical clues and preserves
trailing spaces in the returned supplement. The upstream shared-context
formatter still trims outer whitespace. We then recorded the
[local file hashes](freeze.sha256) before one complete source comparison.
The term “published” in the [pre-run description](protocol.md) refers to
the already available public dataset and prior development measurements.
The comparison itself is a local development diagnostic.

| Dimension | All cited turns before | All cited turns after | Change |
| --- | ---: | ---: | ---: |
| Multi-hop | 220/282 | 243/282 | +23 |
| Temporal | 315/321 | 317/321 | +2 |
| Open-domain | 67/96 | 72/96 | +5 |
| Single-hop | 836/841 | 838/841 | +2 |
| Overall | 1,438/1,540 | 1,470/1,540 | +32 |

All previously visible references remained present. The count rose
from 2,233 to 2,276 of 2,363 references. Questions with at least one
retained citation rose from 1,515 to 1,521. Total added bytes across
the reader inputs were 7,679,760, including all formatting. The actual
question-level maximum was 5,000. See [aggregate results](results.json).

The comparison used the local sealed 45,000-byte history queue and
the original conversation archive, without reader answers or judge
verdicts. Only the question and permitted source fields are projected
into the selector. The scorer sees the annotated evidence after all new
prompt hashes are frozen. It checks exact dated speaker lines with any
supplied image caption. Indistinguishable same-date copies can match the
same text. Missing and unresolved references count conservatively against
full coverage. The comparison changes both the retrieval method and
available space, so the effect of speaker weighting in isolation remains
unknown. No inference about judged answer accuracy or rank follows.

## Reproduction

Reuse the non-commercial research setup for
[LoCoMo](https://github.com/snap-research/locomo) by Maharana et al.
under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
Use the pinned original data and the local queue from the upstream
preparation command in [the pipeline guide](../PIPELINE.md), including
the retrieval metadata in wide/jobs.json. Keep the original data, prompt
files and private manifests out of public artifacts. The isolated CI
regenerator produces reader input and judge manifests only, so the local
preparation script is required for this coverage diagnostic.

With the same PYTHONPATH, set DATA to the absolute path of locomo10.json
and QUEUE to the absolute path of the sealed wide directory. From this
directory run the following commands.

```bash
set -eu
sha256sum -c freeze.sha256
for backend in python native
do
  MEMORY_BOOK_TEXT_BACKEND=$backend python -B test_supplement.py
done
MEMORY_BOOK_TEXT_BACKEND=native python -B compare.py "$DATA" "$QUEUE" > "$QUEUE/expanded-coverage.json"
diff -u results.json "$QUEUE/expanded-coverage.json"
```

The standalone wrapper `supplement.build_dialogue` supports the same
four arguments as the original shared-conversation client. This optional
experiment leaves the earlier reader, historical adapter and already
generated model outputs unchanged. A future model run would need a
separate frozen queue and an explicit allowance for the additional input.
