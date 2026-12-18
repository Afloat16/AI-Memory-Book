# Optional regeneration of model answers

Use Bash on Linux with the exact published task checkout. Keep raw data,
model responses and keys private. Reuse the private response archive when
available. The offline checks require no inference or API credentials.

Only for an independent paid run, prepare the private wide directory
per the linked task pipeline. Set BOOK to the absolute path of the
corresponding AI-Memory-Book checkout and TASK to omni_locomo, omni_beam or omni_beam10.
Use a fresh working directory containing wide. Check prices first. The code
reserves per-call token costs under the rates in the source. Use a restricted
project key with a separate service-side limit. Never use the original
recipient certificate for your own evaluation.

```bash
set -eu
umask 077
cp "$BOOK/benchmarks/$TASK/paid.py" .
openssl req -x509 -newkey rsa:3072 -nodes -days 1 -subj '/CN=Local evaluation' \
  -keyout private.key -out receipt.crt
read -r -s -p 'OpenAI project key ' key
OPENAI_API_KEY="$key" python -ISB paid.py
unset key
openssl cms -decrypt -binary -inform DER -inkey private.key -in results.cms -out results.json
export PRIVATE_RESULTS="$PWD/results.json"
```

Scores can differ on reruns. The frozen source always verifies the
template, ordered queue and reader prompt digests before sending any call.
A transport error of unknown cost retains its reservation. Inspect coverage
and usage before any recovery. The public reports contain no raw answers.
