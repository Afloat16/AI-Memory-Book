# ![AI-Memory-Book](docs/readme-assets/book.svg)

<p align="center"><strong>换个对话，接着做项目。找回当时的决定、后来的修正和对应原文。</strong></p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#评测结果">评测结果</a> ·
  <a href="docs/integrations.md#supported-profiles">客户端</a> ·
  <a href="docs/agent-guide.md">MCP 工具</a> ·
  <a href="LICENSE">MIT</a>
</p>

| 📚 每个项目一本书 | 🔎 每条证据可追溯 | 🔌 多端共享本地记忆 |
| :--- | :--- | :--- |
| 将 MCP 连接绑定到指定项目，隔离同名任务。 | 中英文检索，按页面 ID 回看原始对话。 | Codex、Claude Code 和 Gemini CLI 共用一份 SQLite 归档。 |

## 评测结果

**🧪 公开集自测 · 2026-12-18**　以下数据由项目团队测得，主办方尚未确认排名。

[![问答准确率。LongMemEval-S 在 OmniMemEval 评判下为 96.00%（480/500），原版评判下为 92.40%（462/500）。LoCoMo 四类 92.14%（1,419/1,540）。HaluMem-Medium 83.76%（2,904/3,467）。](docs/readme-assets/qa-2026-12-18.svg)][report]

**LongMemEval-S** 的两行共用同一批 500 份答案。[OmniMemEval 评判提示][omni]比[原版提示][original]多判对 18 题。两套提示各完整评分一次。

📨 **已投稿** · [OmniMemEval #36][omnipr] 包含 [LoCoMo][loco]、[HaluMem 问答][halu]、LongMemEval-S 和下表标注的两项。[JamJet #20][jam] 采用 LongMemEval 原版评判提示。

| 任务 | 结果 | 统计口径 | 状态 |
| :--- | ---: | :--- | :--- |
| [BEAM 10M][ten] | **68.29** | 200 题要点得分均值，满分 100 | [📨 已投稿][omnipr] |
| [PersonaMem v2][pm] | **54.36%** | 本地分类器答对 2,718 / 5,000 | [📨 已投稿][omnipr] |
| [AMA-Bench][ama] | **71.36%** | 2,496 题，24 个分组等权平均 | 🧪 新版仅自测 |
| [BEAM 100K][partial] | — | 新版 400 题中有 26 题未评完 | ⏳ 评分未完成 |

<details>
<summary><strong>🔬 查看答题模型、判分方式与限制</strong></summary>

| 问答任务 | 答题模型 | 答对 / 总数 | 准确率 |
| :--- | :--- | ---: | ---: |
| [LongMemEval-S · OmniMemEval][omni] | GPT-6.2 Sol | 480 / 500 | 96.00% |
| [LongMemEval-S · 原版提示][original] | GPT-6.2 Sol | 462 / 500 | 92.40% |
| [LoCoMo · 四个非对抗类别][loco] | GPT-6.2 Sol | 1,419 / 1,540 | 92.14% |
| [HaluMem-Medium · 仅问答][halu] | GPT-6.1 Terra | 2,904 / 3,467 | 83.76% |

- 四行均由 `gpt-4o-mini-2024-07-18` 评分。开发中使用过公开样本，各任务的答题模型、提示和上下文预算有差异。
- [PersonaMem v2][pm] 用本地分类器作答。训练前剔除 20 道重叠题，测试集完整保留。
- [AMA-Bench][ama] 由 GPT-6.2 Sol 答题、GPT-5.4 评分。此版尚未投稿，24 个分组权重相同。
- [BEAM 100K][partial] 新配置尚未评完，表中省略了部分评分和旧配置的成绩。

[离线复核分数][report] · [投稿记录][status]

</details>

<details>
<summary><strong>🧭 查看检索、来源引用与安全检查</strong></summary>

| 公开评测 | 指标 | 本地实测 | 投稿 |
| :--- | :--- | ---: | :--- |
| [ATM-Bench Main][atm] | Recall@10，1,013 题 | **83.39%** | [#18][atmpost] |
| [ATM-Bench Hard][atm] | Recall@10，31 题 | **80.83%** | [#18][atmpost] |
| [LegalBench-RAG mini][legal] | 中性文件名，标注字符召回率@5 | **88.51%** | [#112][ambpost] |
| [PrecisionMemBench][precision] | 单轮检查 · 会话轮次 | **77/77 · 12/12** | [#22][precisionpost] |
| [ADEBench][ade] | Quick Core | **51.9/55** | [#9][adepost] |
| [MemoryStackBench][stack] | 安全检查 | **33/33** | [#2][stackpost] |

ATM-Bench 仅评检索，Hard 样本较少。各项任务与分母不同，请按行查看。

</details>

## 快速开始

**[稳定版安装器 · v0.13.0][stable]** · 需要 Python 3.10+ 和 SQLite FTS5 · [升级已有归档](docs/deployment.md#upgrading)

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

**连接客户端** · 从[支持列表](docs/integrations.md#supported-profiles)选择客户端，配置后重启。

```bash
memory-book doctor
memory-book setup --client codex
```

使用 Claude Code 或 Gemini CLI 时，将 `codex` 换成 `claude-code` 或 `gemini`。需要时再[开启对话采集](docs/deployment.md#background-capture)。加上 `--mcp-project PROJECT_ID` 可限定项目。

**🧩 源码预览 · [0.14.0.dev1](docs/development-014.md)** · 评测使用各任务的专用配置，稳定版安装器提供发布版的默认功能。

[短引用](docs/topic-catalog.md#short-references-in-the-delivered-text) · [完整动作记录](docs/trajectory.md#preserve-a-complete-text-interaction) · [带日期的原文](docs/dated-evidence.md) · [长对话检索](docs/archive-retrieval.md)

## 本地体验

在源码目录和新的虚拟环境中导入[示例对话](examples/engineering-workflow.json)，查找一项改过的配置。

```bash
python -m pip install .
memory-book --db demo.db import examples/engineering-workflow.json --format canonical
memory-book --db demo.db recall "current kv_cache block_size" --project inference-demo --limit 1
```

引用页记录了改动原因。长序列超出了内存预算，因此将 **128** 改成了 **32**。另一个项目的 **256** 不会混入结果。

<details>
<summary><strong>🖥️ 在浏览器中查看原文</strong></summary>

运行 `memory-book --db demo.db serve`，打开[本地阅读器](http://127.0.0.1:8765)。

![本地阅读器中的项目、章节和原始消息](docs/assets/reader-desktop.png)

</details>

🔒 默认写入和词法检索均不调用模型。本地数据库未加密，客户端可能将检索到的文本发送给模型。

[部署](docs/deployment.md) · [备份](docs/deployment.md#back-up-and-check-the-archive) · [架构](docs/architecture.md) · [安全](SECURITY.md) · [参与贡献](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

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
