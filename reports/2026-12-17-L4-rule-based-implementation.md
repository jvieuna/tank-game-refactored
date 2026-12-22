# L4 规则策略实现：最小规则集 → ONNX → 本地验收

> 任务：t_6775b957 ｜ 日期：2026-12-17
> 纪律：未训练、未碰 GPU、未碰 Colab、未改其他线代码（只新增 `train/src/tankgo_rl/models/rule_policy.py` + `train/export_rule_based.py` + 产物 `outputs/rule_based.onnx`）。

## 1. 规则集实现（固定权重 nn.Module，纯张量、无训练）

文件：`train/src/tankgo_rl/models/rule_policy.py`（169 行；`RuleBasedPolicy.forward_logits`）。
单模型服务两槽，从 grid_v3 **ch13**（self class+max_hp：assault=1.0 / sniper=0.5）区分兵种执行：
- **突击车**：能射就射（ch6 shootable_enemy），否则曼哈顿贪心冲敌方基地（ch8），**仅站上敌方基地(ch8)时 guard 占点**。
- **狙击车**：优先级 **挡家 > 抢点 > 开火 > 保命**：
  - 挡家：敌方前锋到己方基地(ch7) ≤14 时回防，站上己方基地 guard；站己方基地被威胁且可射 → 射击(960)>guard(950)。
  - 抢点：未受威胁时冲敌方基地。
  - 开火：可射→射击(300，低于抢点4xx)。
  - 保命：HP≤1 且敌≤5 且非挡家→远离敌人。
- **非占点绝不 guard**：guard logit 非基地格恒 −1000（实测 off-point guard 计数=0）。
- 全部用 argmax/abs/compare/where/算术表达，无双循环/数据相关分支；合法性掩码/180°旋转/guard 兜底由 `decode_legal_action_id`/`OnnxPolicy` 在网外完成。

## 2. ONNX 结构校验（`export_policy_to_onnx`，opset 17）

| 项 | 值 |
|---|---|
| 输入 | `obs` `[batch, 22, 15, 15]` float32 (grid_v3, batch 动态) |
| 输出 | `logits` `[batch, 7]` float32 |
| opset | 17 |
| 体积 | 19,429 B (≈19 KB，远 <10 MB) |
| 图节点 | 254 (<2000)；参数 16（2 个方向向量常量 buffer） |
| 禁用算子 | 无 Loop/Scan（算符：Abs/Add/And/ArgMax/Cast/Concat/Div/Equal/Flatten/Gather/Greater/.../Where/Xor） |
| sha256 | `0c7ca227d31efb375fba32dccd9a0f359aeda5661ad6050aea2965008e44d15b` |
| 冒烟 | 3 场景通过，latency 0.338 ms |

## 3. 验收（本机 CPU `.venv`，`tankgo-evaluate --practice --mirrored-bo2`）

- **vs base_rusher，50 场**：**37W / 6D / 7L → 胜率 74.0%**；平均比分 A 46.56 : B 18.22；avg_ticks 29.2。
  - 稳健性：N=200 seed0 = 68.5%（137/47/16），N=200 seed1000 = 68.0%（136/48/16）。
- **vs random，30 场**：**30W / 0D / 0L → 胜率 100%**；平均比分 A 52.5 : B 7.2。

## 4. 行为诊断（ONNX，50 场）

- guard_rate：总 **0.233**；突击车 0.057、狙击车 0.423（狙击车在己方基地 camp 挡家）。
- **off-point guard 次数 = 0**（规则「非占点不 guard」成立；guard 只在基地格出现）。
- base_capture（我方终值均值）= **2.04**；有占点的场次占比 56%。

## 5. 判据

**H11（vs base_rusher ≥50% 成立 / <20% 否证 / 中间证据不足）**：本组规则 **vs base_rusher 74%（50 场）/ 68%（200 场跨 seed）≥50% → 成立**。
（仅针对这组规则，不下 L4 路线结论。）

附注（机制）：base_rusher 自身 mirror = 100% 平局；本规则靠「狙击车挡家站己方基地使 `defender_on` 重置对方 base_capture」打破对称，正是调研 §4 指出的 base_rusher 软肋。
