# PREREGISTER — 蒸馏 ab3f71d94118 判据（事先写死，开跑前锁定）

> 锁定时间：2026-12-21，训练/评测**之前**。任务书 `I-005-distill-ab3f-task.md` §判据。
> 本文件一旦写下不得修改；负结果如实报，不改判据凑达标。

## 0. 对手口径（写死，防事后挑选）
- **焦点对手 = `teacher_faithful`**：本项目 V8/V9 所有卡中"教师代理"的唯一标准 gauntlet 条目
  （`assault=outputs/rule_rush.onnx` + `sniper=outputs/teacher/teacher_crit_faithful.onnx`，
  `teacher_crit_faithful` 复现真教师 5-9 暴击带 + 隔 tick guard，是项目最忠实的本地教师替身）。
  这是"暴打能力迁移"的直接检验。
- **约束对手**：`goodd`（GooDd）+ 同分段类 `base_rusher` / `rule_defend` / `rule_sniper` /
  `koth_aggressive` / `self_mirror`。
- 额外诊断（不进判据）：3 模型教师代理组 `teacher_combined` / `teacher_crit_sniper` /
  `teacher_home_camp` 各 100 场，仅作旁证，不用于改判据。
- 基线 = 定版 `residual_fusion_ppo.onnx` **同协议重跑行**（base tag，100 场 mirrored-bo2 seed0）。

## 1. 合规门禁（不过不进判据）
- G1 契约：`grid_v3` `[B,22,15,15]→[B,7]`、opset17、无 Loop/Scan/If、<10MB、`validate_onnx_file` valid。
- G2 ORT-vs-torch：结构化 obs batch=1/2/3 逐元素 max|Δlogit| <1e-4，argmax 决策 100% 一致。
- G3 评测器自检：定版 20 场七类逐字段（9 字段×7 对手）与项目参考 `eval_summary.json` 全一致。

## 2. 焦点判据（成立条件）
- cand 对 `teacher_faithful` 胜率相对 base 重跑行 **Fisher 双侧 p<0.05 且 Δpp>0**（W vs D+L，100 场，Wilson CI 随报）。
- 不满足即焦点不成立。

## 3. 约束判据（成立条件）
- 5 个约束对手（goodd/base_rusher/rule_defend/rule_sniper/koth_aggressive/self_mirror 中的全部）
  **零显著下降**：任一对手 Fisher p<0.05 且 Δpp<0 → 约束失败。
- 焦点显著正 + 约束零显著下降 → 判据**成立**；否则**负结果**（如实报）。

## 4. 边界
- 双目标 L0 不派：本地教师代理 ≠ 真教师（H13），本地数字只做筛选，不换算线上；本卡不登录/不上传/不打线上/ranked、不碰 714/714a/714b。
- 数据池写死：全量带 replay 的 ab3f 对局（只读 dump），蒸馏 ab3f 侧 last_action。
- 服务器只读、不改 train/ 源码、训练 .venv-gpu 单卡串行（>8GB 才开跑）、评测 .venv CPU。
