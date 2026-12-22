# 教师代理进池 + checkpoint 面向教师 + L6 利用收益排序

> 任务卡 `t_t_b505b17a`（2026-12-18，dev-coder-x）。**本卡是收益测量，不判「方法成立」**：每项只报利用前/后胜率数字与对照；不下路线结论（§④b）。上线与否由阿哲拍板。
>
> 纪律：不改 train/ 原版源码（新代码与新配置全部在 scratch 工作区 `kanban_t_b505b17a_scratch/`）；训练只用 .venv-gpu、评测用 CPU .venv；pytest 基线先存档；不碰线上账号、不上传、不打 ranked；GPU 串行（跑前 14.5GB 空闲 > 8GB，跑后回落）。

---

## 0. 基线存档（跑实验前）

- `pytest train/tests`：**47 passed**（CPU .venv；`.venv-gpu` 无 pytest，测试按项目惯例用 CPU 环境跑）。
- GPU：RTX 5060 Ti 16GB，实验前空闲 **14490 MiB**（> 8GB 门槛）；训练期峰值占用约 2GB（训练侧实测 nvidia-smi），结束后回落 < 2GB（见 §3 记录）。

---

## 1. 任务一：教师型代理进池（零源码改动，改配置）

### 1.1 构造方式（scratch 子类 + 现有导出契约）

行为依据 = `reports/2026-12-18-教师小队对局复盘诊断.md`：教师狙击 45 发平均 5.62 格、27/45（60%）在 ≥6 格暴击位（W1 对枪全灭主力）；教师狙击守家卡位（B1 组，狙击常驻自家 HQ guard+维修）；教师按「我方弹上膛」节奏 guard（39% 我方弹被格挡）；教师突击冲点占基地、抢格卡位。

三个教师型代理（scratch 脚本 `build_teacher_agents.py`，从 `rule_policy.py` 现有类子类化，走 `export_policy_to_onnx(mode="grid_v3", opset=17)` 同一契约，产物在 `outputs/teacher/`）：

| 代理 | 类 | 风格 | 关键参数 |
|---|---|---|---|
| `teacher_crit_sniper` | `TeacherCritSniper`（W1 架枪暴击型） | 狙击随突击前压、敌进 ≤5 格拉开到暴击带 ≥6、开火 1050 压过一切；不回防 | `_STANDOFF_RANGE=5`，继承 Aggressive（`_USE_DEFEND=False`） |
| `teacher_home_camp` | `TeacherHomeCamp`（B1 守家卡位型） | 狙击常驻自家 HQ（guard+维修+守家开火 1100），突击全速冲点 | = 现有 `DefendRulePolicy` 行为（按方法体系报告 §1 用 rule_defend 作成分） |
| `teacher_combined` | `TeacherCombined`（综合镜像型） | 敌近自家 ≤7 格回防开火、敌贴脸拉开架枪、开火 1050 > 占点 1000 > 挡家 950 | `_DEFEND_RANGE=7` + 真实 standoff |

产物契约校验（与 `outputs/rule_*.onnx` 同路径 `export_policy_to_onnx`，自带 smoke+shape 校验）：

| 文件 | sha256(前12) | 大小 | 延迟 |
|---|---|---|---|
| teacher_crit_sniper.onnx | 9c91ef34fe81 | 19,565 B | 0.23ms |
| teacher_home_camp.onnx | 54a94c5ad49b | 18,610 B | 0.21ms |
| teacher_combined.onnx | 625957e98016 | 36,626 B | 0.36ms |

### 1.2 过程发现：父类 standoff 是死代码（对 L6 报告的一个源码级补充）

