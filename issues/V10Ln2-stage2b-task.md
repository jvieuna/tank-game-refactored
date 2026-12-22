# V10Ln2-stage2b · 补 mixed_bc 进天梯并重算克制环

- **任务号**：V10Ln2-stage2b
- **执行者**：dev-coder-x
- **优先级**：中
- **服务器**：纯 CPU（`CUDA_VISIBLE_DEVICES=""`），torch 4 线程
- **预计耗时**：94 对 × 20 场，约 6 分钟（单对中位 3.56s）

## 背景

`V10Ln4-B单` 已完成：94 过线模型两两互打 4371 对，发现 1 个 65 人强连通大环，全能模型假设否证。但**Ln1 综合蒸馏产物 `mixed_bc.onnx`（sha `68af967ebcca`）当时没进过线清单**——阿哲 2026-12-22 指出遗漏，要求补赛补分析。

**已确认**：`ab3f_distill_bc`（`69597231b61e`）**已在** stage2，不用补。本卡只补 `mixed_bc`。

## 目标

把 mixed_bc 加入 stage2 的 94 人矩阵，变成 95 人，重算克制环，看 mixed_bc 在环里的位置（生态位占据度 / 强弱 / 是否改变环结构）。

## 环境预检（派卡人实测，直接采信）

- mixed_bc 文件：`~/tankgo/v10ln1/models/mixed_bc.onnx`，sha256 前12 = `68af967ebcca`，1,103,676 bytes，grid_v3/opset17
- 现有 stage2：94 模型，`~/tankgo/ladder/qualified.tsv`（94 行），结果 `~/tankgo/ladder/out_stage2/all.jsonl`（4371 行）+ 逐对 json
- 现有分析：`work/v10ln2_stage2/克制环分析.md`（判据：支配边=Wilson下界>0.5，环=长度≥3 SCC，开跑前锁定）
- 服务器 load 3.51（空闲），复用 `~/tankgo/ladder/ladder_full.py` 的 `run_pair` 单对逻辑（可直接 import 或照抄，**不改原脚本**）
- 口径必须与 stage2 一致：`mirrored_bo2=False, swap_sides=False`，seed 0，max_ticks 120，每对 20 场

## 步骤

### 1. 补赛：mixed_bc vs 现有 94 个模型
- 读 `qualified.tsv` 拿 94 个模型名+路径
- 对 mixed_bc 和每个模型各打 **20 场**（共 94 对，种子 0，max_ticks 120，修正口径）
- 复用 `ladder_full.py` 的 `run_pair`（或等价逻辑），确保口径与 stage2 逐字节一致（否则不能合并）
- 结果写 `~/tankgo/ladder/out_stage2b/`，每对 json + `all.jsonl`（字段与 stage2 一致：a/b/sha12/wins_a/wins_b/draws/n/wr_a/wilson_lo/wilson_hi/...）
- **不要重跑已有 4371 对**——stage2 的结果直接复用

### 2. 核对合并口径
- mixed_bc 的 sha12 必须是 `68af967ebcca`（不匹配 ABORT）
- 补赛每对 n=20、seed 0、max_ticks 120，与 stage2 一致
- 若口径不一致，**不许合并**，报告出来

### 3. 重算克制环（95 人）
- 合并 stage2 的 4371 对 + 补赛的 94 对 = 4465 对，建 95 人支配图
- 用 stage2 写死的同一判据（支配边 Wilson 下界>0.5；环=长度≥3 SCC；全能=out-degree=N-1=94 且占全部环）
- 出更新版 `work/v10ln2_stage2/克制环分析-补mixed.md`：
  - 环结构是否变化（SCC 数、最大环长、三元环数）
  - **mixed_bc 的位置**：克几个 / 被克几个 / Copeland / 环内占据度 / 在哪个 SCC
  - 与 ab3f_distill_bc 对比（两个蒸馏克制手谁在环里更强）
  - 全能假设是否仍否证
  - stage1↔stage2 Copeland ρ 是否变化（mixed_bc 的 stage1 成绩：本地 teacher_faithful 78%→96%，但那是本地尺子，只作背景不换算）

### 4. 交付
- 写 `~/tankgo/server-agent/outbox/2026-12-22-V10Ln2-stage2b-done.md`
- 本机副本 `work/v10ln2_stage2/2026-12-22-V10Ln2-stage2b-done.md`

## 硬约束

1. 纯 CPU（`CUDA_VISIBLE_DEVICES=""`），不碰 GPU。
2. 不重跑已有 4371 对，只补 94 对。
3. 口径与 stage2 逐字节一致（seed 0 / max_ticks 120 / 20 场 / 修正口径），否则不合并。
4. 不改 `ladder_full.py` 原脚本；新脚本放自己工作目录。
5. 不碰线上账号 / 714a/714b/714 / collector 写操作。
6. 判据写死，不许事后调（用 stage2 `克制环分析.md` §0 的判据）。
7. 负结果也算结论：mixed_bc 若在环里弱/被排除，如实报。
8. 数字带出处（哪对 json + n + Wilson CI）。

## 交接摘要

```
1. 补赛完成: __ / 94 对，sha12 核对 __
2. 合并后 95 人矩阵: __ 对，支配边 __ 条
3. 环结构: SCC __ 个 / 最大环长 __ / 三元环 __（与94人比变化 __）
4. mixed_bc 位置: 克 __ / 被克 __ / Copeland __ / 环内占据度 __ / SCC __
5. mixed_bc vs ab3f_distill_bc: __
6. 全能假设: 仍否证/成立
7. 产物路径 + sha256
8. 异常/偏离
```
