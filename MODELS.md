# 模型版本管理（MODELS）

> 回答「有哪些模型、哪个最好、哪个上过天梯、哪个该删」。
> **每次产出新模型、每次上传、每次打完 ranked 都要更新这里。**
> 最后同步：2026-12-18（V3 收档 + 融合模型目标达成）。数字来自 `DEVLOG.md` / `reports/` / 验真报告。

---

## 命名规范

| 前缀 | 含义 |
|---|---|
| `baseline_*` | 课程给的随机初始化基线，未训练 |
| `bc_*` / `π_BC` | 行为克隆（BC 系，线上弱，已弃用为主线） |
| `line<X>_*` | V1/V2 实验线产物，X = A/B/C/D... |
| `rule_*` | L4 手写规则策略烘成的 ONNX |
| `residual_*` | 融合模型（冻结规则 + 残差头） |

**分槽模型**有两个文件：`*_assault.onnx` + `*_sniper.onnx`，上传时必须两个都传。

---

## 一、当前定版 ⭐

| 版本 | 模型 | 本地 | 线上同分段 | 状态 |
|---|---|---|---|---|
| **⭐ 目标达成** | `outputs/residual_fusion_ppo.onnx` | 96.0%（50 场 vs base_rusher） | **56.0%**（25 场，14W/5D/6L） | ✅ 首个过 50% 涨分线 |

- sha256 `347f10230af32229e99953de0d5ebc5dd37ecc6c471ebead895924fbeba64025`；420,666 bytes；99,407 参数；grid_v3 `[B,22,15,15]→[B,7]` opset 17。
- 714a 两槽 ready；25 场 `ranked:false`，714a rating 811.8/games12 前后不变；封存号 714 全程未碰。
- **唯一短板**：酱味大鸡 0%（5 场全 40-40 mutual_wipeout）。胜场 14 全 base_capture。
- ⚠️ 25 场样本小（95% CI ±20pp），待样本外确认（卡 `t_9dfa7f26` 在跑）。
- 验真详情：`reports/2026-12-18-融合模型PPO阶段线上验真.md`。

**注意**：`outputs/residual_fusion.onnx` 是 shield 阶段模型（本地 60%），**不是**定版，别用。

---

## 二、全部模型清单

| 模型文件 | 来源 | 参数 | L1 vs random | L1 vs heuristic | 行为特征 | 状态 |
|---|---|---|---|---|---|---|
| `baseline_grid_cnn.onnx` | 课程基线 | 275,055 | 未测 | 未测 | 随机初始化 | 🗑 可删 |
| `bc_teacher.onnx` | 行为克隆 | 275,055 | — | — | **动作塌缩**（100% 同一动作） | ❌ 已废弃 |
| `lineA_best.onnx` | 线A 塑形单模型 | 275,055 | **70%** | 5% | **蹲坑**：guard 92.8%，base_capture 恒 0 | ⚠️ 已废弃 |
| `lineB_assault.onnx` + `lineB_sniper.onnx` | 线B 分槽 | 各 275,055 | **70%** | 15% | 分槽双模型 | 🎯 候选 |
| `lineC_best.onnx` | 线C 目标过程激励 | 275,055 | **65%** | 15% | **会占基地**：base_capture=2，guard 69.8% | 🎯 候选 |
| `ppo_best.onnx` | 早期 PPO | 275,055 | 未测 | 未测 | 未知 | ❓ 待确认 |
| 线D（服务器） | 线D 对手分布去同质化 | 275,055 | 未测 | 未测 | 未知 | ⬜ 未拉回 |

### V3 新增模型（2026-12-18）

| 模型 | 线 | 本地 | 线上 | 状态 |
|---|---|---|---|---|
| `residual_fusion_ppo.onnx` | ⭐融合 | 96% | **56%** | ✅ 定版，过判据 |
| `residual_transformer_ppo.onnx` | L5 | 96% | — | transformer 残差头，50 场逐字段=CNN 基线持平不涨分；未上线（sha f29d0a81…） |
| `residual_transformer_coop_ppo.onnx` | V4L5-2 | 96% | — | 队友条件化协同支路，学成非零但胜率持平、判据判无效（sha e8280e54…） |
| `residual_transformer_hist_ppo.onnx` | V4L5-3 | 96% | — | 对手历史输入（grid_v3h 64ch），有效响应但胜率持平、判据判无效（sha e99e4105…） |
| `residual_fusion.onnx` | 融合-shield | 60% | — | ❌ shield 退化 36pp，别用 |
| `rule_sniper_suppress.onnx` | L4 | **93%** | — | 最强单规则（本地），未单独上线 |
| `rule_rush.onnx`（`rule_based`） | L4 | 74% | 40% | L4 最强上线，未到涨分线 |
| 其余 5 个规则族（`aggressive/defend/noisy/turtle/`…） | L4 | 见规则族实验报告 | — | 存在克制环 |
| `bc_v3` / π_BC v3 | L1 | 40% | 28% | ❌ 强化抢点不转化，L1 废止 |
| `bc_v2` | L1 | 32% | — | BC 基线 |
| 1.16M 容量探针 | L3 | 0% | — | ❌ 容量无效（基线 20%） |

