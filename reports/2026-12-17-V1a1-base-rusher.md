# V1a-1 实现 BaseRusherPolicy（会占基地的评测对手）

日期：2026-12-17
任务：`TASK-V1a1.md`
执行：dev-coder（kanban t_ec6a898f）

## 1. 实现说明

### 改动文件

| 文件 | 改动 |
| --- | --- |
| `train/src/tankgo_rl/agents/policies.py` | 新增 `BaseRusherPolicy`（+137 行，L137–L270） |
| `train/src/tankgo_rl/agents/pool.py` | import + `include_base_rusher` 参数 + 入池（L15, L56, L103–L112） |
| `train/src/tankgo_rl/config.py` | `PoolConfig.include_base_rusher: bool = False`（L203） |
| `train/src/tankgo_rl/algorithms/ppo.py` | 把 `pool_cfg.include_base_rusher` 透传给 `AdversarialOpponentPool`（L296） |
| `train/tests/test_base_rusher.py` | 新增 2 个测试 |

### BaseRusherPolicy 行为逻辑（policies.py 行号）

- L137：类定义 `class BaseRusherPolicy(BasePolicy)`
- L148：`__init__`，`name="base_rusher"`，`rng = np.random.default_rng(seed)`
- L159–L168：`_pick_shoot_action(mask)` —— 射程内有敌人且冷却为 0 时优先开火。
  6 动作环境直接取 action id 4；7 动作环境先看 4 再看 5（狙击），都没有则返回 None。
- L171–L203：`_choose_move(tx, ty, bx, by, mask)` —— 曼哈顿贪心移动。
  在合法的 4 个移动动作里选使 `|nx-bx|+|ny-by|` 最小的；平手时优先走与基地距离差更大的轴；
  已站上基地（dist==0）时停在原地继续累积占领。被墙挡住时仍取最近合法格绕行。
- L205–L224：`act(env, side)` —— 逐槽：死亡→guard；先 `_pick_shoot_action`；否则 `_choose_move`
  朝敌方基地 `(BOARD_SIZE-1 if side==0 else 0, BOARD_SIZE//2)`（等价 `_BASE_X[1-side], _BASE_Y`）。
- L226–L246：`act_batch(obs_batch, mask_batch, deterministic=False)` —— 签名与分支结构照抄
  `HeuristicPolicy.act_batch`：`obs_batch.ndim == 5` 走 grid 分支，否则走 vector 分支。
- L249–L256：`_choose_grid_action` —— 从 `obs[1]` 取本车坐标；从 `obs[8]`（enemy_base 通道）取敌方基地坐标；
  读不到时退回远端默认 `(BOARD_SIZE-1, BOARD_SIZE//2)`。
- L259–L270：`_choose_vector_action` —— vector_v2 用 index 20/21 还原本车坐标（按 `BOARD_SIZE-1` 缩放）；
  普通 vector 无绝对坐标时退回 guard。

### 对手池接入（pool.py）

- L56：`include_base_rusher: bool = False` 参数。
- L103–L112：为 True 时
  `add_entry(PoolEntry(name="base_rusher", policy=BaseRusherPolicy(seed=seed+5), rating=1250.0, pinned=True))`。

## 2. 测试结果

命令：

```bash
cd "train"
../../.venv/Scripts/python.exe -m pytest
```

输出（末行）：

```
47 passed, 50 warnings in 4.54s
```

- 通过：47（45 个原有测试 + 2 个新增 base_rusher 测试）
- 失败：0
- 新增 `tests/test_base_rusher.py` 两个用例：
  - `test_base_rusher_instantiates`：实例化、`name`、`act`/`act_batch` 可调用。
  - `test_base_rusher_captures_enemy_base_in_vec_env`：`VecTankGoEnv`（grid / 7 动作 / swap_sides=False）
    主控随机动作、对手用 `BaseRusherPolicy.act_batch`，跑 120 tick，断言 `base_capture[:, 1]` 峰值 > 0。

## 3. 行为验证（120 tick，对手 = side 1，敌方基地 = (0, 7)）

每 20 tick 的坦克坐标与到敌方基地曼哈顿距离：

```
tick=20  side=1 slot=0 pos=(12,10) dist=15
tick=20  side=1 slot=1 pos=(11,4)  dist=14
tick=40  side=1 slot=0 pos=(10,10) dist=13
tick=40  side=1 slot=1 pos=(12,6)  dist=13
tick=60  side=1 slot=0 pos=(10,10) dist=13
tick=60  side=1 slot=1 pos=(10,4)  dist=13
tick=80  side=1 slot=0 pos=(13,10) dist=16
tick=80  side=1 slot=1 pos=(13,4)  dist=16
tick=100 side=1 slot=0 pos=(12,10) dist=15
tick=100 side=1 slot=1 pos=(12,4)  dist=15
tick=120 side=1 slot=0 pos=(1,7)   dist=1
tick=120 side=1 slot=1 pos=(0,6)   dist=1
```

base_capture 采样（每 20 tick 均为 `[0, 0]`，因为 env 在判胜的 done tick 会清零；峰值跨 tick 累计）：

```
peak base_capture[:, 1] = 3
base_capture wins (side 1) = 5
```

- 120 tick 内 side=1 的 `base_capture` 峰值 = 3（等于 `BASE_CAPTURE_WIN_TICKS`，即占领判定阈值）。
- 120 tick 内记录到 5 次 side=1 以 `base_capture` 获胜（env 自动重置后再次占领，故累计多次）。
- tick=120 时两辆 side=1 坦克坐标 (1,7) 与 (0,6)，到敌方基地 (0,7) 的距离分别为 1、1。

## 4. 事实陈述

- 断言 `env.base_capture[:, 1].max() > 0` 成立：实测峰值为 3。
- 该策略在测试环境中真的占到了敌方基地，且 120 tick 内触发了 5 次 base_capture 判胜。

## 5. 下一步：怎么在 evaluate 里用它

当前接线状态（事实）：

- `include_base_rusher` 只接入训练对手池 `AdversarialOpponentPool`（ppo.py L296 → pool.py L103–L112）。
- `_build_opponent_pool`（ppo.py L288–L363）里 `eval_opponents` 列表是单独构造的（L303–L315），
  目前只含 `heuristic`（必选）和可选的 `heuristic:flanker`（`include_flanker` 时），**没有** base_rusher 分支。
- `load_policy`（policies.py L791）的字符串 spec 分支只认 `random` / `heuristic` / `heuristic:*` 和模型路径，
  没有 `"base_rusher"` 分支；CLI `cli/evaluate.py`（L64/L69）走 `load_policy`，当前传 `"base_rusher"` 会抛 `ValueError`。

因此要把 base_rusher 用进 evaluate，需要改动（供下一任务，本任务未做）：

1. 在 `_build_opponent_pool` 的 eval_opponents 构造处加一个 `include_base_rusher` 分支，
   仿照 `include_flanker`（ppo.py L309–L315）追加
   `("base_rusher", BaseRusherPolicy(noise-free, seed=config.seed+102))`。
2. 若走 CLI 评测，另需在 `load_policy` 增加 `"base_rusher"` / `"base_rusher:<seed>"` 分支
   返回 `BaseRusherPolicy(seed=seed)`。

=== 交接摘要 ===

- pytest 通过数：47 / 47（0 失败）
- base_capture 峰值：3（side 1），base_capture 判胜 5 次
- 报告路径：`reports/2026-12-17-V1a1-base-rusher.md`
- 异常：无
