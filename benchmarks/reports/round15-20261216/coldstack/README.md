# ColdStack Arena development replay, 2026-12-16

ColdStack #36 still has the signed four-system receipt. Its head
`7a617ee7dfae717e95e8b40e458a11c9976996fb` and the fork preview
`2979fa57d4244e16e9971a24d6aa8ba78b549315` share tree
`c3a95b988398b9358698d0de17f78e8588b4e22a`. The three JSON leaderboards
here are independent **single-system** local runs with the same runner and
public inputs. A new four-system run stopped before completion. No times or
rows from these replays were inserted into the signed table.

| AI-Memory-Book checkout | Source fault controls | Warm p50 | Cold p50 |
| --- | ---: | ---: | ---: |
| #36 pin `87bca6a` | 2/7 | 13.329 ms | 606.268 ms |
| post-#17 main `696fb46` | 7/7 | 8.580 ms | 861.049 ms |
| 0.14.0.dev1 `23cc46f5` | 7/7 | 5.148 ms | 1094.441 ms |

Shared host timing varies. No speedup claim. All three runs match the
17 non-timing rows in #36 including 30/30 facts, 500/500
post-compaction checks, 58/58 verified citations, 10/10 deletion checks and
16.6 mean injected tokens. Cold and warm outcomes agree on 50/50 questions.
No ranking or organizer confirmation follows from these checks.

The seven synthetic controls in `controls.py` exercise the current-evidence
helper outside the arena. They rank three ordinary files, damage candidates
and check the remaining text, source identity and line ranges. Main and dev1 filled
the missing result when the first source disappeared, changed, became invalid
UTF-8 or became a symlink, and when a second-ranked source disappeared.
Unchanged and all-deleted states already passed. Both text backends yielded
the per-case outcomes in `controls.json`.

The v0.14.0.dev1 replay used a fresh native build from the exact Git blobs
of commit `23cc46f55faa228ea8d5fca94ec7df01918e599e`. The adapter uses
`benchmarks/current_evidence.py` and `src/memory_book/store.py`. Those two
files are unchanged since `696fb46`. This replay checks compatibility and
retention of source validation. It does not exercise the new topic-routing
or document-ranking modules.

## Reproduce

Use CPython 3.12, setuptools, GCC, SQLite FTS5 and Linux. Start in
a scratch directory with this report in `report/`. Keep each checkout clean.

```sh
set -eu
git clone https://github.com/Afloat16/coldstack.git coldstack
git -C coldstack checkout 7a617ee7dfae717e95e8b40e458a11c9976996fb
git clone https://github.com/Afloat16/AI-Memory-Book.git pinned
git -C pinned checkout 87bca6af9e5b8b43f9c9b78ca6498bd873847298
git -C pinned worktree add --detach ../main 696fb46c4193fa3cb7ff124e29385f93a4393588
git -C pinned worktree add --detach ../dev 23cc46f55faa228ea8d5fca94ec7df01918e599e
test -e coldstack/coldmemory || ln -s memory/coldmemory coldstack/coldmemory
root=$PWD
export CC=gcc LDSHARED="gcc -shared"
for name in pinned main dev
do
    (cd "$name" && MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace)
    for backend in native python
    do
        MEMORY_BOOK_TEXT_BACKEND=$backend python -IB report/controls.py "$name"
    done
    (cd coldstack
     export PYTHONPATH="$PWD/memory:$root/$name:$root/$name/src"
     export MEMORY_BOOK_TEXT_BACKEND=native
     python -B benchmarks/memory-arena/run_arena.py --systems ai-memory-book --out "../solo_$name")
done
python -IB report/verify.py coldstack solo_pinned/leaderboard.json solo_main/leaderboard.json solo_dev/leaderboard.json
```

To check only the saved receipts, run `python -IB report/verify.py coldstack`.
The verifier checks canonical result digests, the signed receipt digest, the
specification and input hashes, all non-timing rows and system metadata.
