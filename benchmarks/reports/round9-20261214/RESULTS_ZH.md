# AI-Memory-Book Round 9：优化、完整实测与投稿进展

日期：2026 年 12 月 14 日（北京时间）。

本轮已完成一次有完整原始证据的性能优化、两阶段独立 CI 验证，以及 ADEBench 新投稿。**目前没有主办方确认的第一名，也没有实现“多榜单第一”。** 新变体保持原有检索质量，降低了受控测试中的分配与保护检查耗时。

## 1. 根据最新测试补上的缺口

上一轮最终 CI 全绿，并不存在新的红色回归。但普通 CI 在缺少可选 AMB 环境时跳过了 7 项 shared-ranking 专项测试；历史 CPU 回放覆盖的是更早的冻结实现。

本轮增加当前原生运行时检查：从固定 AMB revision 准备隔离环境，编译当前项目的实际 native 扩展，强制执行 52 项原上游、7 项 shared-ranking 和 13 项 batched 测试。空集合、缺项、导入错误、重复测试 ID、任何 skip 和非 native 回退都会失败。历史回放仍保留各自的原版本边界。

## 2. 实现的优化

新增独立变体 `ai-memory-book-sections-batched`，保留原有排序、两个片段分配策略和保护规则。它在单次请求中收集原文中完整的词，只对词形归一化工作去重，使用原 SQLite Porter tokenizer 批量处理，然后恢复每一次原始出现及其原文偏移。

受保护的词并未去重，原文片段和决定是否接受新分配的条件没有改变。测试覆盖 Unicode 大小写展开、被片段边界截断的词、重复词和数字、缓存容量与淘汰等边界。

## 3. 同机配对性能实测

[独立计时与回放运行](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49301470784)使用源提交 `3662e8d0f599228cc84806d5a91ad2dd4dcfa5f4`，通过 72 项原生测试、1,440 次计时调用和全部 776 条历史结果回放。

| 条件 | 中位耗时 p50 降幅 | 样本 p95 降幅 |
| --- | ---: | ---: |
| 冷词形归一化字典，6 组 | 31.16%–73.48% | 32.04%–73.33% |
| 暖词形归一化字典，6 组 | 4.58%–14.84% | 9.31%–19.12% |

12 组 p50 和 p95 全部改善，144 个配对轮次的中位数全部改善。每臂每组 60 个样本，p95 取排序后第 57 个样本。

所有异常值均保留。720 个重复配对中有 8 个新实现较慢；唯一组最大值回退为 0.7899%；最慢的重复配对增加 31.1195%，其 CPU 耗时也增加，因此没有将它直接归因于调度噪声。

这里测的是准备好索引后的片段分配与完整保护检查，不能推广为整个产品、入库、网络 API 或模型回答的同等加速。详见 [完整原始数据分析](batched-guard/hosted-analysis.md)。

## 4. 原官方 CLI 的完整自运行结果

