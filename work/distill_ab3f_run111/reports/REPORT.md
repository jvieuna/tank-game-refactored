# 蒸馏 ab3f71d94118 → 本地策略 — 交付报告（任务 t_e7af1292, run 111）

> 判据开跑前写死（`kanban_t_e7af1292_scratch/PREREGISTER.md`）。全程只读服务器、未碰账号/线上/封存号、未改 `train/` 源码。
> ⚠️ **collision**：`work/distill_ab3f/` 存在同任务并发副本（另一 worker，19:29–19:39），结论也是「负结果」。本目录为 run 111 独立复现，数字略有差异（DB 实时增长：本 run 1860 replay / 1247 场，副本 1835 / 1230 场），**两者结论一致**。

## 0. 交接摘要
- **漏斗**：availability 报告 raw **1781**（核查时点）→ 本次只读拉取 raw **1860** replay / 2226 match → 静态门槛后 **1247 场 / 84,362 样本**（ab3f 侧 last_action；illegal=0，dead→guard 7,387；最大对手占比 22.6%）。
- **base**：`v8_c_distill_u200` 权重重建（ONNX policy 路径逐位重建，parity 1.5e-5；与定版对照 `residual_fusion_ppo` 不同）。source sha12 `652e63f72cd3`。
- **合规 ONNX**：`work/distill_ab3f_run111/outputs/ab3f_distill_bc.onnx`（=e6 快照），sha12 **`d00d1c7e23e8`**；契约 PASS / ORT-vs-torch 1.5e-5 / 自检 7/7。
- **焦点（teacher_faithful，定版 78%）**：
  - 主交付 e6：**92% → Δ+14pp，Fisher p=0.0092（显著正）**，Wilson CI[85.0,95.9]。
  - e3：90% Δ+12pp p=0.0327（显著正）；e9/best：88% Δ+10pp p=0.089（不显著）。
  - 全部达标快照：e3、e6。
- **约束**：所有候选对手零显著下降（约束对手多为显著正向：GooDd +38pp、rule_defend +32pp、rule_sniper +56pp、koth +48pp、base_rusher −6pp ns）。
- **判据结论（机械执行 PREREGISTER）**：**成立**（e3/e6：焦点显著正 + 约束零下降）。
- **⚠️ 语义上报（不自作主张）**：焦点增益是 **base 效应，非蒸馏效应**——
  - un-trained base0（=v8_c 原样，零蒸馏）对 teacher_faithful 已达 90%（Δ+12pp vs 定版, p=0.033）；
  - 蒸馏相对 base0：e3 +0pp(p=1.0)、e6 +2pp(p=0.81)、e9/best −2pp(p=0.82)，**全不显著**；
  - 即「对教师代理 +14pp」来自换 base（v8_c 本就强于定版），ab3f 蒸馏在教师代理上没有可检出的增量；蒸馏的真实收益集中在规则型/GooDd 对手。
  - 并发副本（同 base、lr 3e-4、best by val_loss）得焦点 +8pp p=0.197 → 负结果，**同样说明焦点不稳健**。
  - 焦点显著性跨 checkpoint 不稳定（88%~92%、p=0.009~0.089），属多快照后挑；主线是否认定「成立」属语义裁决，**上报**。
- **双目标 L0 不派**：本地代理≠真教师(H13)，不换算线上、不上线、由主线统一派。
- **违规**：零（详见 §6）。

## 1. 数据与漏斗（可复现，出处 `kanban_t_e7af1292_scratch/export_report.json`）
| 阶段 | 场数 | 样本 | 出处 |
|---|---:|---:|---|
| raw（availability 报告快照） | 1781 | — | `intelligence/collector_ab3f71d94118_availability.md` |
| raw（本次只读 dump，DB 已增长） | 2226 match / 1860 replay | — | `dump_meta.py`：`mode=ro` + `json_extract(match_json,'$.home/away_model_sha256')` |
| 本地 replay 可用 | 1860 | — | `stream_replays.py`：stdout tar，服务器零写入 |
| 静态门槛（status/自有队/rating≥1400/ab3f 侧 guard≤0.5·shots≥1·objective>0） | 1247 合格 | — | 拒绝 599 no_objective + 14 shots；0 own_team/status/rating |
| 每对手≤30%（tick，迭代收缩） | 1247 | 84,362(=2×42,181 tick) | 13→14 对手 team_id，最高 22.6%，无需收缩 |
| 导出（ab3f 侧 last_action） | 1247 | **84,362** | illegal=0，dead→guard 7,387，guard_rate 0.2927 |

- **目标侧=ab3f 侧**（非强方）：ab3f 在 2226 场中 1648 场是低分方；若照抄 `export_bc_data.py` 的 strong-side 会克隆对手。任务书 line 38 明确「筛 ab3f 侧 last_action」，故唯一偏差=目标侧改 ab3f，其余筛法/编码（encode_grid_obs_v3 / ACTION_V2_TO_ID / legal_action_mask / side==1 旋转 / dead→guard）逐字复用。
- 对照：bc_v3=34 场/1,980 样本；V8L1-3 全库=2,900 场/168,227 样本 → 本池量级与其相当。

