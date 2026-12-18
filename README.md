# ![AI-Memory-Book](docs/readme-assets/book.svg)

<p align="center"><strong>Pick up a project in a new chat. Find the decision, the correction and the original message.</strong></p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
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

**🧪 Public development data · 2026-12-18** · We ran these evaluations. The organizers have yet to confirm any rankings.

[![QA accuracy. LongMemEval-S, OmniMemEval judge 96.00% (480/500), original judge 92.40% (462/500). LoCoMo categories 1–4 92.14% (1,419/1,540). HaluMem-Medium 83.76% (2,904/3,467).](docs/readme-assets/qa-2026-12-18.svg)][report]

**LongMemEval-S** · We graded each of the 500 answers once per prompt. The [OmniMemEval prompt][omni] accepted 18 more answers than the [original prompt][original].

📨 **Submitted** · [OmniMemEval #36][omnipr] covers [LoCoMo][loco], [HaluMem QA][halu], LongMemEval-S and the tasks marked below. [JamJet #20][jam] uses the original LongMemEval prompt.

| Task | Result | Measure | Status |
| :--- | ---: | :--- | :--- |
| [BEAM 10M][ten] | **68.29** | Mean nugget score out of 100 · 200 questions | [📨 Submitted][omnipr] |
| [PersonaMem v2][pm] | **54.36%** | Supervised classifier · 2,718 / 5,000 | [📨 Submitted][omnipr] |
| [AMA-Bench][ama] | **71.36%** | Mean of 24 cells · 2,496 questions | 🧪 Candidate only |
| [BEAM 100K][partial] | — | 26 of 400 questions still need grading | ⏳ Incomplete |

<details>
<summary><strong>🔬 Readers, grading and limitations</strong></summary>

| QA task | Reader | Correct | Accuracy |
| :--- | :--- | ---: | ---: |
| [LongMemEval-S · OmniMemEval][omni] | GPT-6.2 Sol | 480 / 500 | 96.00% |
| [LongMemEval-S · Original][original] | GPT-6.2 Sol | 462 / 500 | 92.40% |
| [LoCoMo · four non-adversarial categories][loco] | GPT-6.2 Sol | 1,419 / 1,540 | 92.14% |
| [HaluMem-Medium · QA only][halu] | GPT-6.1 Terra | 2,904 / 3,467 | 83.76% |

- All four rows used `gpt-4o-mini-2024-07-18` for grading. Public examples informed development. Readers, prompts and context limits vary by task.
- [PersonaMem v2][pm] excluded 20 overlapping training questions. The local classifier answered every test question.
- [AMA-Bench][ama] uses GPT-6.2 Sol with GPT-5.4 grading. This candidate has not been submitted. The 24-cell average weights cells equally.
- The [BEAM 100K checkpoint][partial] covers a new configuration. Its partial grades and the previous configuration's score are excluded here.

[Recompute the totals offline][report] · [Submission records][status]

</details>

<details>
<summary><strong>🧭 Retrieval, source references and safety checks</strong></summary>

| Public evaluation | Metric | Local result | Submission |
| :--- | :--- | ---: | :--- |
| [ATM-Bench Main][atm] | Recall@10 · 1,013 queries | **83.39%** | [#18][atmpost] |
| [ATM-Bench Hard][atm] | Recall@10 · 31 queries | **80.83%** | [#18][atmpost] |
| [LegalBench-RAG mini][legal] | Marked-character recall@5 · neutral filenames | **88.51%** | [#112][ambpost] |
| [PrecisionMemBench][precision] | Single-turn checks · session turns | **77/77 · 12/12** | [#22][precisionpost] |
| [ADEBench][ade] | Quick Core | **51.9/55** | [#9][adepost] |
| [MemoryStackBench][stack] | Safety checks | **33/33** | [#2][stackpost] |

ATM-Bench measures retrieval only. Its Hard split is small. The other rows use different tasks and denominators.

</details>

## Quick start

**[Stable installer · v0.13.0][stable]** · Python 3.10+ with SQLite FTS5 · [Upgrade an existing archive](docs/deployment.md#upgrading)

**macOS / Linux**

```bash
curl -fsSLo install-memory-book.sh https://raw.githubusercontent.com/Afloat16/AI-Memory-Book/v0.13.0/scripts/install.sh
bash install-memory-book.sh
```

<details>
<summary><strong>🪟 Windows PowerShell</strong></summary>

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/Afloat16/AI-Memory-Book/v0.13.0/scripts/install.py -OutFile install-memory-book.py
py -3 -I -X utf8 .\install-memory-book.py
```

</details>

**Connect a client** · Pick one of [the supported profiles](docs/integrations.md#supported-profiles), then restart the client.

```bash
memory-book doctor
memory-book setup --client codex
```

For Claude Code or Gemini CLI, replace `codex` with `claude-code` or `gemini`. Transcript capture is [opt-in](docs/deployment.md#background-capture). Bind a connection with `--mcp-project PROJECT_ID`.

**🧩 Source preview · [0.14.0.dev1](docs/development-014.md)** · The evaluations use task-specific code. The stable installer ships the release defaults.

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
[status]: https://github.com/Afloat16/AI-Memory-Book/blob/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/submissions.md
[omni]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/omni
[original]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/original
[pm]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/pm
[loco]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/locomo
[halu]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/halumem
[ten]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/beam10m
[partial]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round23-20261218/beam100k
[ama]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round21-20261218/ama
[atm]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round22-20261218/atm
[precision]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/precision
[ade]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/ade
[stack]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/memorystackbench
[legal]: https://github.com/Afloat16/AI-Memory-Book/tree/bcc7abd1c00575b1d4f8ea30bbb0e825dad35c10/benchmarks/reports/round20-20261218/legalbench
[stable]: https://github.com/Afloat16/AI-Memory-Book/releases/tag/v0.13.0
[omnipr]: https://github.com/MemTensor/OmniMemEval/pull/36
[jam]: https://github.com/jamjet-labs/engram/issues/20
[atmpost]: https://github.com/ATMbench/atmbench.github.io/issues/18
[ambpost]: https://github.com/hindsightai/agent-memory-benchmark/pull/112
[precisionpost]: https://github.com/tenurehq/precisionMemBench/pull/22
[adepost]: https://github.com/adecubed/adebench/pull/9
[stackpost]: https://github.com/aetna000/MemoryStackBench/pull/2
