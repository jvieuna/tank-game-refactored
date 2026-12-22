# 任务：实现 BaseRusherPolicy（会占基地的评测对手）

项目根：`tank-game`

## 先读

- `train/src/tankgo_rl/agents/policies.py`（看 BasePolicy / RandomPolicy / HeuristicPolicy 怎么写）
- `train/src/tankgo_rl/agents/pool.py`（看 PoolEntry 和 AdversarialOpponentPool.__init__）
- `train/src/tankgo_rl/env/vec_env.py` 前 100 行（找 `_BASE_X`、`_BASE_Y`、`BOARD_SIZE` 定义）
- `train/src/tankgo_rl/config.py` 的 PoolConfig 部分

## 背景

我们训练的模型全部「蹲坑」（94% 的动作是 guard，从不占基地），但本地评测测不出来——
因为现有对手（random / heuristic）自己也不占基地。导致选模型时选中了蹲坑模型，
线上打真实对手 10 战全负。

需要一个**会主动占基地的对手**，用来在本地就测出「蹲坑必输」。

## 具体任务

### 1. 在 `policies.py` 新增 BaseRusherPolicy

```python
class BaseRusherPolicy(BasePolicy):
    """直奔敌方基地——用于让评测能测出「蹲坑必输」。"""
```

行为：
- 主目标：走向敌方基地。敌方基地坐标 = `(_BASE_X[1-side], _BASE_Y)`
- 用曼哈顿距离贪心选移动动作
- 射程内有敌人且冷却为 0 时优先开火（否则会被白打）
- 必须实现 `act(self, env, side)` 和 `act_batch(self, obs_batch, mask_batch, deterministic=False)`
- **act_batch 的 obs 形状**：参考 HeuristicPolicy.act_batch（它检查 `obs_batch.ndim == 5` 走 grid 分支），照抄签名和分支结构

### 2. 接入对手池

- `pool.py` 的 `__init__` 加参数 `include_base_rusher: bool = False`
- 为 True 时 `self.add_entry(PoolEntry(name="base_rusher", policy=BaseRusherPolicy(seed=seed+5), rating=1250.0, pinned=True))`
- `config.py` 的 `PoolConfig` 加字段 `include_base_rusher: bool = False`

### 3. 写测试 `train/tests/test_base_rusher.py`

必须验证：
1. `BaseRusherPolicy()` 能实例化
2. 用 `VecTankGoEnv` 跑：主控传随机动作，对手用 `BaseRusherPolicy` 的 act_batch 驱动，跑 120 tick
3. **断言 `env.base_capture[:, 1].max() > 0`**（对手侧真的占到了基地）—— 这是核心验证
4. 打印每 20 tick 的坦克坐标和到敌方基地距离

参考 `train/tests/` 下现有文件的 import 和 fixture 风格。

### 4. 跑测试

```bash
cd "train"
../../.venv/Scripts/python.exe -m pytest -q
```

要求 **45 个原有测试 + 新增的，全部通过**。失败就修到通过。

## 资源纪律（必须遵守）

- **这步不需要 GPU**，纯 CPU 跑测试
- **不要启动任何训练**
- **不要动远程服务器**
- **不要改 `vec_env.py` 的奖励逻辑**（那是另一个任务范围）
- 用 `.venv/Scripts/python.exe`（CPU 版够用）

## 产出

写报告到 `reports/2026-12-17-V1a1-base-rusher.md`：

1. **实现说明**：改了哪些文件、BaseRusherPolicy 行为逻辑（引用行号）
2. **测试结果**：pytest 完整输出（通过数/失败数）
3. **行为验证**：120 tick 内每 20 tick 的坐标、到基地距离、最终 base_capture
4. **事实陈述**：这个策略是否真的占到了基地？
5. **下一步**：怎么在 evaluate 里用它

**只报数字和事实，不下结论。**

最后打印 `=== 交接摘要 ===`：pytest 通过数、base_capture 峰值、报告路径、异常。
