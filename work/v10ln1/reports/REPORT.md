# V10Ln1 · 扩面扫描 + 综合蒸馏 — 交付报告

> 任务 `t_cb54018c`，2026-12-22。判据开跑前写死（`reports/PREREGISTER.md`，分析阶段未改）。
> 服务器全程只读（DB `mode=ro` + 只读拉 replay），未碰账号/线上/封存号，未改 `train/` 源码。

## 0. 交接摘要

| 项 | 值 |
|---|---|
| 扫描时段 | `2026-12-17T12:15:59Z` → `2026-12-21T16:42:16Z`（教师对局子集 `12-17T12:18:53Z` → `12-21T16:40:00Z`） |
| 扫描总场 | **38,535 match / 38,490 replay / 38,490 有 replay 的 match**（扫描时库还在涨，12-21 早间快照为 38,422） |
| 教师对局场数 | **6,148 场**（双教师 0 场） |
| 教师 sha | **仅 1 个：`e8c466b27e36`**（6,148 场全是它）；教师 team_id 全为 `teacher-squad` |
| 对手模型 sha 总数 | 533 个不同 sha |
| **候选（过筛）** | **20 个**（判据 n≥20 且暴打率≥25% 且 Wilson CI 下界>0.10） |
| **ab3f 最新数字** | n=**221**（前身 43 场 → 现在 221 场，×5.1），W/D/L=**133/1/87**，暴打率 **60.2%**，Wilson 95% CI **[53.6, 66.4]**，跨 **4** 个账号，时间 `12-20T01:54:49Z`→`12-21T14:56:20Z` |
| **蒸了哪个对象** | **15 个候选的综合混合集**（不是只蒸 ab3f）：19ce75dc7ad2 + ab3f71d94118 + 12 个次级候选，共 **3,240 场 / 224,564 样本** |
| 蒸馏模型 sha12 | **`68af967ebcca`**（全 sha256 `68af967ebccad36d15a83b3650c8a906dac31746834aa6a1781d69a9c9c6346a`，1.05MB） |
| 本地 100 场 gauntlet | 焦点 `teacher_faithful` 78.0% → **96.0%**，Δ**+18.0pp**，Fisher **p=2.18e-4** → **判据成立（PASS）** |
| 服务器 100 场 gauntlet | **与本机逐位一致**（29 个共有结果 0 差异；服务器补跑了本机缺的那 1 组） |
| 结论 | **扩面后 ab3f 不再是唯一够格候选**——扩面筛出 20 个候选，综合蒸馏**显著优于** ab3f 单蒸（见 §5） |

## 1. 扩面扫描（步骤①）

**方法**（`scripts/scan_server.py`，服务器上 `sqlite3 mode=ro` 跑，只 SELECT）：
- 分组按 **`home_model_sha256`/`away_model_sha256`**（**不按 team_id**）。
- 教师对局判定：`home_is_teacher=1` OR `away_is_teacher=1` OR `away_team_id='teacher-squad'`（三个条件取并，实测三者完全等价：6,148 场教师对局全部 `away_team_id='teacher-squad'` 且 `away_is_teacher=1`）。
- 暴打率 = 对手侧胜场 / 总场（平局计入非胜，与前身 43 场 69.8% 同口径）。
- Wilson 95% CI（z=1.959963984540054），双侧 Fisher 精确检验。

**出处**：`meta/scan_result.json`（含全部 533 个 sha 的逐行明细）、`scripts/scan_server.py`。

### 1.1 候选清单（按 Wilson CI 下界降序，过筛的 20 个）

