# 判据事先写死（PREREGISTER）— 蒸馏 ab3f71d94118 → 本地策略

> 任务 t_e7af1292。本文件在任何训练/评测之前写入，分析中不得改判据。
> 数据池由任务书 line 38 定死：全量带 replay 的 ab3f 对局，克隆 **ab3f 侧**决策。

## 0. 数据池与漏斗（已定，见 export_report.json）
- raw：availability 报告 1781（核查时点）；本次只读拉取时 DB 已涨到 1860 replay / 2226 match。
- 筛法（复用 train/export_bc_data.py 门控 + 编码，唯一改动=目标侧改为 ab3f 侧）：
  - status=completed；排除自有队(714/714a)；max(home,away) rating≥1400；
  - 质量门控施于 **ab3f 侧**：guard_rate≤0.5、shots≥1、base_capture>0 或 koth_ticks>0；
  - 每对手 tick 占比≤30%；illegal label=0（dead→guard 后丢弃非法并计数）。
- 漏斗：1781(report)/1860(live) → 1247 场 / 84,362 样本；illegal=0；guard 0.2927；最大对手占比 22.6%。

## 1. 合规门禁（判据写死）
- 契约：grid_v3 [B,22,15,15]→[B,7]、opset17、无 Loop/Scan/If、<10MB、≤2000 节点、≤3M 参数、无 EXTERNAL。
- ORT-vs-torch 随机 batch=1/2/3 逐位 diff<1e-4。
- 评测器自检：定版 residual_fusion_ppo 同协议 20 场七类逐字段与参照一致（7/7）。

## 2. 焦点判据（写死）
- 对手 = **教师代理**（评测器 teacher_faithful：assault=rule_rush, sniper=teacher_crit_faithful）。
- 候选对教师代理 100 场胜率相对 **基线定版 residual_fusion_ppo 同协议重跑** 显著提升：
  - Fisher exact（W vs D+L，two-sided）p<0.05 且 Δpp>0；报 Wilson CI。
- 双目标 L0 不派：本地代理≠真教师(H13)，本卡不上传/不打线上/不换算 L0。

## 3. 约束判据（写死）
- 其余对手（faithful / GooDd / 同分段 rule 型）**零显著下降**：
  - 任一对手 Fisher p<0.05 且 Δpp<0 → 违反约束。
- 评测协议：同评测器、mirrored-bo2、seed0、100 场/对手、practice。

## 4. 结论规则（写死）
- 成立 = 合规全过 AND 焦点显著正 AND 约束零显著下降。
- 否则 = 负结果（如实报，不改判据凑达标）。
- §④b 只报数字与判据落点，不下路线结论。

## 5. 基线
- 基线 = outputs/residual_fusion_ppo.onnx（MODELS.md §一定版），同协议重跑一遍。

## 6. 评测对手清单（canonical 7-opponent gauntlet，与 V8L1-3/V9L1-2 同）
| key | 角色 | B 规格 |
|---|---|---|
| teacher_faithful | **焦点：教师代理** | --model-b-assault outputs/rule_rush.onnx --model-b-sniper outputs/teacher/teacher_crit_faithful.onnx |
| goodd | 约束：GooDd | outputs/goodd/baseline_{assault,sniper}.onnx |
| base_rusher | 约束：同分段 | --model-b base_rusher |
| rule_defend | 约束：同分段 | outputs/rule_defend.onnx |
| rule_sniper | 约束：同分段 | outputs/rule_sniper_suppress.onnx |
| koth_aggressive | 约束：同分段 | outputs/koth_aggressive.onnx |
| self_mirror | 参考：镜像 | outputs/residual_fusion_ppo.onnx |

> 说明：任务书"约束=faithful/GooDd/同分段"中 faithful 即 teacher_faithful（教师代理）；
> 既作焦点又作为约束的一部分检查其不显著下降（焦点要求显著正，天然覆盖）。
> self_mirror 作参考项记录，不进约束判定（历史定版全平死锁，Fisher 退化）。
