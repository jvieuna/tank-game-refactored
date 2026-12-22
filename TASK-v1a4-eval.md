项目根目录：`tank-game`

# 任务：验收 V1a-4（最后一次奖励塑形）—— 测模型 vs base_rusher

## 背景
V1a-4 训练已完成（200/200 updates，best eval 0.4375 @ update 175），
`train/configs/ppo_v1a_defense.yaml` 加了 `base_defense_scale: 0.30`。

**这是最后一次奖励塑形尝试**（阿哲 2026-12-17 定）。
之前三轮（V1a-1/2/3）vs base_rusher 都是 7%→13%→13%，基线线D 是 13%。

**本次要回答的唯一问题**：`base_defense_scale` 有没有让胜率超过 13%？

**事先写死的判据**：
- **≥50%** = 假设成立
- **<20%** = 假设否证（和 13% 没差）
- 20-50% = 证据不足

## 第 1 步：确认训练产物存在
```
cd "train"
ls -la runs/ppo_v1a_defense/
```
看 `best.onnx`、`metrics.jsonl`、`resolved_config.json` 在不在。
**把 `metrics.jsonl` 最后一行 update 数和 `best_composite_score` 报出来。**

## 第 2 步：跑 evaluate —— vs base_rusher（最关键）

```
cd "train"
PY=".venv/Scripts/python.exe"
PYTHONPATH=src "$PY" -m tankgo_rl.cli.evaluate \
  --model-a runs/ppo_v1a_defense/best.onnx \
  --model-b base_rusher \
  --matches 30 --practice --mirrored-bo2 --json 2>&1 | tail -1
```

**报这些数字**：`win_rate_a`、`win_rate_b`、`avg_score_a`、`avg_score_b`、`avg_ticks`。

## 第 3 步：对照组（同一把尺子）

跑同样命令，把 `--model-a` 换成：
- `outputs/lineD_best.onnx`（基线 13%）
- `runs/ppo_v1a_pure_rusher/best.onnx`（V1a-3，13%）

**三个模型报 3 组数字**（如果某个文件不存在，说一声跳过）。

## 第 4 步：vs random 也要看（防「越练越差」）
```
--model-a runs/ppo_v1a_defense/best.onnx --model-b random --matches 30 --practice --mirrored-bo2
```
**报 `win_rate_a`。**（之前各线 vs random 是 65-70%）

## 第 5 步：行为诊断（如果 time 允许）
用 `runs/ppo_v1a_defense/best.onnx` 跑 1 场 vs base_rusher，报：
- 我方 `guard` 动作占比
- 我方 `base_capture` 峰值
- 最终比分与 `win_reason`

做法参考（注意**不要**用 `TankGoEnv(obs_mode="grid")` 直接喂 ONNX——要用 `load_policy` 的路径，
它内部会用 `self.obs_mode` = grid_v3）：
```python
import sys; sys.path.insert(0,'src')
from tankgo_rl.agents.policies import load_policy, BaseRusherPolicy
from tankgo_rl.evaluation.arena_eval import run_headless_match
from tankgo_rl.env.arena import TankGoEnv
pol = load_policy("runs/ppo_v1a_defense/best.onnx", device="cpu")
rusher = BaseRusherPolicy(seed=0)
env = TankGoEnv(obs_mode="grid")
r = run_headless_match(pol, rusher, a_side=0, seed=1, env=env)
print(r['score_a'], r['score_b'], r['winner_side'], r['ticks'])
```
（如果这段跑不通，跳过第 5 步，前 4 步的数字才是主判据。）

## 资源纪律
- evaluate 用 **`.venv`（CPU 版）**，不要用 `.venv-gpu`
- 不要启动任何训练
- 不修改任何代码

## 汇报格式（只报数字，不贴长日志、不贴代码）
1. runs/ppo_v1a_defense/ 产物是否齐（best.onnx / metrics.jsonl 末行 update 数）
2. **vs base_rusher 三组数字**（v1a_defense / lineD / pure_rusher）
3. vs random 的 win_rate
4. 行为诊断（guard 占比 / base_capture / 比分）
5. **按事先判据下结论**：≥50% 成立 / <20% 否证 / 20-50% 证据不足