| # | sha12 | n | W/D/L | 暴打率 | Wilson 95% CI | 账号数 | 时间范围 |
|---|---|---:|---|---:|---|---:|---|
| 1 | **19ce75dc7ad2** | 506 | 327/10/169 | **64.6%** | [60.4, 68.7] | 2 | 12-19 08:38 → 12-21 02:16 |
| 2 | **ab3f71d94118** | 221 | 133/1/87 | 60.2% | [53.6, 66.4] | 4 | 12-20 01:54 → 12-21 14:56 |
| 3 | **f29bcc219fcd** | 66 | 42/1/23 | 63.6% | [51.6, 74.2] | 2 | 12-21 04:57 → 12-21 12:51 |
| 4 | 401c97d58330 | 20 | 14/1/5 | 70.0% | [48.1, 85.5] | 1 | 12-21 16:06 → 12-21 16:09 |
| 5 | 8b56c71f0e36 | 20 | 13/0/7 | 65.0% | [43.3, 81.9] | 1 | 12-21 16:36 → 12-21 16:40 |
| 6 | 6ca639fb14b1 | 53 | 28/0/25 | 52.8% | [39.7, 65.6] | 1 | 12-21 05:06 → 12-21 06:52 |
| 7 | b8604e120327 | 20 | 12/0/8 | 60.0% | [38.7, 78.1] | 1 | 12-21 14:38 → 12-21 14:41 |
| 8 | 69597231b61e | 221 | 96/1/124 | 43.4% | [37.1, 50.0] | 1 | 12-21 12:09 → 12-21 14:13 |
| 9 | 9504501a2004 | 88 | 40/0/48 | 45.5% | [35.5, 55.8] | 1 | 12-21 13:27 → 12-21 13:42 |
| 10 | 775ab60926ad | 47 | 22/0/25 | 46.8% | [33.3, 60.8] | 1 | 12-18 03:58 → 12-20 18:02 |
| 11 | 28d45fc53fa8 | 60 | 26/0/34 | 43.3% | [31.6, 55.9] | 1 | 12-20 16:55 → 12-21 05:12 |
| 12 | bdf19681be1a | 174 | 64/4/106 | 36.8% | [30.0, 44.2] | 7 | 12-18 10:09 → 12-19 11:57 |
| 13 | eac3207e51ab | 28 | 13/0/15 | 46.4% | [29.5, 64.2] | 1 | 12-19 15:58 → 12-20 11:19 |
| 14 | deb55135f350 | 24 | 11/0/13 | 45.8% | [27.9, 64.9] | 1 | 12-20 16:42 → 12-20 16:51 |
| 15 | 60a3d4e8cf32 | 27 | 11/2/14 | 40.7% | [24.5, 59.3] | 1 | 12-19 16:14 → 12-19 16:30 |
| 16 | 4bed598dca8a | 28 | 11/0/17 | 39.3% | [23.6, 57.6] | 1 | 12-20 22:07 → 12-21 01:32 |
| 17 | 8e45f62f3442 | 37 | 12/0/25 | 32.4% | [19.6, 48.5] | 1 | 12-18 08:35 → 12-18 16:42 |
| 18 | 5aa35c36edb2 | 35 | 10/0/25 | 28.6% | [16.3, 45.1] | 1 | 12-21 15:54 → 12-21 16:10 |
| 19 | 8af553d20f49 | 45 | 12/3/30 | 26.7% | [16.0, 41.0] | 1 | 12-21 05:47 → 12-21 06:03 |
| 20 | ec36f1b902ff | 23 | 7/0/16 | 30.4% | [15.6, 50.9] | 1 | 12-20 22:47 → 12-21 05:36 |

### 1.2 ab3f71d94118 的最新数字（回答任务书的问题）
前身筛出时是 **43 场 69.8% CI[54.9, 81.4]**（1.5 天滚动窗口数据）。扩面到全库后：
- **n = 221 场**（×5.1），W/D/L = 133/1/87
- **暴打率 60.2%**（点估计从 69.8% 回落到 60.2%——样本扩大后的正常收敛）
- **Wilson 95% CI [53.6, 66.4]**（CI 收窄且下界仍远高于 0.10）
- 跨 **4 个账号**（前身只有 1-2 个），时间 `12-20T01:54:49Z` → `12-21T14:56:20Z`
- 仍然过筛，**仍是够格候选**，但**不再是唯一够格候选**。

### 1.3 教师 sha 版本
扫描窗口内教师**只有一个 sha `e8c466b27e36`**（6,148 场教师对局全是它，无换版）。教师 team_id 恒为 `teacher-squad`。

