# ![AI-Memory-Book](docs/readme-assets/book.svg)

<p align="center"><strong>Pick up a project in a new chat. Find the decision, the correction and the original message.</strong></p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://github.com/Afloat16/AI-Memory-Book/releases/tag/v1.0.0">📦 v1.0.0</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="docs/integrations.md#supported-profiles">Clients</a> ·
  <a href="docs/agent-guide.md">MCP tools</a> ·
  <a href="LICENSE">MIT</a>
</p>

| 📚 Project books | 🔎 Source pages | 🔌 Local archive |
| :--- | :--- | :--- |
| Bind an MCP connection to one project. | Search English or Chinese and follow page IDs back to the original turns. | Share one SQLite archive across Codex, Claude Code and Gemini CLI. |

## Benchmarks

### Published results · 30 December 2026

[JamJet][jamboard] ranks AI-Memory-Book **4th of 7** on LongMemEval-S at **89.8% (449/500)**. The organizer recounted verdicts without rerunning the benchmark. Its footnote excludes the later tuned 92.40% from the ranking.

[OmniMemEval][omni-current] publishes all six scores below. We calculated the positions from each column. The three highest scores belong to a single contributor table. Models, budgets and tuning differ between projects.

| Benchmark | Published score | Calculated position |
| :--- | ---: | ---: |
| LongMemEval | 96.00% | **1 / 19** |
| BEAM 10M | 68.29 | **1 / 15** |
| PersonaMem v2 | 83.06% | **1 / 16** |
| LoCoMo | 92.14% | 2 / 21 |
| BEAM 100K | 75.90 | 3 / 18 |
| HaluMem | 83.76% | 6 / 17 |

The table covers 22 projects. Each numeric project counts once per column. We exclude blanks, duplicate configurations and generic baselines. Position equals one plus the number of higher scores. BEAM reports nugget points out of 100. These runs predate this preview. See the [submission log][boards24] and [Round 24][r24].

### Local development tests and submission details

**[2.0.0.dev2 development preview][preview]** · Stream large logs with `import-jsonl` or share one index across queries with `search-messages --also`. Use `import --atomic` when the entire input must roll back together. Stable installers still select v1.0.0. The tables below describe earlier submissions.

### 💬 Conversational QA

[![QA accuracy. LongMemEval-S, OmniMemEval judge 96.00% (480/500), original judge 92.40% (462/500). LoCoMo categories 1–4 92.14% (1,419/1,540). HaluMem-Medium 83.76% (2,904/3,467).](docs/readme-assets/qa-2026-12-18.svg)][report]