[完整官方脚本运行 49304640228](https://github.com/Afloat16/AI-Memory-Book/actions/runs/49304640228)使用源提交 `945a7163d7584654447f8ca8ada486b2775cda2c`，只执行一次，没有付费模型调用。

| 项目 | 实际结果 |
| --- | --- |
| 官方 portable/native 测试 | 65 通过，0 失败、0 错误、0 跳过 |
| 真实 fresh native 入库 | 714 / 714 原始文档 |
| 原 CLI 检索 | 776 / 776 问题 |
| 原文片段、返回位置、评分与完整保护记录 | 全部与冻结参考一致 |
| 实际 SQLite 与 directory 原文检查 | 714 / 714 完整内容通过 |
| 平均 marked-character recall@5 | **86.72520423%** |
| 当前运行平均 retrieval latency | **69.0 ms** |
| 当前运行入库耗时 | **22,907.3 ms** |
| 平均渲染后 context tokens | **3,435.6** |
| 最大 joined 原文 tokens / 渲染后 tokens | **4,096 / 4,172** |

新实现的逐题质量与旧 guarded 版本完全一致。原 CLI 的 accuracy 字段是 `0.8672520422724045`，独立算术均值是 `0.8672520422724044`，仅相差一个浮点 ULP；发布时保留原值。这里的 recall 是标注字符覆盖率，不是生成答案准确率。

69.0 ms 是本次实际观察，不能直接与旧运行的 90.2 ms 计算受控提速比例。受控性能证据来自上一节的同机配对实验。

保留了原上传产物的全部 48 个文件和 47 项 payload 的大小/哈希。完整 SQLite 在 CI 中已逐条只读审计；本地下载产物中保存的是数据库身份和全部内容 receipts，不包含约 972 MB 的原数据库文件，因此后续审阅没有宣称重新读取原数据库。详见 [官方产物](official-batched/hosted-artifact/)、[下载核对记录](official-batched/hosted-artifact-receipt.json)和[独立分析](official-batched/official-analysis.md)。

## 5. 多个评测入口的真实状态

| 入口 | 当前状态 | 仍然缺少什么 |
| --- | --- | --- |
| [AMB / LegalBench-RAG PR #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | 本轮 batched 实际结果已追加到现有投稿；新 head `91eaaeac7491`，原 96 行与 117 份输出全部保留 | 维护者接受、正式发布与名次确认 |
| [ADEBench PR #8](https://github.com/adecubed/adebench/pull/8) | 已提交真实 native adapter 与两套各 3 次 fresh-store 基线 | 维护者批准工作流、接纳和私有评测 |
| [MemOS PR #129](https://github.com/Markgatcha/memos/pull/129) | 投稿仍打开、未合并 | 维护者审阅与正式结果流程 |
| [PrecisionMemBench PR #22](https://github.com/tenurehq/precisionMemBench/pull/22) | 投稿仍打开、未合并 | 维护者验证及运行 |
| [LongMemEval-V2](https://github.com/xiaowu0162/LongMemEval-V2/blob/main/leaderboard/README.md) | 项目已有 adapter；当前尚无合格完整结果包 | 规定的 reader/judge 运行环境、web 与 enterprise 同档完整评测 |
| [AML](https://agentmemoryleaderboard.ai/blog?lang=zh&post=phase2-post-competition-faq-20261203) | 第二期评测已结束；第三期等待正式公告 | 新一期开放，公开可访问的 Add/Search 服务及官方审核 |

ADEBench 的 quick 为 **37.9/55**，public2 为 **38.8/55**，各自三次结果一致。完整恢复批次有 198 个计分检查：129 PASS、69 FAIL、0 ERROR、0 SKIP。每次还有 2/2 失败的未计分 writeback 检查。55 分 Core 覆盖不能冒充完整 100 分或隐藏集成绩；这是社区诊断基准，不能与正式学术榜单的名次等同。

此前磁盘满导致的中断批次单独保留；恢复批次使用相同源码与数据，执行完整六次预定运行，没有从多批次中挑最高分。ADE 源冻结记录中的本地 commit ID 也明确说明为本地审计记录，未冒充当时已公开的预注册提交。

## 6. 距离第一名的实际差距

LegalBench 当前结果仍比同协议的已发布 Hindsight 参考 **87.22407029%** 低 **0.49886606 个百分点**。这轮等价性能优化没有消除质量差距。相对旧 v2 的 17 改善、15 下降、744 持平也全部保留，包括历史 PrivacyQA 子集的小幅下降。

最新 ADE 诊断进一步暴露了更新冲突、未知主体误召回和回答写回污染。现有产品中正常事实也可能来自 assistant，因此默认屏蔽该角色会损害真实召回；仅凭词面覆盖阈值清空结果也缺少校准证据。后续质量候选应先在另建的正负例和未用于设计的评估数据上验证，再冻结并运行完整评测。本轮没有据此宣称尚未实现的提分。具体观察、保留默认行为的理由和未实现候选已记录在 [下一轮质量分析](next-quality-findings.md)。

LongMemEval-V2 要求 `qwen3.5-9b` reader、`gpt-5.2` judge、同档完整 web/enterprise 结果及官方打包验证；其 LAFS 同时使用准确率与记忆查询耗时。当前环境没有 `READER_BASE_URL` 或 `OPENAI_API_KEY` 配置，尚不能完成这条正式提交路线。需要可用 reader 地址或已配置凭据的运行环境；无需把密钥粘贴到聊天。

项目变更见 [PR #13](https://github.com/Afloat16/AI-Memory-Book/pull/13)。主办方接纳、正式排名和所需模型环境属于尚未完成的外部条件，不能用本地通过或创建 PR 替代。