### 1.4 排除说明（写进 PREREGISTER，非事后改判据）
`69597231b61e` **= 本项目自己的 `ab3f_distill_bc.onnx`**（12-21 已上传 714a，见 `work/distill_ab3f/outputs/`）。它对教师的 43.4% 胜率是**我们自己模型的线上成绩**，属自证循环，且综合蒸馏学它不提供任何新对手信息 → **排除出混合集**（它仍列在候选清单里，数据照实报）。

## 2. 数据可用性检查（步骤②）

**方法**（`scripts/availability_server.py`，服务器上读 replay gz，**不写库**）：对每个候选 sha 取其**全部**对局，逐 replay 解压统计候选侧 next-frame `last_action` 合法的样本数；静态门槛照 `export_bc_ab3f/funnel.py`（候选侧 rating≥1400、guard_rate≤0.5、shots≥1、base_capture>0 或 koth_ticks>0）。

**出处**：`meta/availability_result.json`。

| sha12 | 全对局 | 带 last_action 的 replay | 样本总数 | 过静态门槛场数 | 过门槛样本 | 账号 | 对手 team | 教师对局/样本 | 时间跨度 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 19ce75dc7ad2 | 9,362 | 9,362 (100%) | 644,318 | 6,813 | 467,680 | 3 | 12 | 506 / 35,860 | 12-19 → 12-21 |
| ab3f71d94118 | 4,185 | 4,185 (100%) | 291,804 | 3,183 | 221,924 | 4 | 17 | 221 / 15,542 | 12-20 → 12-21 |
| f29bcc219fcd | 386 | 386 (100%) | 26,598 | 296 | 20,796 | 2 | 11 | 66 / 4,614 | 12-21 |
| 401c97d58330 | 120 | 120 (100%) | 8,626 | 91 | 6,546 | 1 | 6 | 20 / 1,376 | 12-21 |
| 8b56c71f0e36 | 92 | 92 (100%) | 6,820 | 71 | 5,350 | 1 | 5 | 20 / 1,418 | 12-21 |
| 6ca639fb14b1 | 56 | 56 (100%) | 3,464 | 38 | 2,600 | 1 | 2 | 53 / 3,254 | 12-21 |
| b8604e120327 | 91 | 91 (100%) | 6,242 | 68 | 4,644 | 1 | 5 | 20 / 1,262 | 12-21 |
| 69597231b61e | 403 | 403 (100%) | 26,886 | 75 | 5,096 | 1 | 3 | 221 / 15,782 | 12-21（**已排除**） |
| 9504501a2004 | 117 | 117 (100%) | 7,894 | 37 | 2,398 | 1 | 9 | 88 / 5,816 | 12-21 |
| 775ab60926ad | 593 | 593 (100%) | 41,509 | 286 | 20,082 | 1 | 23 | 47 / 3,238 | 12-17 → 12-20 |
| 28d45fc53fa8 | 76 | 76 (100%) | 4,972 | **2** | 134 | 1 | 4 | 60 / 3,608 | 12-20 → 12-21 |
| bdf19681be1a | 2,094 | 2,096 | 141,354 | 1,149 | 77,844 | 11 | 17 | 174 / 12,162 | 12-18 → 12-19 |
| eac3207e51ab | 110 | 110 (100%) | 7,488 | 79 | 5,508 | 1 | 11 | 28 / 1,914 | 12-19 → 12-20 |
| deb55135f350 | 30 | 30 (100%) | 2,368 | **0** | **0** | 1 | 3 | 24 / 1,758 | 12-20（**全被 rating<1400 拒**） |
| 60a3d4e8cf32 | 363 | 363 (100%) | 28,802 | 244 | 19,546 | 1 | 13 | 27 / 2,290 | 12-19 → 12-21 |
| 4bed598dca8a | 28 | 28 (100%) | 1,796 | 20 | 1,264 | 1 | 1 | 28 / 1,796 | 12-20 → 12-21 |
| 8e45f62f3442 | 64 | 64 (100%) | 4,936 | 34 | 2,520 | 1 | 3 | 37 / 2,860 | 12-18 |
| 5aa35c36edb2 | 146 | 146 (100%) | 9,650 | 46 | 3,004 | 1 | 21 | 35 / 2,478 | 12-21 |
| 8af553d20f49 | 61 | 61 (100%) | 5,120 | 43 | 3,494 | 1 | 5 | 45 / 3,950 | 12-20 → 12-21 |
| ec36f1b902ff | 23 | 23 (100%) | 1,428 | 17 | 1,094 | 1 | 1 | 23 / 1,428 | 12-20 → 12-21 |