| QA task | Reader | Correct | Accuracy | Submission |
| :--- | :--- | ---: | ---: | :--- |
| [LongMemEval-S · OmniMemEval][omni] | GPT-6.2 Sol | 480 / 500 | 96.00% | [Omni #36][omnipr] |
| [LongMemEval-S · Original][original] | GPT-6.2 Sol | 462 / 500 | 92.40% | [JamJet #20][jam] |
| [LoCoMo · four non-adversarial categories][loco] | GPT-6.2 Sol | 1,419 / 1,540 | 92.14% | [Omni #36][omnipr] |
| [HaluMem-Medium · QA only][halu] | GPT-6.1 Terra | 2,904 / 3,467 | 83.76% | [Omni #36][omnipr] |

**LongMemEval-S** used the same 500 answers for both prompts. The judge accepted 18 more with the OmniMemEval prompt. Each prompt ran once per answer. All four rows used `gpt-4o-mini-2024-07-18` for grading.

### 🧭 Retrieval, source references and safety checks

| Public evaluation | Metric | Local result | Submission |
| :--- | :--- | ---: | :--- |
| [ATM-Bench Main][atm] | Recall@10 · 1,013 queries | **83.74%** | [Previous #18][atmpost] |
| [ATM-Bench Hard][atm] | Recall@10 · 31 queries | **81.15%** | [Previous #18][atmpost] |
| [LegalBench-RAG mini][legal] | Marked-character recall@5 · neutral filenames | **88.51%** | [#112][ambpost] |
| [PrecisionMemBench][precision] | Single-turn checks · session turns | **77/77 · 12/12** | [#22][precisionpost] |
| [ADEBench][ade] | Quick Core | **51.9/55** | [#9][adepost] |
| [MemoryStackBench][stack] | Safety checks | **33/33** | [#2][stackpost] |

Both public ATM-Bench splits informed retrieval tuning. The Hard gain comes from one of 31 questions. QS and official placement are unavailable.

### 🧩 Long contexts, preferences and agent interactions

| Task | Result | Measure | Status |
| :--- | ---: | :--- | :--- |
| [BEAM 100K][hundred] | **75.90** | Complete run · 400 questions | [Omni #36][omnipr] |
| [BEAM 10M][ten] | **68.29** | Mean nugget score out of 100 · 200 questions | [Omni #36][omnipr] |
| [PersonaMem v2][pm] | **83.06%** | Supervised option ranker · 4,153 / 5,000 | [Listed · Omni #43][omni43] |
| [AMA-Bench][ama] | **71.36%** | Mean of 24 cells · 2,496 questions | 🧪 Self-evaluated |

We excluded 20 training rows overlapping PersonaMem v2 benchmark users. The same model scored 81.22% without history. Adding retrieval yielded 92 more correct answers. The AMA-Bench candidate used GPT-6.2 Sol for answers and GPT-5.4 for grading. This version has not been submitted.

[Round 24 checks][r24] · [December 18 runs][report] · [Submission status][boards24] · [OmniMemEval #36][omnipr] · [JamJet #20][jam]

## Quick start

**[Stable installer · v1.0.0][stable]** · Python 3.10+ with SQLite FTS5 · [Upgrade an existing archive](docs/deployment.md#upgrading)

**macOS / Linux**

```bash
curl -fsSLo install-memory-book.sh https://raw.githubusercontent.com/Afloat16/AI-Memory-Book/v1.0.0/scripts/install.sh
bash install-memory-book.sh
```

<details>
<summary><strong>🪟 Windows PowerShell</strong></summary>

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/Afloat16/AI-Memory-Book/v1.0.0/scripts/install.py -OutFile install-memory-book.py
py -3 -I -X utf8 .\install-memory-book.py
```

</details>

**Connect a client** · Pick one of [the supported profiles](docs/integrations.md#supported-profiles), then restart the client.

```bash
memory-book doctor
memory-book setup --client codex
```

For Claude Code or Gemini CLI, replace `codex` with `claude-code` or `gemini`. Transcript capture is [opt-in](docs/deployment.md#background-capture). Bind a connection with `--mcp-project PROJECT_ID`.

**📦 [v1.0.0 release notes](docs/releases/v1.0.0.md)** · Default retrieval runs locally. Each report documents its task-specific configuration.

[Compact citations](docs/topic-catalog.md#short-references-in-the-delivered-text) · [Action history](docs/trajectory.md#preserve-a-complete-text-interaction) · [Dated evidence](docs/dated-evidence.md) · [Long conversations](docs/archive-retrieval.md)

## Try it locally

From a checkout in a fresh virtual environment, import the [sample conversations](examples/engineering-workflow.json) and look up a corrected setting.

```bash
python -m pip install .
memory-book --db demo.db import examples/engineering-workflow.json --format canonical
memory-book --db demo.db recall "current kv_cache block_size" --project inference-demo --limit 1
```

The page explains why longer sequences exceeded the memory budget at **128**, prompting a switch to **32**. The other project’s **256** stays out of the result.

<details>
<summary><strong>🖥️ Browse the original pages</strong></summary>

Run `memory-book --db demo.db serve` and open [the local reader](http://127.0.0.1:8765).

![Local reader showing a project, its chapters and the original messages](docs/assets/reader-desktop-en.png)

</details>

🔒 Default ingestion and lexical search make no model calls. The local database is unencrypted. Your client can send recalled text to its model.

[Deployment](docs/deployment.md) · [Backups](docs/deployment.md#back-up-and-check-the-archive) · [Architecture](docs/architecture.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

[report]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218
[preview]: benchmarks/reports/streaming/README.md
[omni-current]: https://github.com/MemTensor/OmniMemEval/blob/b591065cf6190d63f1a13808dc0a0b942b3cbafc/docs/user_memory/results.md#result-summary
[omni43]: https://github.com/MemTensor/OmniMemEval/pull/43
[boards24]: benchmarks/reports/round24-20261223/boards.md
[r24]: benchmarks/reports/round24-20261223/README.md
[hundred]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/beam100k
[jamboard]: https://jamjet.dev/benchmarks/engram-longmemeval/
[omni]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/omni
[original]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/original
[pm]: benchmarks/reports/round24-20261223/pm/README.md
[loco]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/locomo
[halu]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/halumem
[ten]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/beam10m
[ama]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round21-20261218/ama
[atm]: benchmarks/reports/round24-20261223/atm/README.md
[precision]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/precision
[ade]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/ade
[stack]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/memorystackbench
[legal]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/legalbench
[stable]: https://github.com/Afloat16/AI-Memory-Book/releases/tag/v1.0.0
[omnipr]: https://github.com/MemTensor/OmniMemEval/pull/36
[jam]: https://github.com/jamjet-labs/engram/issues/20
[atmpost]: https://github.com/ATMbench/atmbench.github.io/issues/18
[ambpost]: https://github.com/hindsightai/agent-memory-benchmark/pull/112
[precisionpost]: https://github.com/tenurehq/precisionMemBench/pull/22
[adepost]: https://github.com/adecubed/adebench/pull/9
[stackpost]: https://github.com/aetna000/MemoryStackBench/pull/2
