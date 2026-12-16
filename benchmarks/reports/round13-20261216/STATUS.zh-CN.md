# 记忆榜单核查 · 2026 年 12 月 16 日

本表区分公开集自测、报名、代码投稿和主办方公布的排名。核查时未找到主办方确认 AI-Memory-Book 第一的记录。投稿状态以链接中的最新记录为准。

## 统计方法

按可核实的独立项目统计。同项目不同参数、版本、模型、客户端和数据子集合并。排除无记忆对照、通用检索基线、Oracle、无分数的占位及未验证声明。零分如属已完成的测评，仍视为实测。优先推进至少六个项目有实分且有公开排名途径的榜单。平台合计和可直接比较的赛道分别列出。主办方自研产品计入实测项目，并说明其身份。论文基线与社区投稿可分时另列。

## 超过五个实测项目的公开入口

| 榜单与依据 | 去重口径 | 本轮进展 |
| --- | --- | --- |
| [ADEBench](https://adebench.dev/) | 18 个计分行，Counterparts、agentmemory 各合并一组配置，共 16 个项目，包含主办方 ADE Brain。quick Core 决定排名，public2 单列。 | [#8](https://github.com/adecubed/adebench/pull/8) 已合入。主办方负责登记和私测。未见本站项目行。[同一适配器升级](https://github.com/Afloat16/adebench/commit/72e184f0a5dade4549d17254aac91077b2784212) 已复现，尚无新版上游 PR 回执。 |
| [PrecisionMemBench](https://github.com/tenurehq/precisionMemBench/blob/main/SUBMITTING.md) | [HF CSV](https://huggingface.co/datasets/tenurehq/precisionmembench/blob/main/leaderboard.csv) 的 13 个有分行，扣除 vector 与 Open Knowledge Format 两个对照，剩 11 个项目，含主办方 Tenure。README 与 CSV 的日期不同。 | [#22](https://github.com/tenurehq/precisionMemBench/pull/22) 开放中，主办方以提交的 wrapper 自行跑分。未重复投稿。 |
| [RonsenbergVI 的 Agent Memory Benchmark](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/41b0027/RESULTS.md) | LoCoMo 40 行，4 行无判分，36 个有效配置合为 8 个项目。LongMemEval xs-shared 32 个有效配置合为 7 个项目。两表合计仍为 8 个项目。 | 按[先申请收录的规则](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/41b0027/.github/ISSUE_TEMPLATE/new_system.yml) 提交 [#311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311)，等待同意。[本地插件](../../experiments/ronsenberg/)已通过真实上游 CLI 发现和 6 项契约测试，尚无正式跑分。 |
| [Bench’d](https://benchd.ai/leaderboard) | 13 个有分行，去掉无记忆基线、合并两项 Mem0 后共 11 个项目。46 个 Listed 不计。单个[分榜](https://benchd.ai/methodology)未单独超过五个。 | 三份原始清单均通过官方 CLI 本地验签。[提交入口](https://benchd.ai/submit)对应的 API 均返回 HTTP 400，无接收回执。清单的总分字段为空，另一验签实现也未通过。[详情](benchd/README.md) |
| [ATM-Bench](https://atmbench.github.io/leaderboard.html) | 主表 35 行，13 个 Oracle 行、10 个论文方法及对照行、12 个社区配置。社区项目为 Memexa、RE-call、MediaFind、Graphon、SenseMem、Rolling-Memory，共 6 个。 | 主榜按问答 QS 排名。[公开文本检索](atm/)已覆盖 Main 1,013 题和 Hard 31 题。未测 QS，未确认仅交 Recall@10 能获得名次，未报主榜。 |
| [MTEB 的 LMEB](https://github.com/embeddings-benchmark/mteb/blob/c640b8e47611144d6b37baf9024cc65f720ec179/docs/contributing/adding_a_model.md) | [公开结果](https://github.com/embeddings-benchmark/results/tree/f55b8c0/results)中，BGE、E5、GTE、DenseOn、UAE、F2LLM、Jina、Diver 至少 8 个不同模型系列有 LoCoMo 和 LongMemEval 实测。属于检索组件榜。 | 已验证 10 项协议模拟，完成 2/22 个任务。上游依赖要求可由 PyPI 安装，尚未找到本产品的 PyPI 发行包。未注册、未提交总榜。 |

## 已有参赛工作及其他候选

- [ColdStack Arena](https://www.coldstack.dev/arena/) 的 B 表有 7 个实测行。合并 bettermemory 两个客户端，去掉 Markdown、BM25 两基线，余 ColdMemory、mousa、bettermemory、Mem0 Local 四个项目。Hindsight、Supermemory 待跑。A 表 8 个实测行对应 3 个项目、2 个额外配置和 3 个基线。两表并集仍为 4。该榜按指标比较，未发布统一总分。按专项要求继续已有准备工作。[#35](https://github.com/coldstack-dev/coldstack/issues/35) 是贡献前议题。[签署版](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb) 与[四系统预览](https://github.com/Afloat16/coldstack/commit/2979fa57d4244e16e9971a24d6aa8ba78b549315) 的 Git 树完全一致，单次提交带 DCO。19 项 Arena 测试通过。上游 PR 仍待回执。四系统本地表包含两个记忆项目和两个基线，不能当成官网阵容。公开 40% 上的 30/30 事实、500/500 压缩检查未涵盖封存部分。
- [Hindsight AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) 与 RonsenbergVI 是不同项目。[同步提交](https://github.com/Afloat16/agent-memory-benchmark/commit/513f5b98e8aaf215bb9f524bb23b8a31da59ee0e) 保留 97 条上游结果和 5 条本项目结果，校验了全部 123 个输出文件。GitHub 显示分支冲突已解决。上游 97 条原生记录中的 Hindsight、Cognee、Hermes 属于 3 个系统，实验设置和外部未验证数据不另计。此次同步没有改变成绩。
- [MemOS](https://github.com/Markgatcha/memos/blob/main/docs/benchmark-leaderboard.md) 的 4 个正式行均为 MemOS，另 3 条未验证声明不计。[#129](https://github.com/Markgatcha/memos/pull/129) 仍开放。保留已有投稿。
- [LongMemEval-V2](https://github.com/xiaowu0162/xiaowu0162.github.io/blob/master/longmemeval-v2/static/data/leaderboard.json) 有 3 项 Small 社区提交，Medium 暂无。4 项参考方法和 2 项基线单列。[AML 第二期已结束](https://agentmemoryleaderboard.ai/blog?lang=zh&post=phase2-post-competition-faq-20261203)，未见第三期开放公告。这两项目前仅用于开发核验。
- GateMem、THUIR MemoryBench、Agora、MemoryStress、DolphinBench 未核实到超过五个有分的独立外接记忆项目。OmniMemEval 未核实可获公开名次的入口。MemGUI-Bench 要求完整移动端智能体。未将这些候选计入可立即报名的名单。

主项目 [#14](https://github.com/Afloat16/AI-Memory-Book/pull/14)、[#15](https://github.com/Afloat16/AI-Memory-Book/pull/15)、[#16](https://github.com/Afloat16/AI-Memory-Book/pull/16) 均已由上游合入。第 13 轮以 [d9e7fc61](https://github.com/Afloat16/AI-Memory-Book/commit/d9e7fc611f7f178935aab23baa87c9dd0508cb58) 为基准。[本地对照及复现说明](README.md)