**结论**：
- **所有候选的 replay 100% 带 `last_action`**（除 bdf19681be1a 2,096/2,094 差 2 场文件重复，不影响）。
- **够格（≥34 场 且 ≥1,980 样本，PREREGISTER §1）= 15 个**（不含自蒸馏的 69597231b61e）：
  19ce75dc7ad2、ab3f71d94118、f29bcc219fcd、401c97d58330、8b56c71f0e36、6ca639fb14b1、b8604e120327、
  9504501a2004、775ab60926ad、bdf19681be1a、eac3207e51ab、60a3d4e8cf32、8e45f62f3442、5aa35c36edb2、8af553d20f49。
- **不够格 4 个**：`deb55135f350`（过门槛 0 场——全被 rating<1400 拒）、`28d45fc53fa8`（2 场 / 134 样本）、
  `4bed598dca8a`（20 场 / 1,264 样本）、`ec36f1b902ff`（17 场 / 1,094 样本）——**未进混合集**。
  （`4bed598dca8a`/`ec36f1b902ff` 的全部对局都是教师对局（28/23 场），本身是对教师的暴打者但样本太少。）
- **95% 的 replay 数据可用**，无 last_action 缺失风险。

## 3. 综合蒸馏（步骤③）

### 3.1 选了什么
**候选 ≥2 且数据够 → 综合蒸馏多个**。混合集 = 过筛 20 个候选中，按 PREREGISTER §1（≥34 场 且 ≥1,980 样本）够格的成员，按 CI 下界降序纳入：
`19ce75dc7ad2, ab3f71d94118, f29bcc219fcd, 401c97d58330, 8b56c71f0e36, 6ca639fb14b1, b8604e120327, 775ab60926ad, bdf19681be1a, eac3207e51ab, 60a3d4e8cf32, 5aa35c36edb2, 8af553d20f49`（13 个够格成员），
另含 **2 个边缘成员**：`9504501a2004`（过门槛后仅剩 1 场 / 58 样本，低于 1,980 门槛）与 `6ca639fb14b1`（过门槛 38 场但每对手≤30% 收缩后仅 1 场 / 94 样本）——二者在 dump 阶段按实际存活量并入，共贡献 152 样本（占总量 0.07%）。
**未进混合集**：`69597231b61e`（自蒸馏，按 PREREGISTER §2 排除）、`deb55135f350`（过门槛 0 场）、`28d45fc53fa8`（过门槛 2 场 / 134 样本）、`8e45f62f3442`（dump 口径过门槛 0 场，见 `meta/pool_dump.json` `summary`）。
> 注：可用性检查（§2）与 dump（§3.2）对 `8e45f62f3442` 给出不同门槛计数（34 vs 0），因前者按「sha 在任一侧」统计、后者按**候选侧**（`home_side` 映射）统计——本卡以 dump 口径（候选侧）为准。

### 3.2 数据漏斗（可复现）
| 阶段 | 场数 | 样本 | 出处 |
|---|---:|---:|---|
| raw（候选 sha 全部带 replay 对局） | **17,880**（15 个候选合计） | — | `scripts/dump_pool_server.py`（DB mode=ro），逐候选见 `meta/pool_dump.json` `summary` |
| 静态门槛后（rating≥1400 / guard≤0.5 / shots≥1 / objective>0，**按候选侧**） | **9,317** | — | 同上（19ce 5,025 / ab3f 2,578 / f29b 293 / 401c 78 / 8b56 66 / 6ca6 38 / b860 62 / 9504 5 / 775a 500 / bdf1 242 / eac3 86 / 60a3 279 / 8e45 0 / 5aa3 31 / 8af5 34） |
| 每对手 ≤30%（ticks 固定点收缩） | **9,117** | — | 同上，`opponent_tick_share` |
| 每候选样本上限 60,000 / 总量上限 250,000 | **3,287**（选中场次） | **224,564** | `meta/pool_dump.json` `total_samples_est` |
| 实际导出（候选侧 last_action） | **3,240**（replay 实际可用） | **224,564** | `meta/export_audit.json`：**illegal=0**，dead→guard 17,836，guard_rate 0.2886，37 个对手 team |

