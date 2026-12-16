# 第 14 轮公开记忆评测和投稿记录

核查日期为 2026 年 12 月 16 日。没有新增的主办方确认排名。下列数据全部来自公开开发集。这份证据单独放在验证分支，产品代码在 [#17](https://github.com/Afloat16/AI-Memory-Book/pull/17) 的 [b3f428c2](https://github.com/Afloat16/AI-Memory-Book/commit/b3f428c272133e655b2d2eeffea62be9895f2e29)。

## 可获公开名次的入口

按至少六个有实测成绩的独立项目筛选。合并同项目版本、参数、客户端和模型配置。排除通用基线、Oracle、未运行的占位与未验证自报。已正式实测的零分可计入。主办方自己的独立产品另行标记。不同榜单、不同赛道不相加。[上一轮逐榜依据](../round13-20261216/STATUS.zh-CN.md)记录了原有六个入口、各项对照组、开放条件及待办。下面补充两处入口和本轮变化，未把所有公开榜都视作开放接收。

| 入口 | 计数与收录依据 | 进度 |
| --- | --- | --- |
| [MemoryStackBench](https://aetna000.github.io/MemoryStackBench/leaderboard/) | [在线 JSON](https://aetna000.github.io/MemoryStackBench/leaderboard/leaderboard.json) 与[仓库快照](https://github.com/aetna000/MemoryStackBench/blob/e5abeb0c169fde2fbd8501ffa253310e52a09918/site/leaderboard/leaderboard.json)一致，21 行有分。TencentDB 三行合一，AutoGen + Mem0 并入 Mem0，得 18 个项目。再把 Zep 和 Graphiti 同组，保守为 17 个，含作者的 atmem。toy 不在表内。已有 [Tree Ring 外部参与先例](https://github.com/aetna000/MemoryStackBench/pull/1)，没有自动收录承诺。 | [真实存储适配器及六份原始记录](memorystackbench/)已备好。每轮 33/33，场景 5/5，独立审计 18/18。线上 13 个配置也已通过 33 项。尚未投出。 |
| [AMA-Bench](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard) | [智能体表](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/data/agent.jsonl) 18 行均已验证。扣除 Qwen3-Embedding-4B 与 Long context 两个对照，余 16 种独立方法，含作者的 AMA-agent。单独的模型表不计。 | [全量检索诊断](ama/)覆盖 208 条轨迹、2,496 题。2,453 题返回文本，43 题为空。15,117 段来源逐字匹配。没有证据位置金标，不能换算成召回率。[正式规则](https://huggingface.co/spaces/AMA-bench/AMA-bench-Leaderboard/blob/da059ea46daf673df766510c121a075e9e97ba01/app.py)需完整答案和逐题自评，每周可交一次，再由官方判分。尚无问答与评判输出，未上传。 |
| [ADEBench](https://adebench.dev/) | 18 个计分行合并为 16 个项目，含主办方 ADE Brain。 | [#8](https://github.com/adecubed/adebench/pull/8) 已合入，公开榜没有本项目行。升级版 quick 为 50.2/55。加入当前表后由[原版排序程序本地模拟](ade/)与 51.9 分的 Dakera 同列第一组。public2 为 53.3/55，不计名次。[弃用实验](ade/rejected-date-filter/)仅靠省略 11 次未注明日期的证据得到 51.9，七组反例中五组丢失有用信息。该策略未进入产品和投稿材料。 |
| [Bench’d](https://benchd.ai/leaderboard) | 全平台 13 个有分行，去掉无记忆基线、合并 Mem0，余 11 个项目。未将 46 项 Listed 计入。单个分榜未过门槛。 | [两后端各 36 项测试及复核脚本](benchd/)。公开任务 20/20、15/15、21/25，六份本地清单通过 CLI 验签。此前原样提交收到 HTTP 400，无总分及接收回执。[主办方允许通过 harness PR 申请复跑](https://benchd.ai/methodology)。本轮备好可选适配器，未重复发送原始清单。 |

## 已投稿及专项进度

- [PrecisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22)、[Hindsight AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112)、[MemOS #129](https://github.com/Markgatcha/memos/pull/129) 仍开放。没有重复提交。[RonsenbergVI #311](https://github.com/RonsenbergVI/agent-memory-benchmarks/issues/311) 为另一榜单的收录申请，仍待答复。只有 PrecisionMemBench 和 RonsenbergVI 的实测项目数过线。
- [ColdStack #35](https://github.com/coldstack-dev/coldstack/issues/35) 是贡献前议题。官网 A、B 两表去重后仅四个项目。按专项要求保留[四系统预览](https://github.com/Afloat16/coldstack/tree/preview/ai-memory-book-arena-20261215)和[同树单次 DCO 签署版](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb)。[新表](https://github.com/Afloat16/coldstack/blob/7a617ee7dfae717e95e8b40e458a11c9976996fb/benchmarks/memory-arena/results/LEADERBOARD.md)同机实跑两个系统和两个基线，优先于单系统补丁。本项目公开部分 30/30、压缩后 500/500，不含封存的 60%。没有上游 PR 回执。
- ATM-Bench 目前只有文本检索诊断，缺少主榜 QS。MTEB 的 LMEB 仅完成两个任务，发布条件仍未满足。二者详见[原记录](../round13-20261216/STATUS.zh-CN.md)。未将关闭、无公开排名、未实测的候选计入。当前未使用付费推理。
- 主干 [d9e7fc61](https://github.com/Afloat16/AI-Memory-Book/commit/d9e7fc611f7f178935aab23baa87c9dd0508cb58) 已含 #14、#15、#16。#17 尚待合入。新增 [PreferenceLedger](../../../docs/preference-ledger.md) 按主体单独建库，支持精确更新、按键删除、逐条来源和操作记录校验。关闭后丢弃，记录链只覆盖操作元数据，调用方负责身份验证。

## 投稿复核和恢复

[四项清单](submissions.json)保存目标地址、基准提交、标题和正文。前两个使用已有分支，后两个附有独立的 [MemoryStackBench 补丁](memorystackbench/adapter.patch)和 [Bench’d 补丁](benchd/adapter.patch)。两份补丁均已在上游固定版本的干净工作树验证。跨仓库创建 PR 返回 403，未取得新的投稿编号。这里的清单不代表已投稿。

从本目录运行以下离线检查。默认只读，不访问 GitHub。

```bash
python -B submit.py
python -B -m unittest -v test_submit
```

[提交工具](submit.py)仅供维护者在恢复授权后使用。先核对目标、正文和最新规则。使用已登录 Afloat16 的 GitHub CLI 及已配置提交身份的 Git。需要实际投稿时显式指定目标，例如 `python -B submit.py --submit coldstack ade` 或 `python -B submit.py --submit memorystackbench benchd`。命令会公开创建 PR，后两项按需创建或复用个人 fork，另建分支并推送补丁。不会自动合入、改写已有提交或发送评论。

工具在写入前核对账号、上游版本、目标分支和历史 PR。仅将已合入的 ADEBench #8 视为已知前序。上游变化、潜在重复或校验不符时停止并保留已有进度。提交阶段未在已登录环境完成，离线测试模拟了远端交互。恢复前先核对已有回执，避免重复投稿。
