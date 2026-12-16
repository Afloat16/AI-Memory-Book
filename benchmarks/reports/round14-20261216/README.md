# 第 14 轮公开记忆评测和投稿记录

核查日期为 2026 年 12 月 16 日。四份新 PR 已取得公开回执，均待主办方处理。没有新增的主办方确认排名。下列数据全部来自公开开发集。这份证据单独放在验证分支，产品代码在 [#17](https://github.com/Afloat16/AI-Memory-Book/pull/17) 的 [b3f428c2](https://github.com/Afloat16/AI-Memory-Book/commit/b3f428c272133e655b2d2eeffea62be9895f2e29)。

## 可获公开名次的入口

按至少六个有实测成绩的独立项目筛选。合并同项目版本、参数、客户端和模型配置。排除通用基线、Oracle、未运行的占位与未验证自报。已正式实测的零分可计入。主办方自己的独立产品另行标记。不同榜单、不同赛道不相加。[上一轮逐榜依据](../round13-20261216/STATUS.zh-CN.md)记录了原有六个入口、各项对照组、开放条件及待办。下面补充两处入口和本轮变化，未把所有公开榜都视作开放接收。

| 入口 | 计数与收录依据 | 进度 |
| --- | --- | --- |
| [MemoryStackBench](https://aetna000.github.io/MemoryStackBench/leaderboard/) | [在线 JSON](https://aetna000.github.io/MemoryStackBench/leaderboard/leaderboard.json) 与[仓库快照](https://github.com/aetna000/MemoryStackBench/blob/e5abeb0c169fde2fbd8501ffa253310e52a09918/site/leaderboard/leaderboard.json)一致，21 行有分。TencentDB 三行合一，AutoGen + Mem0 并入 Mem0，得 18 个项目。再把 Zep 和 Graphiti 同组，保守为 17 个，含作者的 atmem。toy 不在表内。已有 [Tree Ring 外部参与先例](https://github.com/aetna000/MemoryStackBench/pull/1)，没有自动收录承诺。 | [真实存储适配器及六份原始记录](memorystackbench/)已备好。每轮 33/33，场景 5/5，独立审计 18/18。线上 13 个配置也已通过 33 项。已投 [#2](https://github.com/aetna000/MemoryStackBench/pull/2)。 |
| [AMA-Bench](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard) | [智能体表](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/data/agent.jsonl) 18 行均已验证。扣除 Qwen3-Embedding-4B 与 Long context 两个对照，余 16 种独立方法，含作者的 AMA-agent。单独的模型表不计。 | [全量检索诊断](ama/)覆盖 208 条轨迹、2,496 题。2,453 题返回文本，43 题为空。15,117 段来源逐字匹配。没有证据位置金标，不能换算成召回率。[正式规则](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/app.py)需完整答案和逐题自评，每周可交一次，再由官方判分。尚无问答与评判输出，未上传。 |
| [ADEBench](https://adebench.dev/) | 18 个计分行合并为 16 个项目，含主办方 ADE Brain。 | [#8](https://github.com/adecubed/adebench/pull/8) 已合入，公开榜没有本项目行。[升级版 #9](https://github.com/adecubed/adebench/pull/9) 的 [上游测试](https://github.com/adecubed/adebench/actions/runs/49757573974)通过。quick 为 50.2/55。加入当前表后由[原版排序程序本地模拟](ade/)与 51.9 分的 Dakera 同列第一组。public2 为 53.3/55，不计名次。[弃用实验](ade/rejected-date-filter/)仅靠省略 11 次未注明日期的证据得到 51.9，七组反例中五组丢失有用信息。该策略未进入产品和投稿材料。 |
| [Bench’d](https://benchd.ai/leaderboard) | 全平台 13 个有分行，去掉无记忆基线、合并 Mem0，余 11 个项目。未将 46 项 Listed 计入。单个分榜未过门槛。 | [两后端各 36 项测试及复核脚本](benchd/)。公开任务 20/20、15/15、21/25，六份本地清单通过 CLI 验签。此前原样提交收到 HTTP 400，无总分及接收回执。[主办方允许通过 harness PR 申请复跑](https://benchd.ai/methodology)。已通过 [#7](https://github.com/benchdai/harness/pull/7) 提交适配器并申请免费独立复跑，未重复发送原始清单。 |

## 已投稿及专项进度

- [PrecisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22)、[Hindsight AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112)、[MemOS #129](https://github.com/Markgatcha/memos/pull/129) 仍开放。没有重复提交。[RonsenbergVI #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) 为另一榜单的收录申请，仍待答复。只有 PrecisionMemBench 和 RonsenbergVI 的实测项目数过线。
- [ColdStack #35](https://github.com/coldstack-dev/coldstack/issues/35) 是贡献前议题。官网 A、B 两表去重后仅四个项目。按专项要求保留[四系统预览](https://github.com/Afloat16/coldstack/tree/preview/ai-memory-book-arena-20261215)和[同树单次 DCO 签署版](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb)。[新表](https://github.com/Afloat16/coldstack/blob/7a617ee7dfae717e95e8b40e458a11c9976996fb/benchmarks/memory-arena/results/LEADERBOARD.md)同机实跑两个系统和两个基线，优先于单系统补丁。本项目公开部分 30/30、压缩后 500/500，不含封存的 60%。已投 [#36](https://github.com/coldstack-dev/coldstack/pull/36)，[上游 CI](https://github.com/coldstack-dev/coldstack/actions/runs/49757338730) 等维护者批准运行。
- ATM-Bench 目前只有文本检索诊断，缺少主榜 QS。MTEB 的 LMEB 仅完成两个任务，发布条件仍未满足。二者详见[原记录](../round13-20261216/STATUS.zh-CN.md)。未将关闭、无公开排名、未实测的候选计入。当前未使用付费推理。
- 主干 [d9e7fc61](https://github.com/Afloat16/AI-Memory-Book/commit/d9e7fc611f7f178935aab23baa87c9dd0508cb58) 已含 #14、#15、#16。#17 的五组 CI 均已通过，尚待合入。新增 [PreferenceLedger](../../../docs/preference-ledger.md) 按主体单独建库，支持精确更新、按键删除、逐条来源和操作记录校验。关闭后丢弃，记录链只覆盖操作元数据，调用方负责身份验证。

## 四份投稿回执

[提交时的公开元数据](submissions.json)保存上游地址、PR 编号、提交时间、分支、基准版本、提交哈希、标题和正文。已逐项核实为 Afloat16 创建的开放 PR，均非草稿。历史状态以对应 PR 为准。如需修订，请先核查原 PR，避免重复创建。

| 上游回执 | 分支提交 | 变更文件数 | 项目范围 |
| --- | --- | ---: | --- |
| [ColdStack #36](https://github.com/coldstack-dev/coldstack/pull/36) | [7a617ee7](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb) | 5 | 四系统联跑与 DCO，关联 #35 |
| [ADEBench #9](https://github.com/adecubed/adebench/pull/9) | [72e184f0](https://github.com/Afloat16/adebench/commit/72e184f0a5dade4549d17254aac91077b2784212) | 29 | 更新 #8 同一适配器及公开报告 |
| [MemoryStackBench #2](https://github.com/aetna000/MemoryStackBench/pull/2) | [e308e992](https://github.com/Afloat16/MemoryStackBench/commit/e308e9927e1f80607bca9694c2ffbde34a54fef5) | 6 | 可选本地存储适配器、清单、文档和测试 |
| [Bench’d #7](https://github.com/benchdai/harness/pull/7) | [65371188](https://github.com/Afloat16/harness/commit/65371188123d04fd06ec62040730a8a997485f75) | 4 | 可选本地适配器、注册、文档和测试，申请免费独立复跑 |

此前遇到的 GitHub 跨仓库写入限制已通过已登录的 GitHub 会话解决。先前的[准备快照](https://github.com/Afloat16/AI-Memory-Book/tree/df7458a81ab8476944eebddefa67e2c09c4038f8/benchmarks/reports/round14-20261216)早于正式提交，保留原始评测依据。两份补丁在固定上游版本应用得到的 Git 树与实际提交完全相同。签署版和四系统预览版的树均为 `c3a95b988398b9358698d0de17f78e8588b4e22a`，且签署行与作者相符。各 PR 的创建时间按 GitHub 的 UTC 格式保存。

本目录的脚本已改为只读核验，无法新建投稿。默认离线验证四份记录、唯一性及两份补丁的哈希。可选的 `python -B submit.py --live` 只读访问 GitHub 公开接口，检查当前状态与分支。如上游新增提交，需先检查修订内容再解释差异。

```bash
python -B submit.py
python -B -m unittest -v test_submit
```
