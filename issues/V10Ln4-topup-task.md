# V10Ln4-补样本裁决 · B融/A 各补 30 场凑到 50 场

- **任务号**：V10Ln4-补样本裁决
- **执行者**：dev-coder-x
- **授权**：阿哲 2026-12-22「2，加40场，凑够50场」（选项2=扩样本裁决 B融 vs A；解读：各补 30 场到 50，B单不补）
- **性质**：线上真测，只打 `ranked:false`

## 背景

首轮线上验真（`t_20fd648f`）三模型对未来道具研究所（rank 1，rating 1838.8）各 20 局：
- B单 0/0/20（0%）、B融 2/0/18（10%）、A 2/0/18（10%）
- 三模型统计上无法区分（Fisher 最小 p=0.4872），按 B21 纪律 20 场只够排序参考

**阿哲选选项2：扩样本裁决 B融 vs A**。目标 50 场/模型（B21 裁决门槛是 100，但阿哲定 50 先裁）。B单已判最差（0/20），本卡不补。

## 本卡任务

B融 和 A 各**补 30 场**（首轮各 20 场 → 累计 50 场）。**新打的 30 场与首轮 20 场合并**统计，出 50 场裁决。

| 账号 | 模型 | 本地文件（已核对存在） | sha12 | 本轮补 | 累计 |
|---|---|---|---|---|---|
| 714a | B融 | `kanban_t_20fd648f_scratch/models/B_fused.onnx` | `af444639b9dc` | 30 | 50 |
| 714b | A | `kanban_t_20fd648f_scratch/models/A_win_games.onnx` | `728e9b433013` | 30 | 50 |

## 环境预检（派卡人实测，直接采信）

- 714a：rating 887.5 / games 16，两槽 `9d99f6de3024`×2（SOTA），live 0
- 714b：rating 980.7 / games 16，两槽 `86b4c91feba5`×2（SOTA），live 0
- 三个模型文件在 `kanban_t_20fd648f_scratch/models/`，sha256 已在首轮校验
- 凭据：两号同一密码，从 `tank-game/monitor/.secret.json` 读 `password`
- API：base `https://<SERVER>:20150`（必须 https），登录 `/api/auth/login`，上传 `/api/student/model?tank_class=`，对局 `POST /api/matches {opponent_team_id:"team-51e0e3a79c", ranked:false}`，槽位 `/api/auth/me`（只认 cookie）

## 步骤

1. **打前核对**：两号 `/api/auth/me` 确认 rating/games、两槽 sha、live==0（同上）。任一不符 ABORT。
2. **合并口径**：本轮 30 场必须能与首轮 20 场合并——**同一对手 `team-51e0e3a79c`、同一模型 sha、同样 `ranked:false` bo1、同样 seed 随机**。首轮逐场记录在 `kanban_t_20fd648f_scratch/online_714a_Bfused_raw.jsonl` 和 `online_714b_A_raw.jsonl`，本轮新记录另存 `online_714a_Bfused_topup.jsonl` / `online_714b_A_topup.jsonl`。
3. **打**：714a 上传 B融 → 补 30 场；714b 上传 A → 补 30 场。两号并行，同号内串行。逐场守卫 rating/games/sha/对手 id。
4. **恢复**：打完两号恢复 SOTA（714a→`9d99f6de3024`×2；714b→`--sota tank-game-yolo2/outbox/models/soup_a075.onnx` 恢复 `86b4c91feba5`×2），逐字节核对。
5. **裁决报告**：写 `reports/2026-12-22-V10Ln4-补样本裁决.md`：
   - B融 50 场 W/D/L + Wilson CI，A 50 场 W/D/L + Wilson CI
   - 合并明细（首轮 20 + 本轮 30，逐场 match_id）
   - **Fisher 精确检验 B融 vs A（50 场）** + 效应量 + 判定（能否区分）
   - 若仍无法区分，如实报"50 场仍不足裁决，需扩到 100 场"
   - 红线核对 + 账号恢复确认 + 异常

## 硬约束

1. 只打 `ranked:false`，绝不 ranked；rating/games 全程不变（逐场守卫）。
2. 绝不碰 714（封存号）。
3. 凭据不打印/不落盘/不进文档/git。
4. 打完恢复两号 SOTA，不留实验模型在槽上。
5. 两号并行、同号串行。
6. ABORT 优先：核对不符立刻停。
7. 对手按 id `team-51e0e3a79c`，不按名字。
8. 数字带出处：每场 match_id 可回查 replay。
9. 完成后销账：更新 `ACCOUNT-714AB.md` 两行"进行中"→"已销账"，填实际场次与结果。
10. **合并口径一致**：本轮与首轮必须同对手/同模型 sha/同 ranked:false bo1，否则不能合并，报告出来。

## 交接摘要

```
1. B融 50 场: __ W/D/L, 胜率 __, CI [__,__]
2. A 50 场: __ W/D/L, 胜率 __, CI [__,__]
3. Fisher(B融 vs A, 50场): p=__ → __（能否区分）
4. 裁决结论: __
5. 账号恢复: 714a=__ / 714b=__（与打前逐字节比）
6. rating: 未变/变化 __
7. 异常/偏离
```
