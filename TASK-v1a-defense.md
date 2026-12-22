立即执行以下任务。不要问我要指令，不要说「请下任务书」。你已经有了完整的任务。

项目根目录：`tank-game`

# 任务：验证新加的 base_defense_scale 参数 + 开训 V1a-4

## 背景（读完这些就知道全貌）
- `reports/2026-12-17-V1a-三轮失败.md` — 三轮训练全部失败，根因是模型只学会打人不会抢点
- `train/src/tankgo_rl/env/vec_env.py` 第 897-905 行 — 新加的 `base_defense_scale` 奖励逻辑
- `train/src/tankgo_rl/config.py` 第 51-55 行 — 新增的 `base_defense_scale` 字段（默认 0.0）
- `train/configs/ppo_v1a_pure_rusher.yaml` — 上一轮的 config（作为模板）

## 第 1 步：跑测试确认没破坏基线
```
cd "train" && ../../.venv/Scripts/python.exe -m pytest -q 2>&1 | tail -5
```
**预期 47 passed。把实测结果贴出来。** 如果不是 47 passed，停下来报告。

## 第 2 步：验证 base_defense_scale 真的生效
写一个临时脚本（放 D:/fs/tmp/）验证：
- 用 `VecTankGoEnv` 建 env，`reward_config` 设 `base_defense_scale=0.5`
- 把一方坦克放到敌方基地上（让 `base_capture` 那个方向 > 0）
- 跑几步 step，检查**另一方的 reward 是否为负**（被扣分）
- 再对比 `base_defense_scale=0.0` 的情况（应该没有被扣）

参考写法（之前验证 base_pressure 时用过的）：
```python
import sys; sys.path.insert(0,'src')
from tankgo_rl.env.vec_env import VecTankGoEnv, _BASE_X, _BASE_Y
from tankgo_rl.config import RewardConfig
rc = RewardConfig(base_defense_scale=0.5, step_penalty=0.0)
env = VecTankGoEnv(2, obs_mode="grid_v3", reward_config=rc, seed=7, num_actions=7)
env.reset()
# 把 main 侧坦克放到敌方基地 → base_capture 增
```
**关键**：`env.base_capture` 是 (num_envs, 2) 的数组，`[i, side]` 是 side 的占基地计数。
要让 **side 0 的 base_capture > 0**，就把 side 0 的坦克放到 side 1 的基地（`_BASE_X[1]`, `_BASE_Y`）。
然后检查 side 1 的 reward 是否被扣。

**把实测的 reward 数字贴出来。**

## 第 3 步：建新 config 并开训

新建 `train/configs/ppo_v1a_defense.yaml`，**复制 ppo_v1a_pure_rusher.yaml**，改这些字段：
- `experiment_name: ppo_v1a_defense`
- `out_dir: runs/ppo_v1a_defense`
- `reward.base_defense_scale: 0.30`  （新增）
- 其他全部不动（保持 base_pressure_scale 0.15 / koth_hold_scale 0.08 / advance_scale 0.25 / 对手池 62% base_rusher）

然后**后台开训**：
```
cd "train" && PYTHONPATH=src .venv-gpu/Scripts/python.exe -m tankgo_rl.cli.train --config configs/ppo_v1a_defense.yaml > D:/fs/tmp/v1a_defense.log 2>&1 &
```
⚠️ 用 `.venv-gpu`（训练用），**不是** `.venv`（CPU 版）。
⚠️ 训练日志重定向到文件，**不要**让输出灌进你的上下文。

## 第 4 步：汇报

等 30 秒后查一次进度（`runs/ppo_v1a_defense/metrics.jsonl` 的行数），然后**只汇报这些**：
1. pytest 结果（几个 passed）
2. base_defense_scale 验证的实测 reward 数字
3. config 是否成功解析
4. 训练是否启动、当前 update 数

**不要贴长日志。不要贴代码。只给数字和事实。**