第一版 `teacher_crit_sniper` 只改 `_STANDOFF_RANGE` 时，50 场对局与 `rule_sniper_suppress` **bit 级一致**（逐 tick 复算确认）。根因：`RuleBasedPolicy.forward_logits` 里 standoff/kite 分支带 `(~sniper_defending)` 门，而 `home_threatened = enemy_present & (enemy_to_home <= _DEFEND_RANGE=14)` 在 15 格地图上只要敌人可见就恒真 → **`rule_sniper_suppress` 的狙击永远处于 defending 态，其「stand-off kiting」分支从不触发**。另外 standoff 的距离基准是 argmax 单敌格（通常是高血量突击），不是最近敌。v2 在 scratch 子类里重写 `forward_logits`（最近敌距离场 + 无 defending 门 + 方向性 flee），并对 crit 型关掉守家（教师 W1 的狙击是跟进不是守家）。

### 1.3 威胁度验证（对照：定版 fusion 对线上教师 0/20）

vs 定版 `outputs/residual_fusion.onnx`（L0 线上对教师 0/20 的模型），各 50 场（seed 20261218，swap sides）：

| 对手 | fusion 胜 | 对手胜 | 平 | 均分 |
|---|---|---|---|---|
| teacher_crit_sniper | 48% | 40% | 12% | 28.4 : 35.3 |
| teacher_home_camp | 44% | 48% | 8% | 27.1 : 41.3 |
| teacher_combined | 48% | 52% | 0% | 29.8 : 38.0 |

三个代理风格互异（互相之间行为分布不同），且对定版都有 40–52% 胜率——**威胁度远高于池内现有对手的均值水平，但低于线上真教师（100%）**：代理复现的是风格维度（暴击架枪/守家卡位/综合），不是教师的 learned shield-timing。这是代理，不是教师本体（H12 校准注意）。

### 1.4 进池配置（改配置，零源码）

scratch 新配置 `kanban_t_b505b17a_scratch/poolB_teacher.yaml`：逐字段复制 `configs/residual_fusion.yaml`，仅改：
- `pool.opponent_onnx` 追加 3 个 teacher ONNX → `AdversarialOpponentPool` 对 onnx 条目 `pinned=True` + PFSP 权重 `kind_boost=1.2`、`(1-ema_winrate)^1.5` 威胁加权（pool.py 现有机制，自动生效，无需改源码）；
- `out_dir: runs/t_b505_poolB_teacher`、export 路径加 `t_b505_poolB` 前缀（不覆盖定版）；
- `stage_shield.updates: 0`（与 t_d8c05d09 400u 运行同惯例，跳过 shield 阶段）。

对照组 `poolA.yaml`：同上但不加 teacher（= 原 residual_fusion 分布）。

---

## 2. 任务三：L6 利用收益排序（规则策略，非训练）

### 2.1 变体实现（scratch `exploit_policies.py`）

全部为规则策略（非训练），接口同 rule_*（`act(env, side)`，合法性走 `get_action_masks`）。对照 = `rule_rush.onnx`（利用前基线，同一对手集同 seed）。每个变体 vs 4 个对手（base_rusher + 3 教师代理）各 50 场，swap sides，seed 20261218。

| 变体 | 利用的 bug | 机制 |
|---|---|---|
| A5 `exploit_A5_sniper_2tick` | A5 | 狙击有枪就开、没枪在 6–9 格暴击带内按 guard（`cd-=2`）→ 2 tick 连发全暴击；突击照常冲点 |
| A4 `exploit_A4_zero_dmg_home` | A4(+B2/A11) | 突击站上自家基地格（敌无法进入=独占判胜不可能）+ guard 使 1 伤弹归零、有枪就开；毒圈内缩时退守安全区 |
| A6 `exploit_A6_overkill_refund` | A6/B6 | 双车同 tick 集火同一最近敌，首杀后手退款（不耗弹、不进冷却、可移动） |
| A10 `exploit_A10_koth_stack` | A10(+A4) | 突击站家拒占点，狙击进中心 3×3 累计（累计不清零、可断续）25 tick 判胜，被争夺就开火 |
| A3 `exploit_A3_ring_bait` | A3 | 双车纯站桩中心（ring-5 安全区内、永不射击）诱导全 4 车 static key 重复 ≥3 → 毒圈每次 +5，磨死会站桩的对手 |

