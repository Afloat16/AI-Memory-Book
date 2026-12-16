# 独立记忆榜复核 · 2026 年 12 月 16 日

按每个榜单有公开实测的不同记忆项目计数，达到六个才列入优先参赛范围。重复版本、模型、客户端、不同 k 和配置合并。扣除对照、Oracle、待测与未核验自报，已完成的零分保留。主办方自己的产品可以计入，单独注明。下列链接均指向对应项目或原始数据，不代表已获得排名。

## 新确认的公开入口

[GiulioDER 的 agent-memory-bench](https://giulioder.github.io/agent-memory-bench/) 已公开 **6 个记忆项目**。主办方的 RE-call 和 mempalace 参加 official-003，supermemory、cognee、Claude Mem 和 Graphiti 各有实测并按任务、随机种子、实验条件对齐。排除 bare、placebo、claude_md、fs_grep 四个对照和 protocol、recall_prefetch 两项参考。站点[当前配置](https://giulioder.github.io/agent-memory-bench/data/leaderboard.config.json)与[逐项目成绩和方法限制](https://github.com/GiulioDER/agent-memory-bench/blob/f460123bf7cc951bf09af8ccb37135d365c42211/docs/STATUS.md#vendor-arms-published-2026-09-26)优先于 [HF 旧镜像](https://huggingface.co/spaces/Gde05/agent-memory-bench/blob/main/README.md)。各产品配对样本数不同，按预先导入的语料测检索效果，尚无任何产品相对基线显著领先的证据。

[正式入口](https://giulioder.github.io/agent-memory-bench/submit.html)接收科学产品榜的适配器 PR，奖金挑战赛尚未开放。要求已发布且可安装的 Claude Code 插件、MCP 服务或生命周期钩子，附适配器、冻结的默认配置、供应方审查记录和版本锁定。可免费进行本地契约和模拟流程测试。实际测量另需预注册、真实运行和完整披露，公开项目合入与最终收录由主办方决定。

已投 [#124](https://github.com/GiulioDER/agent-memory-bench/pull/124)，使用符合发行要求的 v0.13.0。等待主办方决定收录。

## 既有公开榜与投稿

| 榜单 | 最新可核实口径 | 入口与限制 |
| --- | --- | --- |
| [MemoryStackBench](https://aetna000.github.io/MemoryStackBench/leaderboard/leaderboard.json) | 21 个实测行，TencentDB 三合一，AutoGen + Mem0 并入 Mem0，Zep 与 Graphiti 保守同组，余 17 项，含作者的 atmem。13 行为 33/33。 | [#2](https://github.com/aetna000/MemoryStackBench/pull/2) |
| [ADEBench](https://adebench.dev/) | 18 个计分行，Counterparts 与 agentmemory 各合并两行，余 16 项，含主办方 ADE Brain。 | [#8](https://github.com/adecubed/adebench/pull/8) 已合入，同一适配器见 [#9](https://github.com/adecubed/adebench/pull/9)。 |
| [Bench’d](https://benchd.ai/leaderboard) | 平台 13 个计分行，扣除无记忆基线、合并 Mem0 两行，余 11 项。46 项 Listed 不计，不等于同一分榜有 11 项。 | [#7](https://github.com/benchdai/harness/pull/7) 请求免费独立复测。 |
| [PrecisionMemBench](https://huggingface.co/datasets/tenurehq/precisionmembench/blob/main/leaderboard.csv) | 13 行有实测，去掉 vector 与 Open Knowledge Format 两个对照，余 11 项，含主办方 Tenure。 | [#22](https://github.com/tenurehq/precisionMemBench/pull/22) |
| [RonsenbergVI](https://github.com/RonsenbergVI/agent-memory-benchmarks/blob/main/RESULTS.md) | LoCoMo 40 行中 36 个有判分配置对应 8 个项目。LongMemEval xs-shared 32 行为其中 7 项。 | [#311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) 为接入申请。 |
| [AMA-Bench](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/main/data/agent.jsonl) | 智能体表 18 行均已核验，扣除向量与长上下文两个对照，余 16 项，含主办方 AMA-agent。 | [要求](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/main/app.py)提供完整答案、逐题自评，等待官方周度评审。仅检索不计分。 |
| [ATM-Bench](https://atmbench.github.io/leaderboard.html) | 主表 35 行，13 个 Oracle、10 个论文方法及对照行另计。社区 12 行对应 Memexa、RE-call、MediaFind、Graphon、SenseMem、Rolling-Memory 六项。 | 主榜按问答 QS 排序。点击 Recall@10 后会重排数字名次，未测字段可空。已按[榜单规则](https://github.com/atmbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/README.md#updating-the-leaderboard)验证仅检索行的格式。已按公开 Issue 入口提交 [#18](https://github.com/atmbench/atmbench.github.io/issues/18)，收录仍取决于主办方。 |

[ATM-Bench Hard 数据](https://github.com/atmbench/atmbench.github.io/blob/33fa6738888ef855ffed97174b730ea6e92b2266/static/js/atm_hard_rows.js)另有 161 行。先排除 18 个 Oracle 和 127 个 Agent 配置，余 13 个 Memory、3 个 RAG 行。合并 A-Mem、MemPalace、Rolling-Memory 和 Memexa 的配置后，Memory 有九个实测项目，含五个论文对照和四个社区项目。RAG 三行对应两个项目，未跨表相加。若只看社区项目，单独 Hard 未过六项。Main 已过线。两个分组可在同一份榜单材料中报告。

[MTEB 的 LMEB 检索组件榜](../round13-20261216/STATUS.zh-CN.md)有八个以上实测模型系列。此前已复现 22 个任务中的 2 个，模型注册与可安装依赖条件尚未满足，未提交总榜。AMA-Bench 仍缺逐题答案和自评。[上轮检索诊断](https://github.com/Afloat16/AI-Memory-Book/tree/4eff77e260c0fed4844bb1c803462ca582da9dd0/benchmarks/reports/round14-20261216/ama)不能换算成问答成绩。

## 专项和历史投稿

- [ColdStack](https://www.coldstack.dev/arena/) B 表 7 个有分行，bettermemory 的两个客户端合并，剔除 Markdown、BM25 后为 4 项。Hindsight 和 Supermemory 为待跑。A 表 8 行中有 3 个项目、2 个额外配置和 3 个基线，两表去重仍为 4。主办方按指标对比，未发布统一总分。保留用户指定的四系统 DCO 表。
- Hindsight AMB 上游 97 条原生记录只对应 Hindsight、Cognee 和 Hermes 三个系统。#112 另有本项目五条记录。[MemOS](https://github.com/Markgatcha/memos/blob/main/docs/benchmark-leaderboard.md)四个有分行是同一个项目的四种配置，另三项未验证自报不计。两个项目的既有投稿均保留。

上述在线结果中未见 AI-Memory-Book 的正式成绩行。[ColdStack #36](https://github.com/coldstack-dev/coldstack/pull/36)、[Hindsight AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) 和 [MemOS #129](https://github.com/Markgatcha/memos/pull/129) 沿用原投稿。核查时未收到上述主办方的新确认，自动化评审与工作流状态均不计入官方名次。

## 暂不计入的其他入口

- [LifeBench 2.0](https://huggingface.co/spaces/C1754955896/Lifebench-Leaderboard/blob/160ea894b7e0aaaf5d81332a0378d5e5a972e7bd/index.html) 的 14 行中去掉一行 Gold Evidence，Hindsight 与 EverMemOS 各合并三个底模，余九种方法。[评测仓库](https://github.com/1754955896/LifeBench_eval)支持自行测试，未找到允许第三方取得正式名次的提交规则。
- [OrgMemBench](https://github.com/JackCGardner/OrgMemBench#leaderboard) 公开四个系统，[RedPlanetHQ 的 Core](https://github.com/RedPlanetHQ/core-benchmark#-leaderboard) 四个，[RAMR](https://huggingface.co/spaces/Danchi17/agent-memory-integrity-leaderboard/blob/main/leaderboard.json) 三个。[LongMemEval-V2](https://github.com/xiaowu0162/xiaowu0162.github.io/blob/master/longmemeval-v2/static/data/leaderboard.json) 为三个提交、四个参考项目、两个基线。
- [MemPABench](https://github.com/mempabench/mempabench#results) 评测四种系统方案，四个底模和多次复测不应扩成独立项目。[Memstate](https://memstate.ai/docs/leaderboard) 为 Memstate 与 Mem0 两个项目。
- [WizeMe](https://github.com/zrk222/wizeme-benchmarks/blob/main/comparison/latest.md) 接收结果，但只有 WizeMe 一项完成实测。旧版本合并，Mem0、MemGPT、Supermemory 为未跑分占位。[Agent Infrastructure Landscape](https://mrpeppersdev.github.io/agent-infrastructure-landscape/benchmarks) 的 33 项报分尚无独立复测。
- [AML](https://github.com/AML-memory/agent-memory-leaderboard) 第二期已截止，未见新一期收榜公告。榜单展示和论文开放复现不等于持续接受投稿。
- [Microsoft STATE-Bench 智能体学习赛道](https://microsoft.github.io/STATE-Bench/leaderboard/?track=agent-learning) 可通过[正式议题](https://github.com/microsoft/STATE-Bench/blob/main/docs/SUBMIT.md)提交。[已发布表](https://microsoft.github.io/STATE-Bench/leaderboard/leaderboard.js?v=20260803)有四行，两行为无记忆对照，另两行均属 Foundry Memory，合为一个记忆项目。主赛道模型行不计。
