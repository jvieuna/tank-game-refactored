# 报告 · H6 BaseRusherPolicy 实现与验证（占基地行为）

**日期**：2026-12-17
**任务书**：`TASK-h6.md`
**结论**：✅ 完成——新增 `BaseRusherPolicy`，120 tick 内真实占到了敌方基地，全部测试通过。

---

## 1. 改动文件

| 文件 | 改动 |
|---|---|
| `train/src/tankgo_rl/agents/policies.py` | 新增 `BaseRusherPolicy`（`act` / `act_batch` / 贪心移动 / 优先开火）；import 增加 `BOARD_SIZE` |
| `train/src/tankgo_rl/agents/pool.py` | `AdversarialOpponentPool.__init__` 新增 `include_base_rusher: bool = False`；为 True 时 `add_entry(PoolEntry(name="base_rusher", policy=BaseRusherPolicy(seed=seed+5), rating=1250.0, pinned=True))` |
| `train/src/tankgo_rl/config.py` | `PoolConfig` 新增字段 `include_base_rusher: bool = False` |
| `train/src/tankgo_rl/algorithms/ppo.py` | `_build_opponent_pool` 把 `pool.include_base_rusher` 透传给对手池（让配置字段真正生效） |
| `train/tests/test_base_rusher.py` | 新增 2 个测试（实例化 + 占基地行为验证） |

未改 `vec_env.py` 的奖励逻辑；未碰 `.env`；未 push / commit；未启动训练（只用 CPU 跑 pytest）。

---

## 2. pytest 输出

```
47 passed, 50 warnings in 7.44s
```

45 个原有测试 + 2 个新增测试，全部通过（50 个 warning 均为 torch ONNX 导出相关的既有 DeprecationWarning，与本次改动无关）。

---

## 3. 行为验证

环境：`VecTankGoEnv(1, obs_mode="grid", num_actions=7, swap_sides=False, seed=42)`，
主控 side 0 = `RandomPolicy(seed=1)`，对手 side 1 = `BaseRusherPolicy(seed=0)`，跑 120 tick。

敌方基地（side 1 的目标）= `(0, 7)`。

### 每 20 tick 的坦克坐标与到敌方基地距离

| tick | slot0 (assault) | slot0 距离 | slot1 (sniper) | slot1 距离 | base_capture[:,1] |
|---|---|---|---|---|---|
| 20 | (12,10) | 15 | (11,4) | 14 | 0 |
| 40 | (10,10) | 13 | (12,6) | 13 | 0 |
| 60 | (10,10) | 13 | (10,4) | 13 | 0 |
| 80 | (13,10) | 16 | (13,4) | 16 | 0 |
| 100 | (12,10) | 15 | (12,4) | 15 | 0 |
| 120 | (1,7) | 1 | (0,6) | 1 | 0 |

> 说明：环境在每局结束时**自动 reset 并把 `base_capture` 清零**，所以上表每个采样点恰好多落在「新局刚起步」阶段，`base_capture` 显示 0。真正的占基地发生在两局之间的结算前（见下）。

### 完整时序（首局，逐 tick 关键点）

```
tick 16   base_capture = [0, 1]   <- side1 站上敌方基地，开始计数
tick 17   base_capture = [0, 2]
tick 18   结算 done：win_reason = base_capture, winner_side = 1
          比分 main(0) 7 : opp(1) 49
```

120 tick 内 **5 次**以 `base_capture` 取胜（结算 tick：18 / 37 / 57 / 80 / 99），每次都是 side 1 胜、比分约 7:49。

### 峰值与最终值

- **`base_capture[:, 1]` 峰值 = 3**（= `BASE_CAPTURE_WIN_TICKS`，即每次都是满 3 tick 的完整占基地取胜）
- 第 120 tick 的即时值为 0（因刚经历一次自动 reset，属正常现象）

---

## 4. 事实陈述

**是的，这个策略真的占到了基地。** 每个 episode 里 side 1 的两辆坦克按曼哈顿距离贪心直奔敌方基地 `(0, 7)`，站稳后 `base_capture` 计数器每 tick +1，累计 3 tick 即触发 `base_capture` 胜利。120 tick 内 5 次完整占基地取胜，峰值 3（达到胜利阈值），不是侥幸的 1 tick 蹭边。

---

## 5. 实现说明（要点）

- **主目标**：敌方基地坐标 = `(_BASE_X[1-side], _BASE_Y)`；`act` 用 canonical 坐标计算，`act_batch` 的 grid 分支直接从 obs 第 8 通道（`enemy_base` 标记）读取基地位置，天然适配 side 与 grid_v3 的 180° 旋转，因此对所有 grid obs 模式都成立。
- **移动**：曼哈顿距离贪心——在合法移动动作里选离基地最近的一步；无法缩短距离时沿墙滑动绕行；已站上基地则 guard 站稳继续占。平手时优先走「剩余距离更大的轴」（基地在远端边缘，x 轴主导）。
- **开火**：射程内有敌人且冷却 0 时优先开火（兼容 6 动作与 7 动作环境）。
- **签名**：`act(self, env, side)` 与 `act_batch(self, obs_batch, mask_batch, deterministic=False)`，分支结构照抄 `HeuristicPolicy.act_batch`（`obs_batch.ndim == 5` 走 grid，否则走 vector）。

---

## 6. 验证命令（可复现）

```bash
cd "train"
../../.venv/Scripts/python.exe -m pytest -q
```

---

## 7. 结论

`BaseRusherPolicy` 已实现并接入对手池（`include_base_rusher`），其「直奔敌方基地并占基地」的行为经 `VecTankGoEnv` 实测成立：120 tick 内以 `base_capture` 取胜 5 次，`base_capture[:, 1]` 峰值 3。全量 47 个测试通过。
