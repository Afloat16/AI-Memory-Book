# ADEBench public Core verification

Provider revision [23cc46f5](https://github.com/Afloat16/AI-Memory-Book/commit/23cc46f55faa228ea8d5fca94ec7df01918e599e)
was evaluated with the AI-Memory-Book adapter from
[ADEBench #9](https://github.com/adecubed/adebench/pull/9).
The [summary](summary.json) records the exact candidate Git tree, the adapter
manifest digest, upstream and provider revisions, binary hash, plan hashes,
all 12 trials and their raw report digests. The runs used the unmodified
ADEBench CLI and local native backend. The public sets informed development.

| Mode | quick / 55 | public2 / 55 | Scored passes | Scored failures |
|---|---:|---:|---:|---:|
| current-snapshot | 50.2 | 53.3 | 189 | 9 |
| topic-catalog | 51.9 | 53.3 | 192 | 6 |

Each cell averages three independent fresh builds with identical scores,
zero skips and zero errors. All write-back diagnostics passed. The only
changed result was the quick age check. Both doors passed 7 of 8 quick and
24 of 24 public2 retrieval questions. These are public self-tests. No private
evaluation or organizer-confirmed placement is claimed.

## Audit the source boundary

Use the source checkout and provider install instructions in
`examples/ai_memory_book_report/README.md` in #9. Run the two documented
controller commands with fresh output directories to reproduce the score
comparison. The script below performs a separate check on the same public
inputs and does not invoke the scoring code.

```bash
# Start here, then point ADEBENCH at the #9 source checkout.
audit_dir=$PWD
cd "$ADEBENCH"
export MEMORY_BOOK_TEXT_BACKEND=native
PYTHONPATH="$PWD" python -B "$audit_dir/audit_sources.py" | diff -u "$audit_dir/changes.json" -
```

[Source counts](changes.json) measure snippet occurrences across questions.
With explicit source-day display held constant, turning on topic scoping
changed quick from 16 dated snippets out of 27 to 16 out of 16. It removed
four unrequested alias entries, three instructions and four cross-topic
fact occurrences. Public2 changed from 70 out of 89 to 70 out of 78 by
removing five unrequested aliases and six instructions. Source dates are
caller-supplied and may refer to capture time. Topic filters may lose useful
facts. The provider tests cover conflicting names, employers, locations,
multi-valued records, source dates and untagged alternatives.

Nine adapter tests passed. The wider local suite had 319 passes, two skips
and five failures. The same five holdout tests failed on the clean upstream
checkout. They require a temporary root without any .git ancestor, and the
sandbox places a .git directory at the writable workspace root.
The exact [submitted version](https://github.com/Afloat16/adebench/commit/75e2c3387c0bedf9f9fc4964e39d08495921e6d2) passed [upstream CI](https://github.com/adecubed/adebench/actions/runs/49773521978).
