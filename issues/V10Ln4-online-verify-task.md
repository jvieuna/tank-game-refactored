# V10Ln4-线上验真 · 三模型各打未来道具 20 局（714a / 714b）

- **任务号**：V10Ln4-线上验真
- **执行者**：dev-coder-x
- **授权**：阿哲 2026-12-22 亲自授权（原话：「1，然后各上去打未来道具20局」「714a+714b」「一个号打两个，一个号打一个」）
- **优先级**：高
- **性质**：**线上真测**。只打 `ranked:false`，绝不打 ranked。

## 背景

三张 Ln4 蒸馏卡已完成训练，门禁按项目标准判据（`ws<1e-4 且 mm==0`，出处 `work/distill_ab3f/scripts/gate.py:92`）全部复验 PASS。现在要线上验真：对**未来道具研究所**（`team-51e0e3a79c`）各打 20 局，看真实胜率。

## 模型与分配（sha12 已核对）

| 账号 | 模型 | 服务器路径 | sha12 | 局数 |
|---|---|---|---|---|
| **714a** | B单（学 969e） | `~/tankgo/v10ln4b_single/outputs/model_single_distill_cpu_compare.onnx` | `66df7a6352c2` | 20 |
| **714a** | B融（top4 融合） | `~/tankgo/v10ln4b_fused/outputs/model_fused_distill.onnx` | `af444639b9dc` | 20 |
| **714b** | A（战术蒸馏） | `~/tankgo/v10ln4a/outputs/win_games_distill.onnx` | `728e9b433013` | 20 |

**三个 ONNX 都是 1,103,676 bytes、grid_v3 `[B,22,15,15]→[B,7]`、opset17，可直传线上。**

## 账号现状（派卡人已实测，直接采信）

| 项 | 714a | 714b |
|---|---|---|
| team_id | `team-78e46d6037` | `team-5b0efc98b5` |
| team_code | TG-54BF | TG-FD2B |
| rating / games | 887.5 / 16 | 980.7 / 16 |
| 当前两槽 | `9d99f6de3024` ×2（SOTA.onnx） | `86b4c91feba5` ×2（best.onnx） |
| 进行中对局 | 0 | 0 |

**凭据**：两个号**同一密码**，从 `monitor/.secret.json` 读 `password` 字段。**不打印、不落盘、不进文档。**

**API 要点（已实测，别踩坑）**：
- base = `https://<SERVER>:20150`（**必须 https**；http 会 301 丢 POST body）
- 登录：`POST /api/auth/login {"username","password"}` → `{token, role, team}`
- 上传：`POST /api/student/model?tank_class=assault|sniper`，multipart `file`
- 发起对局：`POST /api/matches {"opponent_team_id":"team-51e0e3a79c","ranked":false}`
- 槽位/队伍状态：`GET /api/auth/me`（**只认 cookie**，Bearer 会 404）
- 回放：`GET /api/matches/<id>/replay`

## 步骤

### 1. 打前核对（ABORT 条件）
对每个号，`GET /api/auth/me` 确认：
- rating/games 与上表一致（714a 887.5/16、714b 980.7/16）
- 两槽 sha 与上表一致
- `live_matches_count == 0`
- 任一不符 → **ABORT，不跑**，报告出来。

### 2. 714a 打两个模型（40 局）
1. 上传 B单 `66df7a6352c2` 到 assault + sniper 两槽，确认 `/api/auth/me` 两槽 sha = `66df7a6352c2`
2. 对 `team-51e0e3a79c` 打 **20 局** `ranked:false`，逐局记录：match_id、胜负、结束方式、比分、shots/hits、guard_rate、base_capture
3. 上传 B融 `af444639b9dc` 到两槽，确认 sha 切换
4. 再打 **20 局**，同样记录
5. 全部打完 → **恢复 714a SOTA**：`python work/scripts/restore_slot_sota.py --restore 714a`（恢复为 `9d99f6de3024`×2）
6. 确认恢复成功（两槽 sha = `9d99f6de3024`）

### 3. 714b 打一个模型（20 局）
1. 上传 A `728e9b433013` 到 assault + sniper 两槽，确认 sha
2. 对 `team-51e0e3a79c` 打 **20 局** `ranked:false`，同样逐局记录
3. 打完 → **恢复 714b**：上传 `86b4c91feba5`（原 best.onnx）到两槽。**注意**：`restore_slot_sota.py --restore 714b` 未硬编码 SOTA 源，需用 `--sota <path>` 指定；路径从服务器或本机找 `86b4c91feba5` 对应的 best.onnx。若找不到该文件，**立刻报告，不要用别的模型顶替**。
4. 确认两槽 sha 回到 `86b4c91feba5`

### 4. 出报告
写 `reports/2026-12-22-V10Ln4-线上验真.md`（本机 tank-game/reports/），含：
- 三个模型 × 20 局的 W/D/L + Wilson 95% CI
- 逐局明细表（match_id / 胜负 / 结束方式 / shots / hits / guard_rate / base_capture）
- 与本地七类评测的 teacher_faithful / goodd 读数对照
- **三个模型横向对比**：谁对"未来道具"最强
- 账号恢复确认（两号两槽 sha 回到打前值）
- 异常/偏离

## 硬约束（红线，逐条核对）

1. **只打 `ranked:false`，绝不打 ranked**——rating 不许被本卡改变。每局前后核对 rating/games 不变（714a 887.5/16、714b 980.7/16）。
2. **绝不碰 714**（封存号）。
3. **凭据不打印、不落盘、不进文档/git**。
4. **打完必须恢复两个号的 SOTA**，不留实验模型在槽上（槽上留模型＝策略白送）。
5. **不并发**：714a 和 714b 可以并行打（不同号），但同一个号内必须串行（上传→打完→再上传下一个）。
6. **ABORT 优先**：任何核对不符（rating/槽位/live match/对手 id）立刻停，报告，不做"修复性"动作。
7. **对手必须用 team_id `team-51e0e3a79c`**——榜上有「教帅小队」冒充，不要按名字找。
8. **数字带出处**：每局 match_id 可回查 replay。
9. **完成后销账**：更新 `tank-game-shared/ACCOUNT-714AB.md`，两行状态改「已销账」，填实际场次与结果。

## 交接摘要（最后打印）

```
1. 714a-B单: __ W/D/L, 胜率 __, CI [__,__]
2. 714a-B融: __ W/D/L, 胜率 __, CI [__,__]
3. 714b-A  : __ W/D/L, 胜率 __, CI [__,__]
4. 最强模型: __（对"未来道具"）
5. 账号恢复: 714a 两槽=__ / 714b 两槽=__
6. rating 变化: 714a __→__ / 714b __→__（应不变）
7. 异常/偏离
```
