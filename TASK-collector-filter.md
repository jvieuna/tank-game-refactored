项目根目录：`tank-game`

# 任务：改 collector 的筛法 —— 从「不筛」变成「按质量筛」

## 先读
1. `reports/2026-12-17-BC拴绳方案.md` **§2.3 / §2.4 / §2.5**（本次方案全部依据在这里）
2. 服务器上的采集脚本：`~/tankgo/collector/collector.py`（用 paramiko 或 ssh 读）
   - ssh：`ssh -p 20002 s2025213066@<SERVER>`，密码 `<CRED: 见 tank-game 凭据来源文件（不写进仓库）>`
   - 或 python paramiko（同一账号密码）

## 背景：方案实测出来的三个问题

| 问题 | 实测数字 |
|---|---|
| **a. 采到的对局大多没价值** | 374 场里「盟约」(rating 1157.6) 占 **290 场**；而「盟约」的 `base_capture > 0` 占比 = **0.00**（只会打架不会占基地） |
| **b. `--min-rating 1400` 太严** | 现在的脚本要求**双方都 ≥1400** → 最近 100 场里只剩 **7 场 / 444 样本**（不够训 BC） |
| **c. 会学成「只会打盟约」** | 「强方 ≥1400」的 77 场里，**66 场对手是同一个队（盟约）**；`(强方,弱方)` 配对只有 **5 种** |

## 要改成的筛法（方案 §2.5 已经写死这 5 条）

### 1. 只取「强方」（rating 较高那一侧）的 2 辆坦克
- 用 `match.home_side` 把 `home_rating_before/away_rating_before` 映射到 side
- **要求强方 rating ≥ 1400**（不是双方都 ≥1400）
- 对手 rating **不设硬门槛**

### 2. 每个对手最多贡献总样本的 30%
- 超上限的场次**丢弃**（不是截断）
- 逐轮统计，动态判断

### 3. 排除我们自己的队（按 team_id 硬排除）
- `team-78e46d6037`（714a）
- `team-b96a259a5a`（714）
- **必须按 team_id，不能按队名**（榜上有形近名）

### 4. 轨迹质量门槛（用 `match_stats.sides[]` 的遥测）
满足**全部**才保留：
- `guard_rate ≤ 0.5`
- `shots ≥ 1`
- `base_capture > 0` **或** `koth_ticks > 0`（至少一个）
- 不满足的**整场丢掉**（这就是蹲坑轨迹）

### 5. 只取 `status == "completed"` 的场
（现有代码 `:241` 已过滤 running，确认一下仍在）

## 关键实现提示

- `match_stats.sides[]` 的字段：
  `guard_rate / shots / base_capture / koth_ticks / oscillation_rate / collision_fail_rate / avg_entropy / hits`
- rating 在 match 记录里：`home_rating_before` / `away_rating_before`（配合 `home_side` 映射到 side）
- 现有脚本里「抓 replay」的条件是 `:163-168`（双方都 ≥1400）—— **这条也要改成「强方 ≥1400」**
- 现有脚本的 `--min-rating 1400` 参数可以保留但语义改（或加新参数 `--min-strong-rating`）

## 要做的

### 第 1 步：改脚本
- 改 `~/tankgo/collector/collector.py`
- 参数：建议只留 **一个** 门槛 `--min-strong-rating 1400`（强方）
- 加 per-opponent 30% 上限
- 加 team_id 排除
- 加质量门槛

### 第 2 步：验证
- 用 DB 里现有的 374 场**重跑一遍筛法**（不用新抓），报筛后剩多少场 / 多少样本
- 和方案 §2.4 的数字对一下（`强方 ≥1400` → 77 场）

### 第 3 步：重启 collector
- 停旧进程（读 `collector.pid`），起新的，确认日志正常
- 确认 cron watchdog 还在（每 5 分钟）

### 第 4 步：汇报（只报数字）
1. 改完的**筛法**（一句话 + 参数）
2. **重跑筛法**后：从 374 场里筛出多少场 / 样本
3. collector 是否重启成功（pid、日志）
4. 是否有报错

## 纪律
- **别删 DB 里已有数据**（只改筛选规则；老数据留着）
- 凭据通过 `collector.env` 环境变量（**不要硬编码到脚本**）
- **只读线上 API**，不做任何写操作（不传模型、不发对局）
- 服务器共享，别开太多并发