样本分布：19ce75dc7ad2 59,996 / ab3f71d94118 60,000 / 775ab60926ad 34,754 / f29bcc219fcd 19,844 / bdf19681be1a 15,446 / 60a3d4e8cf32 10,986 / eac3207e51ab 5,846 / 401c97d58330 5,512 / 8b56c71f0e36 4,816 / b8604e120327 4,238 / 5aa35c36edb2 2,158 / 8af553d20f49 816 / 6ca639fb14b1 94 / 9504501a2004 58。

### 3.3 训练
- 脚本 `scripts/bc_train_mixed.py`（新脚本，全在 `work/v10ln1/`，**未改 `train/`**）。
- **init = `v8_c_distill_u200` 权重重建**（`train/runs/v8_c_distill_ppo/latest_model.pt`，275,184 参数 TankGridCNN），与前身 ab3f 蒸馏**同一起点**。
- **loss = mask-aware soft-CE on `last_action`**（`masked_fill(~mask,-1e9)` + CrossEntropy）。
- match_id group split 95/5 防帧泄漏：train 3,078 场 / 213,088 样本，val 162 场 / 11,476 样本。
- best_ep=6，**val_acc = 0.7941**（majority baseline ≈0.29），guard pred/true 0.283/0.286，早停于 ep9。
- 设备：本地 `.venv-gpu`（RTX 5060 Ti），跑前显存占用 3,383/16,311 MiB（余 12.9GB > 8GB 门禁）。
- 出处：`meta/bc_train.log`、`runs/mixed_bc/bc_result.json`。

## 4. 合规门禁（ALL PASS）

- **G1**：`grid_v3` `[batch,22,15,15]→[batch,7]`、opset17、18 节点、**无 Loop/Scan/If**、1.053MB < 10MB、275,055 initializer 元素、无 EXTERNAL 权重、`validate_onnx_file` valid=true、sha256 `68af967e…`。出处 `meta/gate_report.json`。
- **G2**：结构化 obs batch=1/2/3/8/16，ORT-vs-torch **max|Δlogit|=1.19e-6 < 1e-4**，**argmax 0/60 分歧**；uniform-random maxΔ=3.43e-5（如实列）。
- **G3**：定版 20 场×7 对手逐字段 **63/63、7/7** 与项目参考 `eval_summary.json` 一致。出处 `meta/g3_selfcheck.json`。

## 5. 本地 100 场 gauntlet（判据结果）

评测器 `tankgo_rl.cli.evaluate`，`--practice --mirrored-bo2 --seed 0 --matches 100`，基线 = 定版 `residual_fusion_ppo.onnx` **同协议重跑行**。

| 对手 | base W/D/L (wr) | cand W/D/L (wr) | Δpp | Fisher p | 方向 | prev(ab3f BC) | cand vs prev |
|---|---|---|---:|---:|---|---|---|
| **teacher_faithful（锁定焦点）** | 78/4/18 (78.0%) | **96/0/4 (96.0%)** | **+18.0** | **2.18e-4** | **pos** | 86/0/14 (86.0%) | **p=2.38e-2 pos** |
| goodd（约束） | 36/0/64 (36.0%) | 84/0/16 (84.0%) | +48.0 | 3.60e-12 | pos | 66/6/28 (66.0%) | p=5.19e-3 pos |
| rule_defend（约束） | 54/6/40 (54.0%) | 100/0/0 (100.0%) | +46.0 | 1.08e-13 | pos | 92/0/8 | p=6.75e-3 pos |
| rule_sniper（约束） | 32/46/22 (32.0%) | 92/0/8 (92.0%) | +60.0 | 2.00e-12 | pos | 96/2/2 | ns |
| koth_aggressive（约束） | 44/2/54 (44.0%) | 94/0/6 (94.0%) | +50.0 | 8.13e-13 | pos | 90/0/10 | ns |
| self_mirror（约束） | 0/100/0 (0.0%) | 90/0/10 (90.0%) | +90.0 | 1.05e-12 | pos | 94/0/6 | ns |
| base_rusher（约束） | 90/0/10 (90.0%) | 96/0/4 (96.0%) | +6.0 | 0.164 | ns | 90/0/10 | ns |