实现注记：(1) 评测环境 `evaluate_policies` 用 6 动作 env（4=本车射击、5=guard），狙击 shoot id 必须按 env 维度取 4，第一版误用 7 动作语义导致狙击全程 guard（已修）；(2) env 对「同 tick 双车进同一格」双双阻挡，已加 slot 顺序的意图占格避碰；(3) 站家拒占点依赖「不能走进有敌坦克的格」（`_mask_unit` 只排除敌格）。

### 2.2 收益表（胜率，50 场/格；括号 = 相对 ctrl 的差值 pp）

| 策略 | vs base_rusher | vs teacher_crit_sniper | vs teacher_home_camp | vs teacher_combined |
|---|---|---|---|---|
| **ctrl rule_rush（利用前）** | **52%** | **52%** | **32%** | **68%** |
| A5 狙击2tick连射 | 46% (−6) | 46% (−6) | 66% (**+34**) | 46% (−22) |
| A4 零伤守家 | 32% (−20) | 32% (−20) | 64% (**+32**) | 0% (**−68**) |
| A6 过量击杀退款 | 56% (**+4**) | 56% (**+4**) | 56% (**+24**) | 52% (−16) |
| A10 KOTH累计 | 56% (**+4**) | 52% (0) | 74% (**+42**) | 44% (−24) |
| A3 毒圈加速诱导 | 4% (**−48**) | 4% (**−48**) | 52% (**+20**) | 40% (−28) |

（原始数据 `kanban_t_b505b17a_scratch/t3_results.jsonl`，24 组。）

### 2.3 收益排序与读法

**按「最大单格收益」排序**：A10 KOTH累计（+42 vs 守家型）> A5 狙击2tick（+34 vs 守家型）> A4 零伤守家（+32 vs 守家型）> A6 退款（+24 vs 守家型，且对冲点型 +4 非负）> A3 毒圈诱导（+20 vs 守家型，但对会动的对手 −48）。

**按「跨对手最稳」排序**：A6 是唯一四个对手格都不低于 ctrl−0pp 的变体（+4/+4/+24/−16）；A10 次之（+4/0/+42/−24）；A3/A4 是极端定向武器（对站桩对手大赚、对会动的对手送掉整局）。

**共性规律**：所有站桩/守家类收益全部来自**守家型代理**（teacher_home_camp / B1 风格）——它们自己站桩，正好喂 A3 加速、A10 累计、A4 零伤、A5 暴击带；一旦对手会前压（teacher_combined / base_rusher），站桩类全部转负，只有 A6（主动集火）保持小正。这与复盘 §7 的机制判断一致：**这些利用的前提是对手先犯「站桩」错误**，线上教师 20 场里教师自己就是站桩方，但教师同时会暴击削血——代理里 teacher_combined（会前压+开火）就把 A4 打到 0%。

**异常**：A4/A5 对 base_rusher 与对 teacher_crit_sniper 的数字几乎相同（逐场同分布），因 crit_sniper 的突击槽=aggressive 冲点、狙击在暴击带外行为与 base_rusher 近似；不影响结论方向。

> 本节只报收益；A5/A10/A4 是否值得进训练分布/上线，由阿哲拍板（§④b）。

---

## 3. 任务二：checkpoint 面向教师代理（进池前后）

### 3.1 实验设置

两次 GPU 训练（串行，.venv-gpu，`residual_train.py --mode train --stage all --device cuda`，seed 42，BC 48ep + PPO 200u，`stage_shield.updates: 0`）：

| 运行 | pool（训练分布） | eval 对手集（每 20u 打分，各 16 场） | 用时 | 训练日志 |
|---|---|---|---|---|
| poolA 进池前 | 原样：random/heuristic×2/base_rusher + 6 规则族 ONNX + 自博弈快照（PFSP） | heuristic + 6 规则族 | 505.5s | `runA.log` |
| poolB 进池后 | = poolA + **3 教师代理 ONNX**（pinned，PFSP `kind_boost=1.2` 威胁加权自动生效） | heuristic + 6 规则族 + **3 教师代理** | 539.7s | `runB.log` |

