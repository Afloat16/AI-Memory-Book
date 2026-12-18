# Final provider verification

The full [aeb81a1e provider](https://github.com/Afloat16/AI-Memory-Book/commit/aeb81a1e6021219d57b400f06710dee8f674cbd5)
was tested separately from the isolated matcher comparison. We updated the
provider revision and integrity manifests in the PR 22 wrapper, checked
all 48 source files and all 14 bundle files, and ran its ten unit tests.
The service code and official benchmark suites were unchanged. All three
fresh runs matched the baseline scoring rows exactly. Each run scored 77/77
single-turn passes (43 active) and 12/12 session turns with zero drift.

| Trial | Single-turn p50 (ms) | Single-turn p95 (ms) | Session p50 (ms) | Session p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 5.08 | 7.31 | 6.99 | 22.56 |
| 2 | 5.55 | 10.83 | 6.78 | 33.47 |
| 3 | 5.03 | 8.06 | 5.65 | 38.37 |

The medians of the three run-level p50 values were 5.08 and 6.78 ms.
These results came from a separate batch on a shared host using local HTTP.
No Docker build, head-to-head comparison to competitors, or official rank
is inferred. [Summary](final-pin.json) includes all trials and hashes.

## Checking a replay

Use the pinned upstream checkout, Node package, locked dependencies and
project repository from README.md. Use a separate, clean benchmark checkout.
Set REPORT to this directory, PROJECT to the project repository and W to
the absolute path of the PR 22 wrapper with the expected manifest below.
Verify these paths before starting. The following prepares and verifies
fresh runs with the original protocol. Use a new empty working directory
with upstream, node24 and deps already prepared as in README.md.

```bash
set -euo pipefail
export TMPDIR="$PWD" PYTHONDONTWRITEBYTECODE=1 MEMORY_BOOK_TEXT_BACKEND=python
export PATH="$PWD/node24/node_modules/node-linux-x64/bin:$PATH"
test "$(node --version)" = v24.22.3
test "$(sha256sum "$W/bundle-manifest.json" | cut -d' ' -f1)" = 13fb6df23cdf16c2083afb724f4b8fd04ece9b20b7d227271e2429746cf8e91f
mkdir source
git -C "$PROJECT" archive aeb81a1e6021219d57b400f06710dee8f674cbd5 src setup.py pyproject.toml LICENSE README.md | tar -xf - -C source
export PYTHONPATH="$PWD/source/src:$W:$PWD/deps"
python "$W/fetch_source.py" source --verify-only
python "$W/run_official.py" check-bundle
python -m unittest discover -s "$W/tests"
python "$W/run_official.py" prepare --upstream "$PWD/upstream" --output "$PWD/seed"
for trial in first second third; do
    out="$PWD/$trial"
    mkdir "$out"
    cp seed/*.json "$out/"
    python -m uvicorn ai_memory_book_service:create_app --factory --host 127.0.0.1 --port 8080 >"$out/server.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    sleep 2
    kill -0 "$pid"
    status=0
    python "$W/run_official.py" run --upstream "$PWD/upstream" --output "$out" || status=$?
    kill "$pid"
    wait "$pid" || true
    trap - EXIT
    python "$W/run_official.py" verify --upstream "$PWD/upstream" --output "$out" --service-log "$out/server.log"
    echo "Trial $trial status $status"
done
python "$REPORT/verify_pin.py" "$PWD" "$REPORT/results.json" >local-pin.json
```

Compare local-pin.json with final-pin.json. Timing, reports and TAP hashes
can vary. Preserve failed trials. Keep logs and raw records local.
