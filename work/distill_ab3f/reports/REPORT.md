# 蒸馏 ab3f71d94118 到本地策略 — 交付报告（I-005 续）

> 任务 `t_e7af1292`，2026-12-21。全程只读服务器、未碰账号/线上/封存号、未改 `train/` 源码、判据开跑前写死（`reports/PREREGISTER.md`）。

## 0. 结论摘要（交接）
- **数据漏斗**：raw **1835** 场 replay（本次实时 dump；12-21 早间快照为 1781）→ 静态门槛后 **1230** 场 → 对手≤30%上限后 **1230** 场 → **83,368** 样本（ab3f 侧 last_action，illegal=0）。出处 `meta/funnel_report.json`、`meta/export_audit.json`。
- **base**：`v8_c_distill_u200` 权重重建（`train/runs/v8_c_distill_ppo/latest_model.pt`，TankGridCNN 275,184 参数）——与 V9Ln1-1 BC 管线一致。
- **合规 ONNX**：`work/distill_ab3f/outputs/ab3f_distill_bc.onnx`，sha12 **`69597231b61e`**（全 sha256 `69597231b61e5db4c2c6d0cfdf9dda35f869fd7805e4615e0257657f0bb7e383`）。G1 契约 pass / G2 ORT-vs-torch structured maxΔ=1.43e-6 + argmax 60/60 / G3 自检 63/63 字段、7/7 对手。
- **焦点（锁定口径 = teacher_faithful）**：78%→86%，**Δ+8.0pp，Fisher p=0.1972（不显著）** → 焦点未命中。
- **约束**：全部 6 个约束对手**零显著下降**（GooDd +30pp / rule_defend +38pp / rule_sniper +64pp / koth +46pp / self_mirror +94pp / base_rusher 0pp，均 p<0.05 正向或 ns）。出处 `meta/criteria_dual_reading.json`。
- **判据结论**：**负结果（b）**——锁定焦点不显著正，约束虽零下降但不补焦点。如实报，不改判据凑达标。
- **违规**：无。服务器只读（DB mode=ro + 只读拉 replay，零写库/零改配置/零重启）、未碰线上账号/未打 ranked/未碰 714/714a/714b、未改 `train/` 源码、判据未改。

## 1. 数据与漏斗（可复现）
| 阶段 | 场数 | 样本 | 出处 |
|---|---:|---:|---|
| raw（带 replay 的 ab3f 对局） | 1835 | — | `ssh_ro.py` 直查 collector.db mode=ro：`JOIN replays`，sha 用 `json_extract(match_json,'$.home/away_model_sha256')` |
| 静态门槛（status=completed / 强方 rating≥1400 / guard_rate≤0.5 / shots≥1 / objective>0） | — | — | `scripts/funnel.py`；拒绝 591 no_objective + 14 shots |
| 每对手≤30%（tick 口径，迭代收缩） | 1230 | 83,368(=2×41,684 ticks) | `meta/funnel_report.json`；13 对手 sha，最高占 22.7%，无需收缩 |
| 样本实际导出（ab3f 侧 last_action） | 1230 | **83,368** | `scripts/export_bc_ab3f.py` → `meta/export_audit.json`：illegal=0，dead→guard 7,307 |

- 说明：任务书写 1781/2147 是早间快照；本次实时 dump 库已涨到 2201 match / 1835 replay（DB 710MB→711MB），漏斗用实时的 1835。蒸馏池 = 全量带 replay 的 ab3f 对局（**学模型策略，不按是否对战老师切**），与任务书 §1 一致。
- 教师对局在筛后集中有 60 场（含 teacher-squad 对手 4,007 ticks）；ab3f 在 home/away 两侧均可（598/632）。
- 契约逐字复制 `train/export_bc_data.py`：`encode_grid_obs_v3` 观测、`ACTION_V2_TO_ID` 标签、`legal_action_mask` 遮罩、side==1 旋转 180°、dead→guard。

## 2. 蒸馏训练
- 脚本 `scripts/bc_train_ab3f.py`（新脚本，在 `work/`，未改 `train/`）。mask-aware CE（`masked_fill(~mask,-1e9)`+CrossEntropy），match_id 95/5 group split 防帧泄漏。
- init = `v8_c_distill_u200` 权重（与历史 V9Ln1-1 一致）；本地 `.venv-gpu` CUDA True，RTX 5060 Ti，单卡串行。
- 开跑前 nvidia-smi 空闲 16,311−3,703 = **12,608 MiB > 8GB**；跑完回落 **3,701 MiB**。
- 结果：best_ep=9，val_acc=0.8377（majority baseline ≈0.294），guard pred/true≈0.29/0.29；12 ep 早停。日志 `runs/ab3f_bc/bc_result.json`。
- 可选 PPO 微调未启用：BC 已收敛且合规，保留最简交付（软 CE 蒸馏本身就是任务书步骤②的主体）。