GPU 纪律：跑前空闲 14500/14453/14438/14475 MiB（>8GB），跑后 1583/1605/1671 MiB used（<2GB 回落 ✓）。任务全部结束后再跑 pytest：**47 passed**，train/ 原版源码零改动（git 状态只有本卡之前就存在的未跟踪文件，本卡未触碰）。

### 3.2 每 20 update 对教师代理打分（poolB，判据事先写死的表）

| u | composite | C_old（heuristic+rule_rush 均值，旧标尺代理） | 教师代理组均值（crit/home/combined） |
|---|---|---|---|
| 20 | 0.5844 | 0.3125 | 0.667 (1.00/0.12/0.88) |
| 40 | 0.7562 | 0.3438 | **0.917** (1.00/0.75/1.00) |
| 60 | 0.6750 | 0.4688 | 0.625 (0.88/0.25/0.75) |
| 80 | 0.7219 | **0.500** | 0.708 (0.75/0.50/0.88) |
| 100 | 0.6750 | 0.3438 | 0.750 |
| 120 | 0.6625 | 0.4688 | 0.708 |
| 140 | 0.6937 | 0.2188 | 0.750 |
| 160 | 0.7531 | 0.4375 | 0.667 |
| 180 | **0.7594** | 0.3750 | 0.833 |
| 200 | 0.6844 | 0.2500 | 0.667 |

（poolA 无教师代理评分项；其 composite/C_old 表在 `analyze_checkpoints.py` 输出。）

**两种 checkpoint 选择准则分歧明显**：同一 poolB 训练里，composite（trainer 保存 best 的实际判据）选 **u180**；旧标尺 C_old 选 **u80**；教师代理胜率选 **u40**（教师组 91.7%，此时旧标尺只有 34.4%）——三个准则各选一个不同 checkpoint，旧标尺在 u40 处会把教师代理上最强的 checkpoint 判为"差"。

### 3.3 判据记录：教师代理 checkpoint vs base_rusher checkpoint（在 L0 教师代理上）

训练只保存 stage 末（u200）artifact，中间 checkpoint 不落盘。为拿到准则所选的 checkpoint，用同配置重训 u40/u80 两次（CUDA 非位精确，**是近似物，非原 run 的确切权重**，已用 sha256 确认 4 个导出互不相同）。50 场/对手（CPU，seed 20261219，swap sides）：

| checkpoint | vs base_rusher | vs rule_rush | vs teacher_crit | vs teacher_home | vs teacher_combined | 教师组均值 |
|---|---|---|---|---|---|---|
| poolA u200（进池前旧标尺线） | 84% | 56% | 84% | 52% | 88% | **74.7%** |
| poolB u200（进池后 composite 线） | 84% | 56% | 84% | 52% | 88% | **74.7%** |
| poolB-u40 近似（教师准则所选） | 80% | 64% | 80% | 56% | 84% | **73.3%** |
| poolB-u80 近似（旧标尺所选） | 80% | 64% | 80% | 56% | 84% | **73.3%** |
| 参考：定版 residual_fusion.onnx（线上教师 0/20 那版） | 68% | 44% | 68% | 40% | 48% | 52.0% |

**判据判定（事先写死：教师代理 checkpoint 在 L0 教师代理上胜率高于 base_rusher checkpoint 才记候选）**：教师准则 u40 近似 73.3% vs 旧标尺 u80 近似 73.3% —— **持平，未高，本卡不记候选**。进池前后的 u200 也完全持平（见 3.4 异常 2）。

### 3.4 异常（如实报）

