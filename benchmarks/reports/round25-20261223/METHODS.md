# Reproduce the credential-free checks

Use a private working directory on Linux, Python 3.12, GCC and SQLite
FTS5. These commands use the checked-out project on the Round 25 branch
and the original [OmniMemEval templates](https://github.com/MemTensor/OmniMemEval/blob/f3d8d35cfce8aead40e028eaea243f0fc25a162a/scripts/utils/prompts.py).
Run from the repository root in a new virtual environment. No paid endpoint
or credential is used. Only the setup downloads need network access.

```bash
set -eu
umask 077
unset OPENAI_API_KEY OPENROUTER_API_KEY
BOOK="$PWD"
R="$BOOK/benchmarks/reports/round25-20261223"
W="$(mktemp -d)"
export LC_ALL=C.UTF-8 MEMORY_BOOK_TEXT_BACKEND=native OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$BOOK:$BOOK/src"
python -m pip install setuptools==84.2.1 duckdb==1.4.2
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python -B setup.py build_ext --inplace
python -B -m unittest tests.test_round25
cd "$W"
curl -fsSL https://huggingface.co/datasets/Mohammadta/BEAM/resolve/3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet -o raw.parquet
curl -fsSL https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/resolve/cb04336aa1b732d4b24f5186c552456b4099806e/HaluMem-Medium.jsonl -o medium.jsonl
curl -fsSL https://raw.githubusercontent.com/MemTensor/OmniMemEval/f3d8d35cfce8aead40e028eaea243f0fc25a162a/scripts/utils/prompts.py -o prompts.py
python -B -m benchmarks.round25.prepare beam raw.parquet prompts.py beam > beam.json
python -B -m benchmarks.round25.prepare halu medium.jsonl prompts.py halu > halu.json
cmp beam.json "$R/beam.json"
cmp halu.json "$R/halu.json"
python -B -m benchmarks.round25.verify beam raw.parquet prompts.py beam --expected "$R/beam.json"
python -B -m benchmarks.round25.verify halu medium.jsonl prompts.py halu --expected "$R/halu.json"
```

The loader checks SHA-256 before decoding inputs and parses prompt literals
without executing the downloaded file. Search workers receive only roles,
text, dates and questions, one snapshot at a time. Each control uses one
index per archive. The BEAM control temporarily reuses the previous
selector's SessionMemory in an isolated worker and checks its full
historical queue digest. HaluMem checks the control total bytes and
source coverage. The audit checks role, position, text, chronological
order, attribution, byte limits and complete-turn retention. The expanded
policy is the only one written as a reader queue. The fixed cap is an
ablation. Each track has a separate reader and scoring directory. Keep
the scoring directory isolated from any future reader.

## Historical runs and diagnostics

In the same shell, use the original public audit files and arithmetic
verifiers. These checks reuse the existing judgments. No new answer
is generated. Rebuilding the earlier HaluMem inputs can take several
minutes. The optional token estimate uses tiktoken 0.12.0 and the cached
o200k_base vocabulary. It excludes API framing, output and judge inputs.

```bash
rev=bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10
git -C "$BOOK" fetch origin "$rev"
B=benchmarks/reports/round22-20261218/beam100k
H=benchmarks/reports/round23-20261218/halumem
git -C "$BOOK" show "$rev:$B/audit.json" > beam-old.json
git -C "$BOOK" show "$rev:$H/audit.json" > halu-old.json
git -C "$BOOK" show "$rev:$B/verify.py" > check-beam.py
git -C "$BOOK" show "$rev:$H/verify.py" > check-halu.py
python -B check-beam.py beam-old.json
python -B check-halu.py halu-old.json
python -B -m benchmarks.round25.history beam raw.parquet prompts.py beam-old.json
python -B -m benchmarks.round25.history halu medium.jsonl prompts.py halu-old.json
python -B -m benchmarks.round25.misses beam raw.parquet prompts.py beam beam-old.json | diff - "$R/beam-prior-errors.json"
python -B -m benchmarks.round25.misses halu medium.jsonl prompts.py halu halu-old.json | diff - "$R/halu-prior-errors.json"
python -m pip install tiktoken==0.12.0
python -B -m benchmarks.round25.profile beam | diff - "$R/beam-tokens.json"
python -B -m benchmarks.round25.profile halu | diff - "$R/halu-tokens.json"
```

The SHA-256 of concatenated ordered historical prompt fingerprints was
`fc555079189d599eb4cd4c57a75c1b240c1b997bb98584011085a668df0a6dbd`
for BEAM and
`a60869f3aaaa65cfdc252436139b630e701afc34c1ce914f81730af831b4c090`
for HaluMem. All repeated HaluMem prompts count at their original indices.

## Attribution

[BEAM by Tavakoli et al.](https://huggingface.co/datasets/Mohammadta/BEAM/tree/3205395e897e7318c7b094ef4e6047b9b82dbb03)
uses CC BY-SA 4.0. [HaluMem by IAAR-Shanghai](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/tree/cb04336aa1b732d4b24f5186c552456b4099806e)
uses CC BY-NC-ND 4.0. The local research inputs select, number and group
complete turns for noncommercial evaluation. Keep these adapted inputs
private. [OmniMemEval](https://github.com/MemTensor/OmniMemEval) is
copyright MemTensor, Apache-2.0. No upstream prompt text is vendored.
