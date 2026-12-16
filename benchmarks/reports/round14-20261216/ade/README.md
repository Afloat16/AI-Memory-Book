# ADEBench ranking simulation and source dates

**Local simulation only.** The [organizer's board](https://adebench.dev/) at the
pinned revision has 18 scored configurations. No AI-Memory-Book row was present
there. Registration, private evaluation and official placement are up to the
organizer.

The [published ranking code](https://github.com/adecubed/adebench/blob/02784f2b66ee4b1632850fd0142fa6c64c5ccaac/adebench/repeats.py#L68-L80)
places Dakera (51.9) and the candidate (50.2) in the same first group **if**
the [six local runs](https://github.com/Afloat16/adebench/tree/72e184f0a5dade4549d17254aac91077b2784212/examples/ai_memory_book_report)
are included unchanged alongside the existing rows. The gap on quick Core is
1.7 out of 55. The minimum tie band is 1.8. Public2 scored 53.3/55 and has no
effect on rank. Different organizer measurements or board revisions can change
this outcome.

## What limits the score

| Public set | Door questions | Retrieved semantic occurrences | Explicit source date | Needed at 95% |
| --- | ---: | ---: | ---: | ---: |
| quick | 8 | 27 | 16 | 26 |
| public2 | 24 | 89 | 70 | 85 |

The date counts are an upper bound for formatting the **same excerpts** using
only dates explicitly supplied at import. They count repeated sources once per
hit and exclude episodes. The current semantic snippets have no leading age
tags. Using a storage timestamp for the missing dates would violate the
[adapter rules](https://github.com/adecubed/adebench/blob/02784f2b66ee4b1632850fd0142fa6c64c5ccaac/README.md#L319-L323).
Some undated facts directly answer questions. The quick phone prefix requested
by the scorer is absent from the supplied world.

## Reproduce

Run from this report directory in a clean Python 3.12 environment with
setuptools, a C compiler and SQLite FTS5. Use a new temporary workspace for the
three checkouts. Git fetch and the native build are setup steps. The audit
itself works offline, leaves the three checkouts unchanged and prints JSON.

```sh
audit_dir="$PWD"
work="$(mktemp -d)" && cd "$work"
fetch_revision() {
  git init -q "$1" &&
  git -C "$1" fetch --depth=1 --no-tags "$2" "$3" &&
  git -C "$1" checkout -q --detach FETCH_HEAD
}
fetch_revision upstream https://github.com/adecubed/adebench.git 02784f2b66ee4b1632850fd0142fa6c64c5ccaac
fetch_revision candidate https://github.com/Afloat16/adebench.git 72e184f0a5dade4549d17254aac91077b2784212
fetch_revision provider https://github.com/Afloat16/AI-Memory-Book.git 49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb
(cd provider && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
python -IB "$audit_dir/audit.py" upstream candidate provider > actual.json
cmp "$audit_dir/results.json" actual.json
```

[The verifier](audit.py) checks the pinned commits, tracked changes, the
provider tree and the hashes recorded in the candidate manifest. It recomputes
the candidate's repeat summaries from the six reports, calls
`adebench.site.board_rows` in memory and replays the 32 public door questions
against fresh in-memory stores. It does not rerun the full evaluations.
The [saved output](results.json) used #17 head
`8c3d4ea624ae8f1200cdfcda9416713450d9bbbd`. Both accepted provider revisions
have the same `src/memory_book` tree, `b6f46d12c444eb1fe8fa1cc39e2b51f147008dad`.
The Python extension should always be built from the selected clean checkout.
