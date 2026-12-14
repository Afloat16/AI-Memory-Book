# Round7 paired development 独立审计

## 结论

审计通过，两个新 export 均未通过预先冻结的开发晋级门槛。科学决策为 **STOP_BOTH_NEW_EXPORTS_NO_FULL_TRIALS**。64,968 项断言完成；没有发现原始执行、logit 映射、排名、官方评分或 gate 的错误。本审计没有执行任何新的模型推理。

本轮是 **一次 105 题的 paired development execution，包含 control、U8U8、FP32 三种固定模型 export**。三个 export 共用每题新生成的 embedding 和候选几何信息，不能计作三次独立试验。全部 105 题、76 道可评分题、29 道 empty-gold 题及 4,822 条原始消息均保留。这些问题属于历史公开开发数据。本轮没有新的 full-525 trial、未见问题验证或榜单成绩晋升；Round6 失败记录及其原 gate 保持不变。

科学来源固定为提交 **2a1e4716435a14b17bce87f3c7d37483e80cd46c**；plan SHA256 为 **6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7**。唯一开发 executionId 为 **d254fe75-ce1d-44b0-af4e-4e7f33c35163**。

## 官方结果及拒绝原因

下表百分比均使用同一 76 题分母。独立 Python 算术与未经修改的官方 TypeScript scorer 重算一致；官方重算与原评分文件的全部数值、逐题记录、类别指标和默认 latency 字段完全一致。

| Export / 对照 | Hit@10 | Macro evidence recall@10 | All-evidence recall@10 | Gate |
|---|---:|---:|---:|---|
| Round5 历史 development best | 96.052631578947% | 95.394736842105% | 94.736842105263% | 历史参照 |
| Fresh control U8S8 | 96.052631578947% | 95.394736842105% | 94.736842105263% | 新实验对照 |
| U8U8 | 96.052631578947% | 94.736842105263% | 93.421052631579% | 拒绝：两个 @10 主指标退步，无严格增益 |
| FP32 | 96.052631578947% | 95.394736842105% | 94.736842105263% | 拒绝：没有任何 @10 主指标严格增益 |

所有 export 与历史参照的 @5 三个主指标聚合值均为 Hit 93.421052631579%、macro evidence recall 90.789473684211%、all-evidence recall 88.157894736842%。FP32 与 control 的所有逐题 gold 位置均相同，因此全部官方指标及类别结果相同。U8U8 的 @5 聚合相同包含了两道题的相关项顺序变化相互抵消，不能据此认定其逐题 first5 全同。

冻结 gate 要求：@10 三个主指标对 fresh control 和历史 best 均不退步，且对 fresh control 至少一个严格提升；@5 三个主指标对两基线均不退步，容差为 1e-12。两个候选都没有满足全部条件。因此无需使用 tieOrder 决定赢家，也没有后续 full trial 的资格。

## 排名变化究竟涉及什么

### Fresh control 与历史 best 完全复现

105 题的 seven feature fields——positions、lexical、own、context、lexical_ranks、dense_ranks、baseline_count——均与固定历史 features 逐值相同。独立重建的全部 105 条历史排名与 fresh control 排名相同，包含每道 empty-gold 题；@5 和 @10 均没有顺序或成员变化。这里的结论强于“分数相同”，但仅适用于当前这一组观测，不能据此证明所有 CPU 都会复现相同结果。

### FP32 变化全部只涉及无关项

| 比较深度 | 排序改变题数 | 仅顺序改变 | 成员改变 | Gold 成员改变 | Gold 排位改变 |
|---|---:|---:|---:|---:|---:|
| FP32 vs control @5 | 15 | 7 | 8 | 0 | 0 |
| FP32 vs control @10 | 56 | 33 | 23 | 0 | 0 |

@5 改变中，9 题有 gold、6 题 empty-gold；@10 改变中，35 题有 gold、21 题 empty-gold。逐题 gold ID 集合及其排名全部保持相同，所有变化都只涉及不属于该题 gold 的 source ID。完整 changed rows、原排名、新排名、gold 位置映射以及逐题指标差异保存在 audit.json.gz，绝非仅由聚合分数推断。

### U8U8 有明确 loss

U8U8 @10 有 58 题排序改变，其中 29 题只改顺序、29 题改变成员；5 题 gold 排位变化，1 题 gold 成员变化。主指标配对结果为：

