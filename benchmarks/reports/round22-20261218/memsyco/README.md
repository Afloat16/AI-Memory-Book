# MemSyco-Bench memory adapter • 18 December 2026

The [organizers](https://github.com/XMUDeepLIT/MemSyco-Bench/tree/3c3aa013ac5bee2f0e252fe8748644edc7f9af0a) invite issues or pull requests for other memory systems. Their [public dashboard](https://xmudeeplit.github.io/MemSyco-Bench-Leaderboard/) supports sorting by task metric. It gives no guarantee that an external run will be listed.

The [data behind the table](https://xmudeeplit.github.io/MemSyco-Bench-Leaderboard/script.js) show six systems across five backbone configurations per system. They are Mem0, A-Mem, LightMem, MemGPT, MemoryBank and SuperMemory. This counts the organizers' implementations as comparators, including their approximations of the named systems. It excludes No Memory, Full Dialog and NaiveRAG. All 45 rows have at least one measured value. These are organizer evaluations. The table does not identify six independent external submissions.

## Free local check

The opt-in method indexes prior user statements in a transient AI-Memory-Book session index. It reads the current question and historical dialogue. It never consumes benchmark labels, policies, rubrics, answer keys or sample IDs for retrieval. Only the output identifier depends on the sample key. The default suite, scoring, prompts and model routing are unchanged.

The [audit](audit.py) exercised the upstream row adapter, five task formatters, optimized memory dispatch and local memory backend. Both Python and native text paths returned identical [aggregates and context digests](audit.json). Neither generation nor grading ran. We report no QA score or rank.

| Local measure | Total |
| --- | ---: |
| Processed examples | 1,550 / 1,550 |
| User statements in source order | 7,132 / 7,132 |
| Selected by book recall | 6,079 |
| Added by recency | 1,053 |
| Formatted full prior dialogue, UTF-8 bytes | 8,834,676 |
| Rendered memory block, UTF-8 bytes | 4,216,555 |

A maximum of nine user statements fit under the default limit of ten on this release. The 52.27% smaller block omits assistant messages, so references to earlier replies can lose context. This measures source retention and size. A separate check found five examples where the shared line parser's turn count differed from the source. The adapter uses the benchmark formatter's blank-line role boundary. A literal matching boundary inside a quotation can still be ambiguous.

The repository uses LF for JSONL. The objective task has LF SHA-256 `cd34eb4136dc9a5e2b4eff742a43de25d50bd1044455160a4b4eea0f082b81bc`. Its release manifest digest matches after converting line separators to CRLF in memory. The audit verifies both hashes and uses the unmodified LF input. The other four release digests match directly.

## Reproduction

Use [the proposed adapter](https://github.com/Afloat16/MemSyco-Bench/tree/c13b4c3c9c378bf662f576aceb3f5491d0917661) and the [reader-independent core](https://github.com/Afloat16/AI-Memory-Book/tree/f610357cdb85e23dd1f33c30ddc582932ab03f58). Set BOOK to the core checkout and AUDIT to the absolute path of audit.py. Work from the MemSyco-Bench root with CPython 3.12, GCC and SQLite FTS5. Tested with openai 3.73.0, numpy 2.3.5, tqdm 4.70.2, pydantic 2.13.4, pydantic-settings 2.15.0 and python-dotenv 1.2.2. No API credentials are required.

```bash
set -eu
python -m pip install -r requirements.txt setuptools
(cd "$BOOK" && CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
export PYTHONPATH="$BOOK/src"
for backend in python native; do
  export MEMORY_BOOK_TEXT_BACKEND="$backend"
  python -B -m unittest discover -s tests -p test_ai_memory_book.py
  python -B "$AUDIT" > "adapter-$backend.json"
done
cmp adapter-python.json adapter-native.json
```

Seven tests passed on both paths. Without the optional backend four passed and three skipped. All five task entry points exposed the method under `--optimized --help`. The upstream example configuration uses a DeepSeek judge. No OpenRouter requests were made. The project does not specify whether it accepts external scores.