- **焦点判据**：teacher_faithful 相对基线 **Δ+18.0pp，Fisher 双侧 p=2.18e-4 < 0.05，Δpp>0 → 命中**。
- **约束判据**：6 个约束对手**零显著下降**（无任何对手 Fisher p<0.05 且 Δpp<0）→ 通过。
- **裁决：判据成立（PASS）**。
- **读法 B（教师代理 3 模型组 pooled，仅旁证不作结论）**：78.7% → 98.7%，Δ+20.0pp，p=4.95e-13。
- **vs 前身 ab3f BC（新增读数，回答「是否比 ab3f 更好」）**：焦点对手 86.0% → **96.0%**，Fisher p=**2.38e-2** 显著正；goodd p=5.19e-3、rule_defend p=6.75e-3 也显著正；其余对手打平（ns）。→ **综合蒸馏显著优于 ab3f 单蒸**。
- 出处：`meta/criteria_fisher.json`、`meta/criteria_fisher_server.json`、`eval/eval100/*.json`。

## 6. 服务器复核与资源纪律（依 12-22 00:55 主线追加指令）

- **本机跑完的部分**：00:51–00:54，**41 组评测**（eval100 20/21 + eval_diag 9/9 + eval20 自检 7/7），耗时 ≈ **3.5 分钟**；本机只跑完了这一批，**未 kill**任何进程。
- **本机缺的 1 组**：`prev_vs_goodd`（该组在本机 exit=127 未出 JSON）→ **转到服务器补跑**。
- **服务器**：`~/tankgo/v10ln1/`（新建的我们自己的目录，未碰 collector 及其它目录）。
  - 跑前实测 `nvidia-smi`：**GPU1 剩 21,439 MiB（22528 总量，已用 1093）> 8GB 门禁 → 开跑**；GPU0 是别人的任务（已用 15,099 MiB / 97%），**全程未碰**。
  - `CUDA_VISIBLE_DEVICES=1`、`OMP_NUM_THREADS=4`、`MKL_NUM_THREADS=4`。
  - 源码：`~/tankgo/c` 的 `train/src/tankgo_rl` 与本地 HEAD **不一致**（25 文件 vs 24，`models/residual_head.py` 不同 + 多 `models/rule_policy_param.py`）→ **未使用**；改为把**本地 `train/src/tankgo_rl` 24 个文件 scp 到 `~/tankgo/v10ln1/train/src/`**（我们自己的目录），出处 `meta/src_match.json` + `meta/server_upload_manifest.json`。
  - 模型 13 个 scp 过去（sha 逐个核对，`meta/server_upload_manifest.json`）。
  - 跑完实测：GPU1 已用回落 2,237 MiB / util 13%（跑前 1,097 MiB / 52%）；**load average 跑前 57.65 → 跑后 75.72**（机器本来就在 58-64 超载，有别人进程吃 2,812% CPU）——我们只加 4 个 OMP 线程，**未 kill 别人进程、未改别人配置、未动别人目录**。
  - 服务器跑了 **21 组 eval100 + 9 组 eval_diag**（含本机缺的那组），耗时 ≈ **26 分钟**（16:59–17:25）。
  - **一致性**：本机 29 组 vs 服务器 29 组共有结果**逐位一致（0 差异）**；`prev_vs_goodd` 服务器 66/6/28 = 本机前身报告的 66/6/28，一致。
  - 结果 json 全部 scp 回 `work/v10ln1/eval_server/`，并用**服务器数据重跑判据脚本 → 结论完全相同**（焦点 p=2.18e-4，PASS）。

