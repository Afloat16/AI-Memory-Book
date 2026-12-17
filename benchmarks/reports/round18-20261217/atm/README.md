# Temporal support and dense retrieval for ATM-Bench

This is a public, benchmark-tuned retrieval experiment. No answers, answer
judge, official placement or index-time measurement. Questions from both
splits informed development. The purpose is to compare complete retrieval
methods on Recall@10, with every question included.

## Results

| Split | Method | Recall@1 | Recall@5 | Recall@10 | Any@10 | All@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Main | Control | 47.48% | 70.12% | 76.52% | 805 | 744 |
| Main | Event | 46.07% | 70.78% | 78.28% | 817 | 766 |
| Main | Hybrid | 48.76% | 72.85% | 80.86% | 841 | 796 |
| Hard | Control | 6.75% | 19.76% | 28.64% | 18 | 3 |
| Hard | Event | 5.87% | 19.60% | 31.28% | 18 | 4 |
| Hard | Hybrid | 7.40% | 23.61% | 37.22% | 20 | 6 |

The benchmark was run with package tree `9fb876c797e605145dbf47c506ca96c0fb29839c`
from 1cc15e0, identical to the src tree in main at 09a77df.

## Protocol

Both 1,013 Main and 31 Hard questions searched 11,034 records including
the publisher's email summaries, image and video descriptions, locations
and OCR. Only formatted record text and question strings enter retrieval.
Record positions are mapped back to source IDs in a separate scoring process.
The controller uses the checksum-pinned [upstream retrieval evaluator](https://github.com/JingbiaoMei/ATM-Bench/blob/ef4e5dff1a47ec71213a06e359f02753defa8fb1/memqa/utils/evaluator/evaluate_retrieval/comprehensive_eval.py)
and independently checks mean per-question source recall.

- **Control.** The AI-Memory-Book DocumentIndex client in [round 17](https://github.com/Afloat16/AI-Memory-Book/tree/1cc15e01e8ca6b18c97964984f5aa6bea59dc774/benchmarks/reports/round17-20261217/atm)
  combines literal and stemmed FTS5 retrieval with phrase, content, date
  and lead-text features on the top 100 hits. Both ordered control digests
  matched that report.
- **Event.** English date anchors, explicit medium cues and nearby timestamps.
  Each candidate receives a vote from each of six leading records weighted
  by 0.30 times the exponential of minus the absolute time difference in
  minutes divided by 30. A record cannot vote for itself. Timestamp offsets
  are ignored, and missing clocks do not vote.
- **Hybrid.** This uses DocumentIndex with the same time and medium cues.
  Add 10 times the cosine similarity of the local quantized BGE-small-en-v1.5
  embeddings of each query and record. Compute temporal support once from
  those new leading records with vote weight 0.7. The model sees at most 116
  tokens of each input in fixed batches of 32. Later details can be lost.
  Dense similarity is computed for all records, including those absent
  from the lexical shortlist. Memory and compute scale with the number
  of query-document pairs.

Hard has only 31 queries. Some have more than ten supporting records. The
time heuristic may reward bursts of near duplicates. Record dates can
differ from event dates. The method does not infer permission or truth
from timestamps. All reported metrics use the same method for both splits.
Public development compared soft date and medium scaling, multiple
temporal widths, anchor counts and weights, then dense fusion weights.
The dense screen used 32 weight combinations on both splits. The selected
weights prioritized Main Recall@10. The best Hard-only configuration
was different, and no split-specific weights are used. The data were
used for development and these estimates may overstate generalization.

## Reproduce

Use CPython 3.12 on Linux x86-64 with SQLite FTS5, setuptools and GCC.
The retrieval runner requires NumPy, ONNX Runtime CPU and tokenizers.
Check the data and model licenses before use. No API key or hosted inference is used.

From the AI-Memory-Book checkout containing this directory, run in a
fresh environment. Supply a new output filename for the optional export.

```sh
git clone https://github.com/JingbiaoMei/ATM-Bench.git ../ATM-Bench
git -C ../ATM-Bench checkout ef4e5dff1a47ec71213a06e359f02753defa8fb1
python -m pip install setuptools numpy==2.5.5 tokenizers==0.22.2 onnxruntime==1.32.0
CC=gcc MEMORY_BOOK_BUILD_NATIVE=1 python setup.py build_ext --inplace
export PYTHONPATH="$PWD/src:$PWD" MEMORY_BOOK_TEXT_BACKEND=native
export OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=2
p=benchmarks/reports/round18-20261217/atm
mkdir -p ../bge
url=https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3
curl -fsSL "$url/tokenizer.json" -o ../bge/tokenizer.json
curl -fsSL "$url/onnx/model_quantized.onnx" -o ../bge/model.onnx
python -B "$p/test_events.py"
python -B "$p/replay.py" ../ATM-Bench ../bge --export top10.jsonl > fresh.json
cmp fresh.json "$p/results.json"
```

The model assets are verified by SHA-256 before loading. No code is imported
from the model repository. Reproduction can differ across CPU architectures,
tokenizer versions, model batches and numeric backends. For offline replay,
add `--cache DIRECTORY` containing the unmodified five source files named
image, video, email, main and hard. Omit --export to avoid writing source IDs.

[ATM-Bench](https://huggingface.co/datasets/Jingbiao/ATM-Bench/tree/78e826dc07e97466b2f54443831ef9a83ab8b27c)
by Jingbiao Mei et al., According to Me (2026), CC BY-NC 4.0.
[BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5)
via [Xenova's ONNX conversion](https://huggingface.co/Xenova/bge-small-en-v1.5/tree/ea104dacec62c0de699686887e3f920caeb4f3e3).
No model assets, records, answers or private credentials are included.
