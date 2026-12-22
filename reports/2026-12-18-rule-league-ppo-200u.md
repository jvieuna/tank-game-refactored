# 联赛路线：6 规则对手池 PPO 首跑（200 updates）

配置：`train/configs/ppo_rule_league.yaml`（补 `ppo.total_updates: 200`；原缺此段会走默认 50）
模型：`train/runs/ppo_rule_league/best.onnx`（best_update=70）
评测：CPU `.venv`，`--practice --mirrored-bo2 --json`

## 1. nvidia-smi
- 跑前：1203 MiB / 16311 MiB，GPU 0%，3W
- 跑中：1620–1627 MiB，GPU 11–15%
- 跑后：1204 MiB / 16311 MiB，GPU 0%（已回落）

## 2. 训练
- 完成：200/200 updates，elapsed_sec=485.68（约 8.1 分钟）
- 内部 composite：u5 0.0039 → u70 0.5547（best）→ u200 0.4492
- learner Elo：u1 994.1 → u70 1119.1 → u150 1222.3 → u200 1191.3
- 滚动 win_rate：u1 0.00 → u70 0.41 → u150 0.59 → u200 0.48

## 3. vs base_rusher（50 场）
- 12W / 4D / 34L = **24.0%**（判据线 74%）
- 平均比分 22.78 : 40.88

## 4. 对 6 个规则（各 20 场）
| 对手 | W/D/L | 胜率 |
|---|---|---|
| rule_rush | 0/4/16 | 0% |
| rule_defend | 8/4/8 | 40% |
| rule_sniper_suppress | 0/2/18 | 0% |
| rule_aggressive | 4/2/14 | 20% |
| rule_turtle | 18/0/2 | 90% |
| rule_noisy | 12/4/4 | 60% |

胜率 ≥50%：2/6（turtle、noisy）

## 5. 判定（判据事先写死）
- vs base_rusher 24.0% < 74% → 不过
- ≥50% 的规则 2 个 < 4 个 → 不过
- 结论：这组配置证据不足/失败。只说这组配置的结果，不下路线结论。

备注：内部 16 场 eval（seed 2026）与独立 CPU 50/20 场（seed 0）数值不一致（例 sniper 内部 0.50 vs 独立 0.00）；判据以独立 CPU 评测为准。原始输出：`D:/fs/tmp/league.log`、`D:/fs/tmp/league_eval.log`。