## 3. 合规门禁（ALL PASS）
- **G1**：`grid_v3` `[batch,22,15,15]→[batch,7]`、opset17、18 节点、无 Loop/Scan/If、1.053MB<10MB、`validate_onnx_file` valid=true。
- **G2**：结构化 obs batch=1/2/3/8/16，ORT-vs-torch max|Δlogit|=1.43e-6<1e-4，argmax 0/60 分歧；uniform-random maxΔ=6.1e-5（如实列，与 logit 幅度相关）。
- **G3**：定版 20 场×7 对手逐字段 63/63、7/7 与项目参考 `eval_summary.json` 一致。
- 出处：`meta/gate_report.json`、`meta/g3_selfcheck.json`。

## 4. 100 场评测（mirrored-bo2 seed0，practice，本地 .venv CPU，同评测器）
基线 = 定版 `residual_fusion_ppo.onnx` 同协议重跑；100 场/对手；Wilson 95% CI；Fisher 双侧 W vs (D+L)。

| 对手 | base W/D/L (wr, CI) | cand W/D/L (wr, CI) | Δpp | Fisher p | 方向 |
|---|---|---|---:|---:|---|
| teacher_faithful（**锁定焦点**） | 78/4/18 (78.0%, [68.9,85.0]) | 86/0/14 (86.0%, [77.9,91.5]) | +8.0 | 0.1972 | ns |
| goodd（约束） | 36/0/64 (36.0%) | 66/6/28 (66.0%) | +30.0 | 3.6e-5 | pos |
| base_rusher（约束） | 90/0/10 (90.0%) | 90/0/10 (90.0%) | 0.0 | 1.0 | ns |
| rule_defend（约束） | 54/6/40 (54.0%) | 92/0/8 (92.0%) | +38.0 | 1.0e-9 | pos |
| rule_sniper（约束） | 32/46/22 (32.0%) | 96/2/2 (96.0%) | +64.0 | 3.4e-23 | pos |
| koth_aggressive（约束） | 44/2/54 (44.0%) | 90/0/10 (90.0%) | +46.0 | 2.6e-12 | pos |
| self_mirror（约束） | 0/100/0 (0.0%) | 94/0/6 (94.0%) | +94.0 | 3.8e-50 | pos |

教师代理组诊断（**不进判据**，仅旁证，100 场/对手）：
- teacher_combined 92→96（+4pp p=0.37 ns）；teacher_crit_sniper 90→94（+4pp p=0.44 ns）；teacher_home_camp 54→92（+38pp p=1.0e-9 pos）。3 组合并 236/300→282/300（78.7%→94.0%，pooled p<1e-4）——但两路本就饱和，增量主要来自 home_camp。

### 焦点口径的双读法（如实披露，不改判据）
- **读法 A（PREREGISTER 锁定）**：任务书把「教师代理」与「faithful」并列（约束里明确写 faithful），本项目 V8/V9 唯一标准 gauntlet 教师代理条目即 `teacher_faithful` → 焦点 = teacher_faithful。**结果 +8pp p=0.1972 不显著 ⇒ 负结果(b)**，这是交付采用的判据结论。
- **读法 B（字面拆分）**：若「教师代理」指 3 模型代理组（teacher_combined/crit_sniper/home_camp），pooled +15.3pp p<1e-4 显著正 ⇒ 会判(a)；但这是**事后换口径**，违反"判据事先写死、不许事后改"，**不作为交付结论**，仅登记供主线参考。
- 两读法共同事实：约束对手零显著下降；本地教师代理 ≠ 真教师（H13），**L0 不派**，不换算线上，由主线统一派。

## 5. 判据裁决
- 合规门禁 ALL PASS；焦点（锁定）不命中；约束零显著下降 → **负结果（b）**。
- 语义边界（§④b）：本卡只报本地数字，不下「蒸馏暴打者能否迁移到真教师」的路线结论；真教师 100 场验真由主线统一派。

## 6. 零违规自查
- 服务器：`ssh_ro.py`（paramiko，密码从 `monitor/.secret.json` 读入内存不打印），DB 全程 `mode=ro`，replay 仅 SFTP/stdout 只读拉；无写库、无改配置、无重启 collector。
- 账号：未登录平台、未上传、未打线上/ranked、未碰 714/714a/714b。
- 源码：`train/` 零改动；新脚本全在 `work/distill_ab3f/scripts/`。
- 资源：训练 `.venv-gpu` 单卡（前后 nvidia-smi 留痕），评测 `.venv` CPU；无并发占卡。
- 判据：`reports/PREREGISTER.md` 开跑前锁定，分析阶段未改。
- 产物：落 `tank-game/work/distill_ab3f/`，未复制进 shared。

## 7. 可复现命令
```bash
cd work/distill_ab3f
# 漏斗
.venv/Scripts/python.exe scripts/funnel.py
# 导出样本
.venv/Scripts/python.exe scripts/export_bc_ab3f.py
# 训练（GPU）
.venv-gpu/Scripts/python.exe scripts/bc_train_ab3f.py --epochs 12 --out runs/ab3f_bc
# 门禁 + 评测 + 裁决
.venv/Scripts/python.exe scripts/gate.py
bash scripts/eval.sh all
.venv/Scripts/python.exe scripts/g3_check.py
.venv/Scripts/python.exe scripts/criteria_dual.py
```