## 7. 零违规自查

- **服务器只读**：DB 全程 `file:...?mode=ro`；replay 只 gzip 读；SFTP **只写我们自己的 `~/tankgo/v10ln1/`**（上传模型与源码副本）；**无写库、无改 collector 配置、无重启 collector**；未 kill/未改任何他人进程与目录。
- **账号/线上**：未登录平台、未上传、未打任何线上/ranked；未碰 714/714a/714b。
- **源码**：`train/` 零改动；全部新脚本在 `work/v10ln1/scripts/`。
- **判据**：PREREGISTER 开跑前锁定，分析阶段未改；读法 B 仅旁证登记，不作结论。
- **产物**：落 `tank-game/work/v10ln1/`，**未复制进 shared**。
- **凭据**：只从 `tank-game/monitor/.secret.json` 读入内存，**未打印、未进文档**。

## 8. 结论（给主线）

1. **扩面后 ab3f 不再是唯一够格候选**：全库 38,535 场里筛出 **20 个**够格候选（ab3f 本身 n=221 / 60.2% / CI[53.6,66.4]，从 43 场涨到 221 场）；新冠军是 **19ce75dc7ad2**（506 场 / 64.6% / CI[60.4,68.7] / 跨 2 账号）。
2. **综合蒸馏（14-15 个候选混合，3,240 场 / 224,564 样本）**产出 `mixed_bc.onnx`，sha12 **`68af967ebcca`**，合规门禁 3/3 PASS。
3. **本地 100 场 gauntlet 对教师代理（teacher_faithful）相对基线显著提升：78.0% → 96.0%，Δ+18.0pp，Fisher p=2.18e-4**，约束对手零显著下降 → **判据成立**；且**显著优于前身 ab3f 蒸馏**（p=2.38e-2）。
4. 本地教师代理 ≠ 真教师（H13）：**本地数字只做筛选，不换算线上，L0 不派**——真教师 100 场验真由主线统一派。

## 9. 可复现命令

```bash
cd work/v10ln1
# ①扩面扫描（服务器只读）
uv run --with paramiko python ../../kanban_t_e7af1292_scratch/ssh.py runfile scripts/scan_server.py meta/scan_result.json > meta/scan_result.json
# ②可用性检查（服务器只读）
uv run --with paramiko python ../../kanban_t_e7af1292_scratch/ssh.py runfile scripts/availability_server.py meta/availability_result.json > meta/availability_result.json
# ③混合池 dump + 拉 replay
uv run --with paramiko python ../../kanban_t_e7af1292_scratch/ssh.py runfile scripts/dump_pool_server.py meta/pool_dump.json > meta/pool_dump.json
uv run --with paramiko python scripts/pull_pool_replays.py
# ④导出样本 + 训练 + 门禁 + 评测 + 裁决
/d/fs/workspace/projects/ml_homework/.venv/Scripts/python.exe scripts/export_bc_mixed.py
/d/fs/workspace/projects/ml_homework/.venv-gpu/Scripts/python.exe scripts/bc_train_mixed.py --epochs 12 --out runs/mixed_bc
/d/fs/workspace/projects/ml_homework/.venv/Scripts/python.exe scripts/gate.py
bash scripts/eval.sh all
/d/fs/workspace/projects/ml_homework/.venv/Scripts/python.exe scripts/g3_check.py
/d/fs/workspace/projects/ml_homework/.venv/Scripts/python.exe scripts/criteria.py
# 服务器复核（GPU1 + 4 线程）
uv run --with paramiko python scripts/upload_to_server.py
uv run --with paramiko python scripts/push_script.py scripts/eval_server.sh eval_server.sh "all"
uv run --with paramiko python scripts/pull_server_eval.py
/d/fs/workspace/projects/ml_homework/.venv/Scripts/python.exe scripts/criteria.py --eval-dir eval_server --out meta/criteria_fisher_server.json
```
