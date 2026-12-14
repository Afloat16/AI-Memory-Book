# 下一轮质量优化的只读发现

**状态：UNIMPLEMENTED。** 这是后续隔离 worktree 的连续性记录，候选尚未实现；本次未运行测试、评测、scorer 或计时，没有新增分数或质量收益。没有修改 Round 9 冻结源码、计划或原始证据。

## 已观察事实

[ADEBench PR #8](https://github.com/adecubed/adebench/pull/8) 的完整恢复批次含 quick、public2 各三次。六份原始 JSON 均已逐份核对 provenance SHA256。quick 每次为 **37.9/55**，public2 每次为 **38.8/55**；每次 updates 均为 1 PASS / 2 FAIL，表现为新旧值一起返回、重复断言形成两份输出。Abstention 在 quick 每次失败 2/4，在 public2 每次失败 10/12：未知主体与已知普通词同时出现时，会返回词面相邻资料。[原始 quick 记录](https://github.com/Afloat16/adebench/blob/3007a22471555872ffdbbf8f755466cee3742f15/examples/ai_memory_book_report/runs/20261214-053549-8d3957.json) 与 [public2 记录](https://github.com/Afloat16/adebench/blob/3007a22471555872ffdbbf8f755466cee3742f15/examples/ai_memory_book_report/runs_public2/20261214-053623-90f18b.json) 保留全部结果。

Write-back 每次失败 2/2：新写入的 assistant 退化回答重新进入召回。**此项未计分；修复它不能据此声称 Core 提分。** 同时，正常会话中确有仅由 assistant 提供的事实，不能默认排除该角色。

## 当前支持与推荐范围

[store.py](../../../src/memory_book/store.py) 已保存原始会话、消息角色和来源坐标，并提供时态排序及有限声明冲突诊断；它没有通用的事实有效性、supersession 或校准置信度契约。[precision_recall.py](../../../src/memory_book/precision_recall.py) 和 [selective_recall.py](../../../src/memory_book/selective_recall.py) 是可选词面选择，不是未知实体识别器。`no_comparable_declaration` 不代表实体不存在；`lexical_coverage` 也不是真实性概率。

建议先做**可选的显式字面身份锚点证据诊断**：调用者提供原始问题中的锚点字符范围，未来便利入口仅考虑明确引号或反引号，不从普通大写词猜实体。只调用一次普通 recall，在经过来源校验的返回正文中核验完整锚点；标题、引用头和 source ID 不算正文证据。Unicode 归一化和边界规则须先冻结，不能用宽泛词干匹配合并不同标识符。

新增 `anchors_observed`、`anchors_not_observed`、`incomplete_visible_evidence`、`not_assessed` 等诊断，限定范围为当前返回片段。保留所有角色、原始 context/results、顺序、分数和来源引用；不新增数据库读取、不改 native 缓存对象。首轮可仅新增独立模块、契约测试和文档，无需数据库迁移。

**拒绝默认角色排除、按未校准阈值清空结果、ADE 名字或题型分支。** 字面出现不证明关系或可回答性，字面缺失也不证明全库不存在；别名、截断和低词面重合均可能形成误拒答。首轮仅诊断，不自动拒答，也不宣称能改善当前未显式标注锚点的 ADE 问题。之后若研究严格模式，应另冻正负样本和误拒答门槛，不能复用公开失败题挑选阈值。

## 独立构造的候选契约例子

以下例子未执行，不是测量结果。

| 情况 | 自行构造的输入 | 应有行为 |
|---|---|---|
| Assistant 独有事实 | assistant 记录“`vireo-61` 巡检周期为 18 天”；要求该锚点 | 观察到身份，完整保留事实 |
| 未知主体 | 只有上述资料，问题要求 `cinder-28` | 标记未观察到；默认输出不变 |
| 标识符前缀碰撞 | 来源只有 `cinder-280`，要求 `cinder-28` | 不误认同一身份 |
| 仅元数据命中 | 标题含锚点，正文只有泛化流程 | 标题不构成正文支持 |
| 两主体无关系证明 | 两页分别提到两个锚点，问题问兼容性 | 身份可观察，兼容性仍未建立 |
| 别名或截断 | 正文用未解析缩写，或锚点位于截断部分 | 不自动拒答；披露判断范围 |
| 写回错误回答 | assistant 错答包含完整问题 | 锚点出现不能解决反馈污染 |
| 默认与隔离契约 | 无锚点、跨项目、重复缓存调用 | 默认载荷保持，项目隔离和缓存不变 |

## 已核验身份

ADE provider 基线提交为 `54b9f8b5e46ddbbaf9710fc5673bf009577af4b8`；公开报告提交为 `3007a22471555872ffdbbf8f755466cee3742f15`。以下仅列已经核验过的 SHA256：两份失败记录与 ADE provenance 一致，核心文件已在 Round 9 hosted 数值审计中核对冻结源码与提交内容。

| 文件 | SHA256 |
|---|---|
| quick 原始记录 `20261214-053549-8d3957.json` | `57c2c6f05e42354273ce8a2011ede16c817d1a33d55ea64d97294badc0790592` |
| public2 原始记录 `20261214-053623-90f18b.json` | `558765324962e9547db59571713140da60b92a933587a071b8d134e476759e23` |
| `src/memory_book/store.py` | `7e8157f651204fcbad01e28fb968d8bb22957b8c578189bb36ce4ac981aba8a1` |
| `src/memory_book/precision_recall.py` | `3a4851fb2f6a2b6f005ca0584966b0299c479f2b62ef62e8f347299d88af2209` |
| `src/memory_book/selective_recall.py` | `a5eeb92fc36121ed1c4a094f645cfe7b048c36917e2563257cfb3bad587332eb` |
