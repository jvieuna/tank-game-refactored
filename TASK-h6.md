立即执行以下任务。不要问我要指令，不要说「请下任务书」。你已经有了完整的任务。

项目根目录：`tank-game`

# 任务：实现 BaseRusherPolicy 并验证它会占基地

## 第 1 步：读文件（用 read_file）
- `train/src/tankgo_rl/agents/policies.py`（看 BasePolicy / RandomPolicy / HeuristicPolicy 怎么写的）
- `train/src/tankgo_rl/agents/pool.py`（看 AdversarialOpponentPool.__init__ 和 PoolEntry）
- `train/src/tankgo_rl/env/vec_env.py` 前 100 行（找 `_BASE_X`、`_BASE_Y`、`BOARD_SIZE`）
- `train/src/tankgo_rl/config.py` 的 PoolConfig 部分

## 第 2 步：在 policies.py 里新增 BaseRusherPolicy

```python
class BaseRusherPolicy(BasePolicy):
    """直奔敌方基地——用于让模型见到「占基地」这个行为。"""
```

行为：
- 主目标：走向敌方基地，坐标 = `(_BASE_X[1-side], _BASE_Y)`
- 曼哈顿距离贪心选移动动作
- 射程内有敌人且冷却 0 时优先开火
- 必须实现 `act(self, env, side)` 和 `act_batch(self, obs_batch, mask_batch, deterministic=False)`
- **act_batch 的 obs 形状**：参考 HeuristicPolicy.act_batch（它检查 `obs_batch.ndim == 5` 走 grid 分支），照抄它的签名和分支结构

## 第 3 步：接入对手池
- `pool.py` 的 `__init__` 加参数 `include_base_rusher: bool = False`
- 为 True 时 `self.add_entry(PoolEntry(name="base_rusher", policy=BaseRusherPolicy(seed=seed+5), rating=1250.0, pinned=True))`
- `config.py` 的 `PoolConfig` 加字段 `include_base_rusher: bool = False`

## 第 4 步：写测试 `train/tests/test_base_rusher.py`

必须验证：
1. `BaseRusherPolicy()` 能实例化
2. 用 `VecTankGoEnv` 跑：主控传随机动作，对手用 `BaseRusherPolicy` 的 act_batch 驱动，跑 120 tick
3. **断言 `env.base_capture[:, 1].max() > 0`**（对手侧真的占到了基地）—— 这是核心验证
4. 打印每 20 tick 的坦克坐标和到敌方基地距离

参考 `train/tests/` 下现有文件的 import 和 fixture 风格。

## 第 5 步：跑测试
```
cd "train" && ../../.venv/Scripts/python.exe -m pytest -q
```
要求 **45 个原有测试 + 新增的，全部通过**。失败就修到通过。

## 第 6 步：写报告
写到 `reports/2026-12-17-H6-base-rusher.md`，包含：
- 改了哪些文件（列表）
- pytest 输出（通过数）
- 行为验证：120 tick 内每 20 tick 的坐标、到敌方基地距离、最终 base_capture 值
- 事实陈述（这个策略是否真的占到了基地）

## 硬约束
- **不要问我要指令**，全部信息已在这里
- **不要启动训练**，这步只用 CPU 跑测试
- **不要动远程服务器**
- **不要改 vec_env.py 的奖励逻辑**
- 完成后在最后打印 `=== 交接摘要 ===` + pytest 通过数 + base_capture 峰值 + 报告路径
