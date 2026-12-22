# PREREGISTER — 双峰机制 · 教师战术分支（t_8aa8da40，事先写死）

> 写于特征提取/聚类/关联检验**开跑之前**（2026-12-22）。此后不改判据。

## 0. 数据与口径
- 50 场：`work/distill_ab3f/newteacher50_raw.jsonl`（res：W=23 / L=27，与 `MAP-BIMODALITY-ANALYSIS.md` §1.4 一致；任务书正文写的 17W/33L 与数据不符，以 jsonl + replay 复核为准）。
- Replay：本地已下载的 50 个公开 replay `work/distill_ab3f/map50/replays/<match_id>.json`（只读公开数据）。
- 教师 = away 队 `教师小队`，sha `e8c466b27e36…`；我方 = home `714a`，sha `69597231b61e…`。
- 教师 sid（物理阵营）= `1 - match.home_side`。帧 `tick` 0 = 初始状态，帧 `tick=t` = 第 t 步动作结算后的状态。
- 只读；不读别家 work/DEVLOG/HYPOTHESES；不碰 714/714a/714b 账号/对局。

## 1. 特征（只用教师行为本身；不用比分/分差/胜负/死亡结果）
**排除**：比分、分差、hp/死亡/kill 数、胜因、对局是否被终止。死亡/存活只用于"跳过死亡后的无效帧"这一掩码（不进入特征）。

坐标前向化：教师前进方向 `fwd = 13 - x`（teacher side = 1，出生 x=13，敌 HQ=(0,7)）或 `fwd = x - 1`（teacher side = 0，出生 x=1，敌 HQ=(14,7)）。
0 = 自己出生线，13 = 敌方 HQ 线；`d_enemyHQ`=曼哈顿距敌方 HQ，`d_ownHQ`=曼哈顿距己方 HQ。

**全场比赛特征（full，primary）**，每局 1 行：
- 行动占比（alive 帧）：guard、move_forward、move_backward、move_lateral、shoot_assault、shoot_sniper（aw=assault/狙击两单位合并）；每单位单独：guard_frac、shoot_frac、move_frac、n_shoot_assault、n_shoot_sniper、shoots_per_alive_tick。
- 位置：assault/sniper 各自 mean_fwd、max_fwd、min_d_enemyHQ、min_d_ownHQ、frac_alive_enemy_half(fwd≥7)、frac_alive_center(6≤x≤8 且 6≤y≤8)、frac_alive_own_quarter(fwd≤3)、ticks_near_enemyHQ(Chebyshev≤1)、ticks_near_ownHQ(Chebyshev≤2)。
- 节奏：first_move_tick（assault/sniper）、first_center_tick、first_enemy_half_tick、first_near_enemyHQ_tick、ticks_at_spawn（alive 且未离开出生点 Chebyshev≤0）、total_path_len（assault/sniper）。
- 射击：first_shot_tick、shot_hit、shot_damage（教师作为 shooter 的 shot 事件，按 shooter_id 归属）、shot_attempts、hit_rate。
- 协同：mean_pair_dist（二者都 alive 的帧的曼哈顿距离）、frac_pair_close(≤2)、frac_same_row_or_col、frac_both_alive、same_tick_shoot_count。

**早期窗口特征（early，泄漏对照）**：固定窗口帧 tick 1..10（50/50 局都有 ≥17 帧），只用 1..10 内的教师行为：
同上口径的：行动占比（guard/move/shoot_assault/shoot_sniper）、两单位 mean_fwd@10、max_fwd、ticks_at_spawn、是否进中心、是否进敌半场、是否到敌 HQ 邻域、first_move_tick、first_shot_tick、pair_dist@10、pair_mean_dist、shot 次数、每 tick 前进增量。固定 10 帧 → 与对局长度/胜负无因果回路。

## 2. 聚类与结构检验
- 特征先 z-score 标准化。
- k=2..5：KMeans(n_init=50, random_state=0) + silhouette（欧氏）；Ward 层次聚类（cophenetic + silhouette）作稳健性。
- 结构显著性：列独立置换 2000 次（每个特征列独立打乱 = 破坏多变量结构），同样流程取 k∈{2..5} 中最大 silhouette 作零分布 → p = P(sil_null ≥ sil_obs)。另给 k=2 单点置换 p。
- 主判据结构侧：sil_obs 明显 >0 且置换 p<0.05（或层次聚类支持）。

## 3. 类 ↔ W/L 关联检验
- 对每个 k 的聚类标签 vs W/L：2×k 卡方（期望<5 时用 Fisher 精确，二类时）p；ARI(cluster, W/L)。
- 主判据关联侧：最优 k（按 silhouette 选）或 k=2 的卡方/Fisher p<0.05。

## 4. 判据（写死）
- **教师战术分支成立** = 行为特征有聚类结构（轮廓明显>0 且置换 p<0.05）**且** 类与 W/L 显著关联（p<0.05）。
- 判定顺序：
  1. primary（full 特征）过两道门槛 → 成立（并必须用 early 窗口复现，否则降级为"可能是结果驱动"）。
  2. primary 结构成立但关联不显著 → 不成立（有分支但与胜负无关）。
  3. primary 无结构 → 不成立。
- **不成立**则继续查：①策略多模态/吸引子（对我方 714a 行为做同流程聚类）②早期分叉（逐 tick 找 W/L 首个显著分歧 tick；逐 tick 用早期位置预测 W/L 的 LOO AUC）——这些为探索性，只报数 + 标注探索性。
- 可预测性（若成立/或两侧都报）：early 窗口特征 LOO 逻辑回归 AUC + 标签置换 p。非判据主体，只作佐证。
- 负结果如实报告；不 peeking 改判据；不下蒸馏路线结论；不重做地图分析。
