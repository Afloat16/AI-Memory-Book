# 第 15 轮 · 0.14.0.dev1 实测与投稿核验

核对日期为 2026 年 12 月 16 日。新增 [GiulioDER #124](https://github.com/GiulioDER/agent-memory-bench/pull/124) 和 [ATM-Bench #18](https://github.com/atmbench/atmbench.github.io/issues/18) 两份回执，另更新四份既有投稿。**尚无主办方确认的第一名。** [逐榜清单](BOARDS.zh-CN.md)说明项目去重、参赛入口和未收录原因。[上轮记录](https://github.com/Afloat16/AI-Memory-Book/tree/4eff77e260c0fed4844bb1c803462ca582da9dd0/benchmarks/reports/round14-20261216)保留历史成绩、旧提交和实验限制。

## 参赛版本

主干 [696fb46c](https://github.com/Afloat16/AI-Memory-Book/commit/696fb46c4193fa3cb7ff124e29385f93a4393588) 已合入 #14 至 #17。[产品 PR #18](https://github.com/Afloat16/AI-Memory-Book/pull/18) 增加可选的整条消息检索、主题召回、来源目录、顺序笔记、标题路由和按版本删除。[使用方法](../../../docs/development-014.md)列出功能边界。

四项原投稿已固定到 [23cc46f5](https://github.com/Afloat16/AI-Memory-Book/commit/23cc46f55faa228ea8d5fca94ec7df01918e599e)。之后的 [03bb4956](https://github.com/Afloat16/AI-Memory-Book/commit/03bb4956dc22c6a66f670a52ae63bb62aee429ee) 只修复了基准输入下载和 Python 3.10 测试，产品源码完全相同。运行时默认配置和正式发行安装器保持不变。[投稿快照](submissions.json)记录当时的头提交和基准版本。以下为公开集自测或接入验证，可能受公开样例调试影响。

| 原始入口 | 复核的参赛提交 | 本轮结论 |
| --- | --- | --- |
| [MemoryStackBench #2](https://github.com/aetna000/MemoryStackBench/pull/2) | [42b4f94d](https://github.com/Afloat16/MemoryStackBench/commit/42b4f94df5db19178d660cee4ee8157b2aa27c43) | [复现](memorystackbench/) · 双后端各三轮均为安全检查 33/33、场景 5/5、审计 18/18，两个后端各通过 50 项测试。改用按版本删除，避免旧 ID 删除替换值。 |
| [Bench’d #7](https://github.com/benchdai/harness/pull/7) | [920b6df3](https://github.com/Afloat16/harness/commit/920b6df3d0c7e911f6f17e27d24b2e5e94cfdab8) | [复现](benchd/) · 可靠性 21/25 → 25/25，检索 20/20、规模 15/15。规模为 5 题各测 3 种规模。未启用裁判，无总分。 |
| [ADEBench #9](https://github.com/adecubed/adebench/pull/9) | [75e2c338](https://github.com/Afloat16/adebench/commit/75e2c3387c0bedf9f9fc4964e39d08495921e6d2) | [复现](ade/) · Quick 50.2 → 51.9，Public2 53.3 → 53.3，满分均为 55。只改变 Quick 的日期展示检查，问答仍为 7/8 与 24/24。 |
| [PrecisionMemBench #22](https://github.com/tenurehq/precisionMemBench/pull/22) | [79788226](https://github.com/Afloat16/precisionMemBench/commit/7978822648a3074883db9d306a36d086603acbe0) | [复现](precision/) · 严格单轮 23/77 → 52/77，固定 43 例平均精确率 45.33% → 85.95%，召回率 94.68% → 86.71%。会话断言 0/12 → 2–3/12，异步写入导致复跑顺序有差异。主办方运行正式评测。 |
| [GiulioDER #124](https://github.com/GiulioDER/agent-memory-bench/pull/124) | [d4e6181d](https://github.com/Afloat16/agent-memory-bench/commit/d4e6181d606d1f9fb24a266d6aa89c307e83e4a4) | [复现](giulioder/) · 新投已发布的 v0.13.0，按规则排除开发构建。196 份会话和 2,283 条消息核对一致，7 个 MCP 工具和 94 项上游测试通过。未跑正式问答。 |
| [ColdStack #36](https://github.com/coldstack-dev/coldstack/pull/36) | [7a617ee7](https://github.com/Afloat16/coldstack/commit/7a617ee7dfae717e95e8b40e458a11c9976996fb) | [复现](coldstack/) · 保留已签署四系统表。开发版单系统 17 个非计时指标与原表一致。公开事实 30/30、压缩后 500/500。四系统新跑未完成，未混用计时。 |
| [Hindsight AMB #112](https://github.com/hindsightai/agent-memory-benchmark/pull/112) | [513f5b98](https://github.com/Afloat16/agent-memory-benchmark/commit/513f5b98e8aaf215bb9f524bb23b8a31da59ee0e) | [复现](amb/) · 本次仅开发验证。中性文件名下 776 题字符 Recall@5 为 86.7252% → 87.3474%，5 升、771 平、0 降。未覆盖原文件名榜或更新原成绩。 |
| [MemOS #129](https://github.com/Markgatcha/memos/pull/129) | [cf9b35ac](https://github.com/Afloat16/memos/commit/cf9b35ac24189c5580caf596225e25aa8105b355) | [复现](session/) · 完整 500 题双臂复跑，词干去重使 Hit@1 从 448 降至 447，Hit@20 均为 498。保留原版。 |

[ATM-Bench 检索复跑](atm/)采用相同的 11,034 条公开输入。与上轮日期排序相比，Main 的平均 Recall@10 由 74.60% 提升到 75.67%，Hard 由 23.58% 提升到 27.03%。[同一份分项投稿](https://github.com/atmbench/atmbench.github.io/issues/18)已包含两组检索结果，未生成答案或计算 QS。基准的默认名次按 QS 决定，切换列可查看检索排序。

## 安装及版本复核

从产品提交 03bb4956 的干净源码分别构建纯 Python 和原生 wheel，在两个隔离的 CPython 3.12.16 环境内离线安装。另从校验过每份 Git 文件内容的源码重复一次。四次均通过[安装验证](check_install.py)，覆盖六个模块的导入、中文检索、两个项目的同名会话、只返回用户的整条消息、主题模式和删除后的项目隔离。没有修改用户现有数据库或发布安装包。

可从本验证分支根目录执行以下命令。需要 Python 3.12、SQLite FTS5、setuptools、wheel 与 GCC。构建目录、临时数据库和虚拟环境均位于新建临时目录。

```sh
set -eu
report="$PWD/benchmarks/reports/round15-20261216"
work=$(mktemp -d)
for backend in python native; do
  flag=0
  if [ "$backend" = native ]; then flag=1; fi
  root="$work/$backend"
  mkdir -p "$root/source"
  git archive 03bb4956dc22c6a66f670a52ae63bb62aee429ee src pyproject.toml setup.py README.md LICENSE | tar -xf - -C "$root/source"
  (cd "$root/source" && CC=gcc MEMORY_BOOK_BUILD_NATIVE="$flag" python -B setup.py bdist_wheel)
  python -m venv "$root/venv"
  "$root/venv/bin/python" -m pip install --no-index --no-deps "$root"/source/dist/*.whl
  "$root/venv/bin/python" -IB "$report/check_install.py" "$backend"
done
```

[版本复核脚本](check_revisions.py)只读本地 Git 仓库。运行前需要在六个仓库中备齐清单里的对象，ColdStack 还需包含预览提交。本项目的提交与验证分支应包含相同的 src 树。实测通过六项核对，替换来源树、投稿树或发行包摘要以及复制同一条投稿地址均触发拒绝。此脚本查验历史对象，后续主办方状态以原始链接为准。

```sh
python -B "$report/check_revisions.py" MemoryStackBench=../MemoryStackBench harness=../harness adebench=../adebench precisionMemBench=../precisionMemBench coldstack=../coldstack agent-memory-bench=../agent-memory-bench
```

## 复核边界

- ADEBench [#8](https://github.com/adecubed/adebench/pull/8) 已合入。新成绩与公开 Quick 最高值相同，Public2 只展示。新实现保留来源日期，缺失日期仍标明未知。主题筛选减少了展示的无关记录，Quick 有日期的片段始终为 16 次。必要上下文也有可能被误滤。与[上轮仅按日期筛选的弃用实验](https://github.com/Afloat16/AI-Memory-Book/tree/4eff77e260c0fed4844bb1c803462ca582da9dd0/benchmarks/reports/round14-20261216/ade/rejected-date-filter)分开统计。
- Bench’d 的 12 份本地清单通过原 CLI 验证，另一验签路径有差异。上轮原始清单提交返回 HTTP 400，未再次投递。#7 申请符合规则的免费独立复跑。
- ColdStack [四系统预览](https://github.com/Afloat16/coldstack/tree/preview/ai-memory-book-arena-20261215) 与带 DCO 的 #36 使用相同 Git 树，含两个记忆项目和两个基线。本地单系统成绩不包含封存题。
- [AMB 输入检查](amb/cache-checks.json)用固定镜像恢复了无法下载的测试数据，验证了 718 份文件及既有文档、问题摘要。旧评测流程仍运行原评分器，与新增开发实验分开记录。

## 自动检查和仍需主办方处理的部分

产品提交 03bb4956 的 [6 组工作流、23 个任务](ci.json) 全部通过。Python 3.10、3.12、3.13、3.14、3.15 各发现 2,114 个测试，分别跳过 251、241、242、242、242 个。三种分段方式各比较了 1,986 个 LoCoMo 和 500 个 LongMemEval 输入，共 7,458 次载荷一致性核对，未把重复分段计作独立题目。这些检查不评定答案正确率。

截至本轮复核，[GiulioDER 工作流](https://github.com/GiulioDER/agent-memory-bench/actions/runs/49775361390)、[ColdStack 工作流](https://github.com/coldstack-dev/coldstack/actions/runs/49757338730)和 [MemOS 工作流](https://github.com/Markgatcha/memos/actions/runs/48764435104)尚待上游允许执行。ADEBench [上游测试](https://github.com/adecubed/adebench/actions/runs/49773521978)通过。未自行合并或发催审消息。
