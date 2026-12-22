立即执行以下任务。不要问我要指令，不要说「请下任务书」。你已经有了完整的任务。

项目根目录：`tank-game`

# 任务：本地 GPU 跑 M2c 对照实验（两个 config，串行跑）

## 第 1 步：读文件
- `HYPOTHESES.md` 里 M2 / M2b / M2c 三行
- `train/configs/ppo_v2_grid_balanced.yaml`（线D，对手分布已去同质化）
- `train/configs/ppo_v2_grid_objective.yaml`（线C，原分布）

## 第 2 步：创建两个新 config（复制上面两个，只改 3 个字段）

**A. `train/configs/ppo_v2_local_m2c.yaml`**
基于 `ppo_v2_grid_balanced.yaml`，改：
- `experiment_name: ppo_v2_local_m2c`
- `out_dir: runs/ppo_v2_local_m2c`
- `ppo.total_updates: 100`

**B. `train/configs/ppo_v2_local_control.yaml`**
基于 `ppo_v2_grid_objective.yaml`，改：
- `experiment_name: ppo_v2_local_control`
- `out_dir: runs/ppo_v2_local_control`
- `ppo.total_updates: 100`

其他全部不动。

## 第 3 步：验证 config 能解析
```
cd "train" && PYTHONPATH=src ../../.venv/Scripts/python.exe -c "from tankgo_rl.config import load_config; c=load_config('configs/ppo_v2_local_m2c.yaml'); print(c.experiment_name, c.pool.latest_selfplay_prob, c.pool.max_snapshots)"
```
两个都要跑一遍，确认输出正常。

## 第 4 步：串行跑两个实验（关键：不能并行）

**跑前必查**：`nvidia-smi --query-gpu=memory.free --format=csv,noheader`，空闲必须 >8GB，否则等。

**先跑 B（control）**：
```
cd "train" && PYTHONPATH=src ../../.venv/Scripts/python.exe -m tankgo_rl.cli.train --config configs/ppo_v2_local_control.yaml
```
用 background 跑，等它结束。约 10-15 分钟。

**跑完立即查显存释放**：`nvidia-smi --query-gpu=memory.used --format=csv,noheader`，应回落到 <2GB。

**再跑 A（m2c）**：
```
cd "train" && PYTHONPATH=src ../../.venv/Scripts/python.exe -m tankgo_rl.cli.train --config configs/ppo_v2_local_m2c.yaml
```
同样等它结束，再查显存。

## 第 5 步：离线评测对比

```
cd "train"
# 对 random
PYTHONPATH=src ../../.venv/Scripts/python.exe -m tankgo_rl.cli.evaluate --model-a runs/ppo_v2_local_control/best.onnx --model-b random --matches 20 --practice --mirrored-bo2 --json
PYTHONPATH=src ../../.venv/Scripts/python.exe -m tankgo_rl.cli.evaluate --model-a runs/ppo_v2_local_m2c/best.onnx --model-b random --matches 20 --practice --mirrored-bo2 --json
# 对 heuristic
（同上，--model-b heuristic）
# 两个模型直接对打
PYTHONPATH=src ../../.venv/Scripts/python.exe -m tankgo_rl.cli.evaluate --model-a runs/ppo_v2_local_m2c/best.onnx --model-b runs/ppo_v2_local_control/best.onnx --matches 20 --practice --mirrored-bo2 --json
```

## 第 6 步：从 metrics.jsonl 提取训练内部指标

对两个 run 各做一次：
```python
import json
rows=[json.loads(l) for l in open("runs/<name>/metrics.jsonl")]
rp=[r["learner_pool_rating"] for r in rows]
print("起始", rp[0], "末轮", rp[-1], "峰值", max(rp))
print("每10轮:", [round(x) for x in rp[::10]])
ev=[(r["update"], r["eval"]["composite_score"]) for r in rows if "eval" in r]
print("eval:", ev)
```

## 第 7 步：写报告 `reports/2026-12-17-M2c-本地对照.md`

按 `REPORT-TEMPLATE.md` 八节格式：
1. 层级与假设（M2c）
2. 实验配置（两个 config 的差异）
3. 训练结果（两条线的 eval 曲线、learner_pool_rating 走势）
4. 评价结果（vs random / vs heuristic / 互打，各 ≥5 场）
5. 结论（成立/否证/证据不足/需重判，带数字）
6. 级联影响
7. 下一步建议
8. 需要批准的动作

**只报数字和事实，不要下「成功了」这种结论。**

## 硬约束
- **本机只有 1 张 RTX 5060 Ti 16GB，两个实验必须串行，不能并行**
- 跑前查显存、跑完确认释放
- **不要动远程服务器**
- **不要问我要指令**
- 最后打印 `=== 交接摘要 ===` + 两个模型的 vs random 胜率 + learner_pool_rating 起始/末轮 + 报告路径 + 任何异常