- Hit@10：0 wins、0 losses、76 ties。
- Macro evidence recall@10：0 wins、1 loss、75 ties。
- All-evidence recall@10：0 wins、1 loss、75 ties。

唯一主指标 loss 为 **changing_evidence_280**（开发顺序从 0 开始的 index 51，原始全量 index 280）。control 在第 1 和第 10 位返回两条 gold，U8U8 仅保留第 1 位 gold；第 10 位的 de457db7-a0e5-42d0-8c78-0682746a871a:48 被非 gold 项替换。该题 macro recall 从 1 降至 0.5，all-evidence recall 从 1 降至 0；聚合分别下降 0.657894736842 和 1.315789473684 个百分点。

U8U8 @5 有 17 题排序改变，其中 11 题只改顺序、6 题改变成员。Gold 成员没有变化，但：

- implicit_connection_evidence_310 的 gold 从第 2 位升至第 1 位。
- preference_evidence_345 的 gold 从第 1 位降至第 2 位。

这两题的 MRR 差异 +0.5、−0.5 及 nDCG 差异 +0.36907024642854247、−0.36907024642854247 在 @5 聚合中抵消。另两道 @10 gold 排位变化分别是 changing_evidence_268 的一条 gold 从第 8 位到第 9 位，以及 preference_evidence_375 从第 7 位到第 6 位。所有变化及每题损失均已保留，没有选报更好结果。

## 独立核验范围

### 字节、源码和 runtime

审计从工作树及固定 Git 提交逐一重算 76 个 source pins，并核验 plan 本身。当前安装环境的 32 个 core source files、Python executable、native binary 及五个 distribution 的 1,330 个已安装文件均重新计算 SHA256，匹配冻结 fingerprint 与实际运行 receipt。preflight-runtime 和 runtime-files 的 installedFiles 内容相同，实际 runtime fingerprint 与 plan 完全相同。三种 crossencoder 的模型、tokenizer、config，加上 embedding 的模型和 tokenizer，共 11 个实际模型相关文件均按冻结大小和 SHA256 核验。

输入 source-only、evaluation-only、历史 feature freeze、历史 features、历史最佳评分、source manifest、六个原始 category 文件、五个官方文件及 dataset card 均核验固定哈希。模型、输入和源码的完整哈希位于 audit.json.gz；没有修改这些文件。

Recorded actual sessions 均为 CPUExecutionProvider、ORT_SEQUENTIAL、ORT_ENABLE_ALL；crossencoder intra/inter threads 为 2/1，embedding 为 1/1。运行机记录为 Intel Xeon Platinum 8573C，具有 VNNI；numpy 2.4.3、onnxruntime 1.24.3、tokenizers 0.22.2。preflight 在冻结前完成且记录零次模型推理，development 在冻结后开始，scoring 在 development 进程退出后单独运行。三个进程 receipt 均记录 exitCode 0。

这些检查证明记录、固定代码与当前保留文件的一致性。审计没有创建新的模型 session、重跑 embedding、重新生成 logit、重建临时逐题数据库，也没有 syscall trace。因此不将 receipt 审计说成完整的新推理复现。

### 独立 source-only 排名重建

audit.py 的 source_phase 仅接收 source-only questions/sessions、冻结索引和已保存 features，完成全部排名重建后才解析 evaluation-only 数据进行评价。归档阶段对原始评分文件只做不解码的字节拷贝，不参与排名。

源数据形状强制仅允许 question/sessions 与 speaker/text。每题原始会话坐标、空会话 ordinal 映射、source/index/semantic message 数、候选唯一性、最多 80 个候选、输出 min(10,max(0,N−1)) cap 均核验。

每个 baseline/extra 的 own/context 片段都从原始 speaker/text 独立重建，所有 inputSha256 精确匹配。共 4,089 个候选位置；每个 export 378 次 predict 调用、702 个 ONNX batches、8,178 个 logit。三个 export 共 1,134 次 predict、2,106 个 batches、24,534 个已保存 logit。全部 logit 有限且能够精确表示为 float32。每个 export 的 own/context 按原 call 边界重新拼接，与 exportFeatures 完全一致，共享 geometry 字段完全相同。

独立排名实现没有调用项目 select_hybrid：它直接按冻结公式重算 protected prefix 与 tail、使用原始坐标稳定处理 tie，精确复现全部 315 条新排名和 105 条历史排名。之后才将坐标映射为官方 source ID；同时核验 ID 后缀使用跨 session 的 global message ordinal。