## 2. 蒸馏训练
- 脚本 `kanban_t_e7af1292_scratch/train_bc.py`（新脚本，未改 `train/`）。mask-aware soft-CE（one-hot(hard label)→soft target，同 V9L1-2 soft_ce 约定），match_id 80/20 group split 防帧泄漏。
- init = v8_c_distill_u200 ONNX 权重逐位重建（`reconstruct_base.py`，parity 1.5e-5；与 `train/runs/v8_c_distill_ppo/latest_model.pt` 权重逐元素相同，max diff 0.0）。
- 本地 `.venv-gpu` CUDA True，RTX 5060 Ti 单卡串行；开跑前空闲 12,350 MiB>8GB，跑后回落 12,348 MiB（无泄漏）。
- 12 ep 跑完（lr 1e-4, batch 256），val_acc 0.5419→0.8194（majority≈0.294），guard pred/true≈0.27/0.285。快照 base0/e3/e6/e9/best 全部导出合规 ONNX。
- 可选 PPO 微调未启用（BC 已收敛且合规，保持最简交付）。

## 3. 合规门禁（ALL PASS，出处 `gate_report.json`）
- 5/5 候选：`grid_v3` [B,22,15,15]→[B,7]、opset17、18 节点、275,055 参数、1.05MB<10MB、无 Loop/Scan/If/EXTERNAL、`validate_onnx_file` valid=true。
- ORT-vs-torch 随机 batch=1/2/3 max|Δlogit|=1.1~1.5e-5<1e-4。
- 评测器自检：定版 20 场×7 对手 W/D/L 7/7 与项目参考逐字段一致（base_rusher 20/0/0, rule_defend 8/0/12, self_mirror 0/20/0, rule_sniper 6/6/8, koth 8/0/12, teacher_faithful 16/0/4, goodd 6/0/14）。
- 定版 100 场 7 对手逐字段与历史 V9L1-2 基线完全一致（同一评测器/协议）。

## 4. 100 场评测（mirrored-bo2 seed0, practice, .venv CPU, 同评测器；出处 `criteria_fisher.json`）
基线=定版 `residual_fusion_ppo.onnx` 同协议重跑。Fisher 双侧 W vs (D+L)，Wilson 95% CI。

主交付 e6（sha12 d00d1c7e23e8）vs 定版：
| 对手 | base | e6 | Δpp | Fisher p | 方向 |
|---|---|---|---:|---:|---|
| teacher_faithful（**焦点**） | 78/4/18 (78%) | 92/0/8 (92%) | +14 | 0.0092 | **pos ✓** |
| goodd（约束） | 36/0/64 | 74/4/22 | +38 | <1e-4 | pos |
| base_rusher（约束） | 90/0/10 | 84/0/16 | −6 | 0.293 | ns（无显著下降）|
| rule_defend（约束） | 54/6/40 | 86/0/14 | +32 | <1e-4 | pos |
| rule_sniper（约束） | 32/46/22 | 88/0/12 | +56 | <1e-4 | pos |
| koth_aggressive（约束） | 44/2/54 | 92/0/8 | +48 | <1e-4 | pos |
| self_mirror（镜像参考） | 0/100/0 | 74/0/26 | +74 | <1e-4 | pos |

全候选焦点/裁决：base0 90%(+12,p=0.033)但 base_rusher −40pp 显著负→负结果；e3 90%(+12,p=0.033)成立；**e6 92%(+14,p=0.009)成立**；e9 88%(+10,p=0.089)不显著；best 88%(+10,p=0.089)不显著。

## 5. 蒸馏增益归因（语义上报，不改判据）
| 对比 | teacher_faithful Δpp | Fisher p | 说明 |
|---|---:|---:|---|
| v8_c base（零蒸馏）vs 定版 | +12 | 0.033 | **焦点增益主要来自换 base** |
| e3 vs base0（纯蒸馏增量） | +0 | 1.000 | 蒸馏无检出增量 |
| e6 vs base0（纯蒸馏增量） | +2 | 0.806 | 蒸馏无检出增量 |
| e9/best vs base0 | −2 | 0.822 | 蒸馏无检出增量 |

结论：**「暴打能力迁移到教师代理」在本地口径不可证**——显著增量由 v8_c base 继承，ab3f 蒸馏只改善规则型/GooDd 代理。与技能库既有事实一致（教师代理饱和、代理≠真教师、换锚点不决定 B）。机械判据成立但语义上应上报主线裁决，L0 不派。

## 6. 零违规自查
- 服务器：`ssh.py`（paramiko，密码从 `monitor/.secret.json` 读入内存不打印），DB 全程 `mode=ro`，replay 经 stdout tar 只读拉；零写库/零改配置/零重启。
- 账号：未登录平台、未上传、未打线上/ranked、未碰 714/714a/714b。
- 源码：`train/` 零改动；新脚本全在 scratch。
- 资源：训练 `.venv-gpu` 单卡（前后 nvidia-smi 留痕），评测 `.venv` CPU；无并发占卡。
- 判据：`PREREGISTER.md` 开跑前锁定，分析阶段未改；负结果不凑达标。
- 产物：落 `tank-game/work/distill_ab3f_run111/` 与 scratch，未复制进 shared。

## 7. 产物路径
- 交付 ONNX：`work/distill_ab3f_run111/outputs/ab3f_distill_bc.onnx` (sha12 d00d1c7e23e8)
- 全部证据/脚本：`kanban_t_e7af1292_scratch/`（export_report.json / base_reconstruct.json / gate_report.json / criteria_fisher.json / PREREGISTER.md / dump_meta.py / stream_replays.py / export_ab3f_bc.py / reconstruct_base.py / train_bc.py / gate.py / criteria_fisher.py / eval_all.sh / ab3f_meta.jsonl / replays/）
- 判据报告：`work/distill_ab3f_run111/reports/REPORT.md`（本文件）
