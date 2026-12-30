# ![AI-Memory-Book](docs/readme-assets/book.svg)

<p align="center"><strong>换个对话，接着做项目。找回当时的决定、后来的修正和对应原文。</strong></p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://github.com/Afloat16/AI-Memory-Book/releases/tag/v1.0.0">📦 v1.0.0</a> ·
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

### 主办方公开成绩 · 2026-12-30

[JamJet][jamboard] 在 LongMemEval-S 榜单上将 AI-Memory-Book 列为 **第 4 / 7 名**，首轮为 **89.8%（449 / 500）**。主办方复核了判分计数，未独立重跑。后续调优的 92.40% 只在脚注中列出，不参与排名。

[OmniMemEval 汇总表][omni-current] 已收录以下六项成绩。位置由我们按各列数值计算，三列最高均出自同一张表。各项目的模型、预算与调优条件不同。

| 评测 | 收录成绩 | 按公开数值计算的位置 |
| :--- | ---: | ---: |
| LongMemEval | 96.00% | **1 / 19** |
| BEAM 10M | 68.29 | **1 / 15** |
| PersonaMem v2 | 83.06% | **1 / 16** |
| LoCoMo | 92.14% | 2 / 21 |
| BEAM 100K | 75.90 | 3 / 18 |
| HaluMem | 83.76% | 6 / 17 |

全表共 22 个项目，每列仅计有数值的项目，每个项目计一次，排除未跑分占位、额外配置和通用基线。位置为严格高于本项目的数量加一。BEAM 为百分制要点得分。这些是此前版本的公开成绩。详见[历史投稿记录][boards24]和[第 24 轮报告][r24]。

### 本地开发测试与投稿明细

**[2.0.0.dev2 开发预览][preview]**　用 `import-jsonl` 分批提交长日志，或用 `search-messages --also` 让多个问题共享一次索引。需要整批回滚时使用 `import --atomic`。稳定安装器仍使用 v1.0.0。下方各表记录的是此前投稿时的结果。

### 💬 对话问答

[![问答准确率。LongMemEval-S 在 OmniMemEval 评判下为 96.00%（480/500），原版评判下为 92.40%（462/500）。LoCoMo 四类 92.14%（1,419/1,540）。HaluMem-Medium 83.76%（2,904/3,467）。](docs/readme-assets/qa-2026-12-18.svg)][report]

| 问答任务 | 答题模型 | 答对 / 总数 | 准确率 | 投稿 |
| :--- | :--- | ---: | ---: | :--- |
| [LongMemEval-S · OmniMemEval][omni] | GPT-6.2 Sol | 480 / 500 | 96.00% | [Omni #36][omnipr] |
| [LongMemEval-S · 原版提示][original] | GPT-6.2 Sol | 462 / 500 | 92.40% | [JamJet #20][jam] |
| [LoCoMo · 四个非对抗类别][loco] | GPT-6.2 Sol | 1,419 / 1,540 | 92.14% | [Omni #36][omnipr] |
| [HaluMem-Medium · 仅问答][halu] | GPT-6.1 Terra | 2,904 / 3,467 | 83.76% | [Omni #36][omnipr] |

**LongMemEval-S** 共用 500 份答案。`gpt-4o-mini-2024-07-18` 按两套提示各评一次，OmniMemEval 提示多判对 18 题。上表四行均使用该评分模型。

### 🧭 检索、来源引用与安全检查

| 公开评测 | 指标 | 本地实测 | 投稿 |
| :--- | :--- | ---: | :--- |
| [ATM-Bench Main][atm] | Recall@10，1,013 题 | **83.74%** | [前版 #18][atmpost] |
| [ATM-Bench Hard][atm] | Recall@10，31 题 | **81.15%** | [前版 #18][atmpost] |
| [LegalBench-RAG mini][legal] | 中性文件名，标注字符召回率@5 | **88.51%** | [#112][ambpost] |
| [PrecisionMemBench][precision] | 单轮检查 · 会话轮次 | **77/77 · 12/12** | [#22][precisionpost] |
| [ADEBench][ade] | Quick Core | **51.9/55** | [#9][adepost] |
| [MemoryStackBench][stack] | 安全检查 | **33/33** | [#2][stackpost] |

ATM-Bench 仅评检索，两组公开题都用于调参。Hard 只有 31 题，本次提升来自 1 题。尚无 QS 分数或正式名次。

### 🧩 长文本、偏好与交互记忆

| 任务 | 结果 | 统计口径 | 状态 |
| :--- | ---: | :--- | :--- |
| [BEAM 100K][hundred] | **75.90** | 完整评测，400 题 | [Omni #36][omnipr] |
| [BEAM 10M][ten] | **68.29** | 200 题要点得分均值，满分 100 | [Omni #36][omnipr] |
| [PersonaMem v2][pm] | **83.06%** | 监督式选项排序 · 4,153 / 5,000 | [已收录 · Omni #43][omni43] |
| [AMA-Bench][ama] | **71.36%** | 2,496 题，24 个分组等权平均 | 🧪 新版仅自测 |

PersonaMem v2 训练前移除了 20 道与评测用户重叠的题。去掉历史后同一模型仍有 81.22%，使用历史净增 92 题。AMA-Bench 由 GPT-6.2 Sol 答题、GPT-5.4 评分，此版尚未投稿。

[第 24 轮复核][r24] · [12 月 18 日记录][report] · [投稿状态][boards24] · [OmniMemEval #36][omnipr] · [JamJet #20][jam]

## 快速开始

**[稳定版安装器 · v1.0.0][stable]** · 需要 Python 3.10+ 和 SQLite FTS5 · [升级已有归档](docs/deployment.md#upgrading)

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

**连接客户端** · 从[支持列表](docs/integrations.md#supported-profiles)选择客户端，配置后重启。

```bash
memory-book doctor
memory-book setup --client codex
```

使用 Claude Code 或 Gemini CLI 时，将 `codex` 换成 `claude-code` 或 `gemini`。需要时再[开启对话采集](docs/deployment.md#background-capture)。加上 `--mcp-project PROJECT_ID` 可限定项目。

**📦 [v1.0.0 发布说明](docs/releases/v1.0.0.md)** · 默认检索仍在本地运行。评测使用的专用配置见各项报告。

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
