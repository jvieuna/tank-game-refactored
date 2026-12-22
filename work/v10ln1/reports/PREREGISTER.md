# PREREGISTER — V10Ln1 扩面扫描 + 综合蒸馏（判据开跑前锁定）

> 锁定时间：2026-12-22，**蒸馏训练/评测之前**。任务书 `tank-game-shared/issues/V10Ln1-scope-expansion-task.md`。
> 本文件一旦写下不得修改；负结果如实报，不改判据凑达标。

## 0. 扫描判据（任务书写死，沿用，不临时改）

- 候选筛：按 **模型 sha**（`home_model_sha256`/`away_model_sha256`）分组，**不按 team_id**；
  教师对局判定 `home_is_teacher=1` OR `away_is_teacher=1` OR `away_team_id='teacher-squad'`。
- 每个 sha 给 W/D/L、Wilson 95% CI、场次数、涉及账号数。
- **候选需同时满足**：n≥20、暴打率(对教师胜率)≥25%、Wilson CI 下界 >0.10。

## 1. 数据可用性判据（本卡自定，参考任务书给的 bc_v3 下限，开跑前写死）

- 单候选「够格蒸馏」= 该候选 sha 的对局经**静态门槛**（候选侧 rating≥1400、guard_rate≤0.5、shots≥1、
  base_capture>0 或 koth_ticks>0）后：kept 场数 ≥ **34** 且样本数 ≥ **1,980**
  （= bc_v3 最小可用量）。不足者不作为蒸馏对象，如实写「候选不够数据」。

## 2. 综合蒸馏对象与采样（开跑前写死）

- **混合集成员** = 通过 §0 筛选 且 通过 §1 够格的候选，按 Wilson CI 下界降序。
- **排除**：`69597231b61e`（= 本项目自己的 `ab3f_distill_bc.onnx`，12-21 已上传 714a）。
  它是**自蒸馏**（拿自己的策略再蒸一遍），不提供新的对手信息，且它对教师的胜率是我们自己模型的线上成绩，
  属自证循环。若主线要求把它当候选，另开一轮做，本次不混。
- **每候选样本上限 60,000**（不足全取，超出随机下采样，seed=42）；**合并总量上限 250,000**
  （按 CI 下界降序纳入候选直到达上限）。
- 每个候选内部仍照旧筛法：**强方 rating≥1400、每对手≤30%（ticks 口径固定点收缩）、guard_rate≤0.5、illegal=0**。
- 学**全量**该 sha 的对局（不是只学对教师那几场）——任务书 §3 明确要求。
- 标签 = 候选侧 `last_action`（`ACTION_V2_TO_ID`），观测 = `encode_grid_obs_v3`，side==1 旋转 180°，
  dead→guard。契约与 `train/export_bc_data.py` 逐字一致。
- **loss = mask-aware soft-CE on last_action**（`logits.masked_fill(~mask,-1e9)` + CrossEntropy）。
- **init = `v8_c_distill_u200` 权重重建**（`train/runs/v8_c_distill_ppo/latest_model.pt`，与前身 ab3f 蒸馏同一起点，
  保证与已有 ab3f BC 模型可比）。不换锚点。

## 3. 合规门禁（不过不进判据）

- G1 契约：`grid_v3` `[B,22,15,15]→[B,7]`、opset17、无 Loop/Scan/If、<10MB、`validate_onnx_file` valid。
- G2 ORT-vs-torch：结构化 obs batch=1/2/3/8/16 逐元素 max|Δlogit| <1e-4，argmax 决策 100% 一致。
- G3 评测器自检：定版 20 场七类逐字段与项目参考一致。

## 4. 评测协议与判据（开跑前写死）

- 评测器：本地 `tankgo_rl.cli.evaluate`，`--practice --mirrored-bo2 --seed 0 --matches 100`，
  CPU venv，与前身 ab3f 蒸馏同协议同评测器。
- **基线** = 定版 `outputs/residual_fusion_ppo.onnx` **同协议重跑行**。
- **焦点对手 = `teacher_faithful`**（本项目 V8/V9 所有卡的「教师代理」唯一标准 gauntlet 条目：
  assault=`outputs/rule_rush.onnx` + sniper=`outputs/teacher/teacher_crit_faithful.onnx`）。
  读法 B（教师代理 3 模型组 pooled）同时报，但**不作为交付结论**（事后换口径）。
- **约束对手**：`goodd`、`base_rusher`、`rule_defend`、`rule_sniper`、`koth_aggressive`、`self_mirror`
  —— **零显著下降**（任一对手 Fisher p<0.05 且 Δpp<0 → 约束失败）。
- **焦点判据**：cand 对 `teacher_faithful` 相对基线 **Fisher 双侧 p<0.05 且 Δpp>0**（100 场，Wilson 95% CI 随报）。
- **蒸馏判据（任务书）**：焦点显著提升 **且** 约束零显著下降 → 判据成立；否则**负结果**（如实报）。
- 附加读数（不进判据）：新模型 vs 前身 ab3f BC 模型（`work/distill_ab3f/runs/ab3f_bc/bc_best.onnx`）
  在 `teacher_faithful` 上 100 场直接对打，用于回答「是否比 ab3f 更好」。

## 5. 边界

- 服务器**只读**：DB `file:...?mode=ro`，只读 replay 文件；不写库、不改 collector 配置、不重启进程。
- **不碰账号/线上**：本卡纯本地（扫描 + 蒸馏 + 本地评测），不打任何线上对局、不登录、不上传；
  不碰 714/714a/714b。
- 不读别家项目判断层（`work/`、`DEVLOG`、`HYPOTHESES`）；产物只落 `tank-game/work/v10ln1/`，不复制进 shared。
- 凭据只从 `tank-game/monitor/.secret.json` 读入内存，不打印、不进文档。
- 本地教师代理 ≠ 真教师（H13）：本地数字只做筛选，不换算线上，L0 不派。