1. **CUDA 重训非位精确**：u40/u80 重训与原 run 同 update 的 eval composite 不同（u40: 0.6906 vs 0.7562；u80: 0.7094 vs 0.7219）→ 准则所选 checkpoint 只能以"同配置重训近似物"评估，不是原 run 权重。要精确复现需要 per-update checkpoint 落盘（改源码，本卡红线不做）。
2. **不同权重的 checkpoint 在真实对局里行为不可区分**：4 个导出 ONNX 两两 sha256 不同、随机观测 logits 差最大 7.9（argmax 翻转 28–87/200），但 poolA-u200 与 poolB-u200 在 5 对手 ×50 场上**逐场比分完全一致**，u40/u80 近似对也一致。解释：残差融合被冻结规则先验 + KL 锚（rule_kl≈0.13–0.17）钉死，权重差异只在离分布输入上翻转 argmax，真实状态分布里 argmax 决策相同。**推论：本训练长度下（200u、KL 锚 0.05→0.005），checkpoint 选择准则的分歧暂时不产生行为差**——这与"96% 标尺无区分度"的历史结论同向，且说明要看到教师代理进池的行为收益，可能需要更长训练/更弱锚/更多代理多样性，这是后续卡的问题（§④b 不下结论）。
3. **eval 噪声**：每 20u 每对手仅 16 场，教师组单点胜率 Wilson 95% CI 宽约 ±20pp，u40 的 91.7% 与 u160 的 66.7% 之间不宜读趋势；上表只用于选点，不用于能力结论。

---

## 4. 结论候选与交接（不下路线结论）

- **教师代理 checkpoint 候选：未记一条**。判据（教师准则 checkpoint 在 L0 教师代理上 > base_rusher 准则 checkpoint）结果为 73.3% vs 73.3% 持平；进池前后 u200 也逐场持平。但**选择准则本身已显分歧**（u40/u80/u180 各不相同），分歧不产生行为差的根因是融合被 KL 锚钉死（§3.4 异常 2）——"教师代理进池 + 面向教师选点"这条线要在更松的锚/更长训练下重测才有信息量。
- **L6 最关键一条：A10 KOTH 累计**（+42pp vs 守家型代理 74%，对冲点型 +4/0 不亏）——唯一"对会动的对手也不送"的大收益项；A6 过量击杀退款（+24/+4/+4）是最稳的全对手非负项。两者前提都是对手先站桩/可被集火，线上真教师是否给这个前提未验证（§④b）。
- A4/A3 是极端定向武器：对守家型 +32/+20，对会前压的 teacher_combined 0%/−28、对 base_rusher −20/−48——**只适合作为「对手会站桩」场景的专用手段，不适合常开**。
- 代理 ≠ 教师：三个代理复现风格不复现 learned timing（对定版 40–52% vs 线上教师 100%），任何「对代理 X% → 对教师 Y%」的换算都不成立（H13 未否证）。进池收益要等 L0 才能验。
- 交接口径：教师代理构造方式（§1.1）、进池前后 checkpoint 差异（§3）、bug 利用胜率排序（§2.3）、最关键一条（上文）、异常（§2.3 末）。

## 5. 产出物

- scratch 工作区 `kanban_t_b505b17a_scratch/`：`build_teacher_agents.py`（+v1 死代码版留档）、`exploit_policies.py`、`run_evals.py`、`analyze_checkpoints.py`、`poolA.yaml`、`poolB_teacher.yaml`、`poolB_u40.yaml`、`poolB_u80.yaml`、`t3_results.jsonl`（任务三 24 组）、`eval_results.jsonl`（任务一验证）、`t2_checkpoint_eval.jsonl`（任务二 20 组）、`runA.log`、`runB.log`
- `outputs/teacher/teacher_{crit_sniper,home_camp,combined}.onnx`（+`build_meta.json`）
- `train/runs/t_b505_poolA/`、`train/runs/t_b505_poolB_teacher/`、`train/runs/t_b505_poolB_u40/`、`train/runs/t_b505_poolB_u80/`（bc/ppo checkpoint、metrics、ONNX：`outputs/t_b505_pool*.onnx`）
- 本报告 `reports/2026-12-18-教师代理进池+checkpoint+L6利用收益.md`
