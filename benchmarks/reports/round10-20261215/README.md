# 第 10 轮检索实验 · 2026-12-15

基于 Afloat16/AI-Memory-Book 主干 103bbf3。未调用外部模型。以下数据只用于开发，未获官方排名。

## AML 接口

非空结果共用一次带用户条件的时间戳查询。原生、完整轮次和快速完整轮次均支持显式去重。合成用例中同一用户有四条相同自行车记录及一条铁路记录，另一用户另有一条私有记录。启用去重后三种模式均在前两条中给出自行车和铁路，默认仍可取回原来的五条。另一个用例确认三个时间状态仅触发一次来源时间查询。未测线上延迟或官方问答分数。规则参见 [AML](https://agentmemoryleaderboard.ai/api-guide)。

## LongMemEval-S 历史回放

三份存档的 500 个问题与排序逐条相同，只计 500 个样本。使用固定的 MemOS 评分程序。这里直接重排历史会话列表，未重新索引语料或生成答案。检索函数只读取排名与键的相等关系。相关性标注仅用于评分。此前已看过这些数据，后续仍需独立验证。

| 方法 | 平均证据召回@20 | 全部证据命中@20 | MRR@20 | nDCG@20 |
|---|---:|---:|---:|---:|
| native | 97.9700% | 95.6% | 0.920897 | 0.914784 |
| personal | 98.2667% | 96.6% | 0.931669 | 0.928576 |
| fusion | 98.2600% | 96.6% | 0.933094 | 0.928814 |
| rerank | 98.2667% | 96.6% | 0.933094 | 0.928915 |

直接融合会损失部分证据。实验函数 benchmarks.session_fusion.retrieve 对已有 SessionMemory 做两路检索，在外部会话键去重后保留 personal 首位及原候选集合。前 20 条内以两路倒数排名之和排序，平滑项为 5，未进入融合前 20 的主列表候选按原顺序补回。该方法无法修复 17 道证据不全的问题。

以下截断同一条 20 项以内的输出，单独调用 limit=5 会改变候选和权重。前五平均证据召回 93.02% → 93.37%，前十 95.9367% → 96.1733%。首个命中提前 11 题、推后 6 题、不变 483 题。单会话用户类 MRR 从 0.95357 降至 0.95119。保留为实验入口。详见 [分项数据](summary.json)。

## 复现

从项目根目录运行，要求 Python 3.10+、SQLite FTS5 和 Node 24。输出目录须不存在。脚本在执行评分前校验五个文件的 SHA-256。

```bash
PYTHONPATH=src python -m unittest tests.test_aml tests.test_session_fusion
git clone --filter=blob:none --no-checkout https://github.com/Afloat16/memos.git ../round10-input
src=benchmarks/leaderboard/artifacts/ai-memory-book-longmemeval-s
git -C ../round10-input checkout d3912fd6196e42157b0f36a51a897d841d2c40ed -- "$src"
python -m benchmarks.session_fusion_replay "../round10-input/$src" ../round10-output
```