### 官方评分与门槛

固定官方 bench-metrics.ts SHA256 为 b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8。审计单独执行该原文件，未改评分公式；并用独立 Python 算术比较 @5/@10 的主指标、micro recall、precision、MRR、nDCG、逐题与各类别结果。复算后的官方对象与原始 score 输出按零数值容差比较；Python 跨语言算术比较容差为 1e-12。

三个 export 对 fresh control 和历史 best 的全部 paired counts、changed rows、wins、losses、全部 gate 条件及最终 summary 均重算一致。empty-gold 29 题保留原始行，但依官方规则不加入 76 题 recall 分母。summary 中 fullEvaluation 和 independentValidation 均为 false。

## 成本与时间边界

| 项目 | 观测值 |
|---|---:|
| completion.json paired duration | 669.153098686 秒 |
| 最后一条 105/105 progress elapsed | 669.140748877 秒 |
| 包括加载和进程开销的 development process wall time | 674.658102 秒 |
| 105 题 source indexing 累计 | 107.710098417 秒 |
| 三 export 共用的 feature collection 累计 | 560.892211283 秒 |
| control predict 观测累计 | 160.408920745 秒 |
| U8U8 predict 观测累计 | 196.133420541 秒 |
| FP32 predict 观测累计 | 202.395790927 秒 |

这些数值对应不同计时范围；最后一次 progress 在文件收尾前记录，因此它与 completion duration 相差约 0.01235 秒。每个 predict 按 control、U8U8、FP32 固定顺序执行，模型共用索引与候选。没有测量可作独立比较的每 export 端到端 latency；官方评分的零 latency 为未测量默认值。

control 和 U8U8 的 ONNX 文件均为 23,200,716 字节，FP32 为 91,011,230 字节，约为 3.9228 倍。更大的模型及另行记录的双 host 合成 probe 数值稳定性没有带来本次冻结开发质量的严格提升。该 probe 的结论仅限两次 host 观测；本报告不从中推断单一硬件因果或其他 benchmark 的效果。

## 交付与复算

- [audit.py](audit.py)：独立审计脚本，仅在本目录写入审计衍生物；不执行模型推理。
- [summary.json](summary.json)：小型可读摘要，保留所有主次指标、门槛、计数、成本及完整报告的原始字节哈希。
- [audit.json.gz](audit.json.gz)：全部 provenance、模型与 runtime 哈希、门槛、指标、paired loss 及逐题 gold 排位比较。
- [official-rescore.json.gz](official-rescore.json.gz)：固定官方 helper 重新计算的 control、U8U8、FP32、historical 全部评分对象。
- [original-observation.zip](original-observation.zip)：原 run、原 scored、process logs 的 13 个文件，原始字节共 531,174 字节，无损归档后 446,852 字节。
- [archive-index.json](archive-index.json)：每个原始文件的大小和 SHA256，以及可复现 ZIP 的规范。
- [ARTIFACTS.json](ARTIFACTS.json) 与 [SHA256SUMS](SHA256SUMS)：本目录完整交付索引。

原始 archive SHA256：**683a0625f0491355db275bf742f30e555c18d6f095aab001d815c9d0763e270d**。文件按名称排序，ZIP timestamp 固定为 1980-01-01、mode 0644、DEFLATE level 9；归档保存的是原始字节，不重排或重序列化 JSON/GZIP。全部成员 CRC、字节大小与 SHA256 已校验。

在原 workspace 数据、模型与 runtime 仍可访问时，可直接运行：

    python -B benchmarks/reports/round7-20261213/portable-model/development-validation/audit.py

默认从脚本所属 repository 和 workspace 定位原始 run/cache/environment；也支持显式 --run、--scored、--execution、--cache、--models、--environment。本目录仅增加审计脚本、报告、索引与归档。原 plan、源码、输入、模型、冻结结果及所有原日志始终未被改写。

完整机器报告的未压缩 JSON 为 554060 字节，SHA256 **3612f8fa21646466deabb3b0a79f4336d3cef4bab916db9b5ca5f275da4716a4**。audit.json.gz 是该原始 JSON 字节的无损 gzip（mtime=0），所有字段均可解压获得；可读摘要不是替代数据。已执行的 audit.py 保持原样，复算会在本目录重生成 audit.json；发布时仅将该输出无损压缩，未改变任何审计结论或字段。