> 上面 V1 时代的 §二 表格（「当前没有已确认最好的模型」）已作废，仅留历史。

---

## 三、本地两两对打记录（唯一可信的相对强弱）

### V1-1 三候选对打（2026-12-17，各 30 场 mirrored-bo2）

| 对比 | A胜 | B胜 | 平 | 比分 | 结论 |
|---|---|---|---|---|---|
| 线B vs 线C | **0.40** | 0.13 | 0.47 | 41:27 | 线B 明显强 |
| 线B vs 线D | 0.00 | 0.00 | **1.00** | 40:40 | **行为完全一致** |
| 线C vs 线D | 0.13 | **0.40** | 0.47 | 27:41 | 线D 明显强 |

**排序**：线B ≈ 线D >> 线C。选线D（单模型，部署简单）。

### L1 交叉验证（各 30 场）

| 模型 | vs random | vs heuristic |
|---|---|---|
| 线B | 67% | 17% |
| 线C | 63% | 17% |
| 线D | 67% | 17% |

### 历史对打（旧数据）

| 对比 | 场次 | 结果 | 日期 |
|---|---|---|---|
| 线C vs 线A | 线上 5 + 本地 30 | 线C 0胜2平3负 / 本地线A 40% 线C 13% | 12-17 |
| 线C vs 线B | 线上 5 | 线C 0胜0平5负 | 12-17 |
| 线A vs 线B | 线上 6 + 本地 20/50/100 | 线上 2胜2平2负；本地线B 52-60% | 12-17 |

**注**：同模型对打 = 100% 平局（正常，决策完全相同）。线B vs 线D 全平说明两者行为一致，非评测 bug。

---

## 四、线上验真记录（练习赛 ranked:false）

| 模型 | 账号 | 场次 | W/D/L | win_rate | 备注 |
|---|---|---|---|---|---|
| `residual_fusion_ppo.onnx` | 714a | 25（5 对手×5） | 14/5/6 | **56.0%** | 首个过 50%；rating 811.8 不变 |
| `rule_based.onnx`（rush） | 714a | 25 | — | 40.0% | L4 最强，未到线 |
| `π_BC v3` | 714a | 同分段 | — | 28.0% | 本地 40%→线上 28% |
| `π_BC` | 714a | 同分段 | — | 28.0% | 本地 33% 是真的 |
| 线 A/B/C | 714 / 714a | 各 5 | 0/5 | 0% | 蹲坑，历史 |

⚠️ 全部为练习赛；714 封存未碰。

## 五、上传历史

| 日期 | 上传模型 | 账号 | 结果 |
|---|---|---|---|
| 12-17 | `baseline_grid_cnn.onnx` / `lineA/B/C_*` | 714 / 714a | 练习赛 0:49、vs 教师 0/5（历史） |
| 12-18 | `residual_fusion_ppo.onnx` 两槽 | 714a | HTTP 200、model_ready=true、sha256=本地；25 场 56.0% |

---

## 六、模型与训练 run 的对应

| 模型 | 训练 run | 配置 |
|---|---|---|
| `lineA_best.onnx` | `ppo_v2_grid_shape` | `configs/ppo_v2_grid_shape.yaml` |
| `lineB_assault/sniper.onnx` | `ppo_v2_split_shape` | `configs/ppo_v2_split_shape.yaml` |
| `lineC_best.onnx` | `ppo_v2_grid_objective` | `configs/ppo_v2_grid_objective.yaml` |
| 线D | `ppo_v2_grid_balanced` | `configs/ppo_v2_grid_balanced.yaml` |
| M4 | `ppo_local_m4_400` | `configs/ppo_local_m4_400.yaml` |
| `residual_fusion_ppo.onnx` / `residual_fusion.onnx` | 三段式融合训练 | `train/residual_train.py`（--stage all） |
| 6 规则族 | 手写 FSM→ONNX | `train/export_rule_based.py` |

---

## 七、维护纪律

- **产出新模型** → 在 §二 加一行，填来源和 L1 胜率（未测就写「未测」）
- **做完对打** → 在 §三 加一行
- **上传** → 在 §四 加一行，注明练习赛还是 ranked
- **V1 选完定版** → 在 §一 登记
- **废弃模型** → 状态改 ⚠️/❌，**不要删文件**（可能还要对比）

---

## 八、磁盘管理

- 每个 ONNX 约 1.1 MB，总共不到 10 MB，**不需要清理**
- 训练 run 目录（`train/runs/*/`）含 `.pt` 检查点，每个约 3-6 MB，可定期清理废弃的
- ⚠️ 课程要求上传模型 <10 MB，当前所有模型都远低于限制
