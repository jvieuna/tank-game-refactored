# V10Ln2-stage2b · 补 mixed_bc 进天梯并重算克制环 — 交付卡

- **任务号**：V10Ln2-stage2b
- **执行者**：dev-coder-x
- **运行时间（服务器 UTC）**：2026-12-22 04:52 → 04:53（补赛 94 对墙钟 **81s**）
- **服务器**：`<SERVER>:20002`，纯 CPU（`CUDA_VISIBLE_DEVICES=""`，torch 4 线程），GPU 未用
- **口径**：`mirrored_bo2=False, swap_sides=False`，每场一张不同图；每对 20 场；seed 0；max_ticks 120
- **命令**：`python3 stage2b_supplement.py --mode matched --out out_stage2b --matches 20 --seed 0 --max-ticks 120`
  （脚本 `import` 原 `ladder_full.py` 的 `run_pair`，**原脚本一字未改**）

---

## 0. ⚠️ 首要发现：mixed_bc 早已在 stage2 矩阵里（同字节别名）

任务书前提「mixed_bc 没进过线清单」**与实测不符**：

| 项 | 实测 |
|---|---|
| `~/tankgo/v10ln1/models/mixed_bc.onnx` sha256 | `68af967ebccad36d15a83b3650c8a906dac31746834aa6a1781d69a9c9c6346a`（sha12 `68af967ebcca` ✅ 与任务书期望一致） |
| `~/tankgo/ladder/models/tg__bc_best__68af96.onnx` sha256 | **完全相同**（`cmp` 逐字节比对通过，1,103,676 B 两文件一致） |
| 该别名在 `qualified.tsv` 中 | 第 17 行（`index 16`），**已在 stage2 的 94 人矩阵内** |
| 该别名在 stage2 的位置 | **Copeland 第 1/94**（克 81 / 被克 0 / Copeland 81）——即 stage2 分析 §4 榜首 |

**含义**：`mixed_bc` 与 `tg__bc_best__68af96` 是同一个模型文件，只是 `qualified.tsv` 用的是
`tg__bc_best__68af96` 这个名字。所谓"补赛"本质是**同一个权重在矩阵里出现第二次**。

**本卡仍然按任务书完整执行了 94 对补赛并重算了 95 人矩阵**，同时给出「去重后应复现 stage2」的硬核对
（见 §3），两条路都给出可复现数字。

---

## 1. 补赛完成情况

| 指标 | 数值 |
|---|---|
| 补赛对数 | **94 / 94**（成功 94，失败 0） |
| 每对样本量 | 全部 n=20（满足 n≥20 门槛） |
| 口径不符的记录 | **0**（n≠20 / seed≠0 / max_ticks≠120 一条都没有） |
| 总对局数 | 1880（94 × 20） |
| mixed_bc 总战绩 | **1569 胜 / 246 负 / 65 平**（胜率 83.5%） |
| 墙钟 | 81s（0.86s/对，远快于预估 6 分钟） |
| sha12 核对 | `68af967ebcca` ✅ 与任务书期望一致，未触发 ABORT |

### 1.1 逐对一致性硬核对（补赛 vs stage2 别名行）

补赛按 `matched` 口径执行：把 `mixed_bc` 插在别名之后，使它在**每一对里的 side 分配与
stage2 中别名完全一致**（别名之前的对手 → stage2 是 `(X, 别名)`，这里同样 `(X, mixed_bc)`；
别名之后的对手 → stage2 是 `(别名, X)`，这里同样 `(mixed_bc, X)`）。

**结果：93 个共享对手，逐对 W/D/L + side 分配 93/93 完全一致，0 处不符。**

出处：`out_stage2b/<a>__vs__<b>.json` 对 `out_stage2/<a>__vs__<b>.json`（`verify_stage2b.py` 输出）。

### 1.2 side 分配敏感性

另跑了一套 `green` 变体（`mixed_bc` 恒为 a / 恒占 side 0）作对照：
**93 个共享对手中 W/D/L 相同 = 93/93，不同 = 0**；汇总战绩两套完全相同（1569/246/65）。
→ 本卡结论对 side 分配**不敏感**，不是"换个位置就换结论"的脆弱结果。

### 1.3 确定性自检

用 `mixed_bc` 重跑 stage2 已有的一对 `ab3f_distill_bc vs tg__bc_best__68af96`：
stage2 记录 4/13/3，重跑 4/13/3，**逐位一致**（该评测器同 seed 下确定性）。

---

## 2. 合并后 95 人矩阵

| 指标 | 94 人（stage2 原） | **95 人（补 mixed_bc）** | 变化 |
|---|---|---|---|
| 模型数 N | 94 | **95** | +1 |
| 对数 | 4371 | **4465**（4371 + 94，缺 0，无重复对） | +94 |
| 总对局数 | 87420 | **89300** | +1880 |
| 判定为支配边 | 2035 | **2117** | +82 |
| 无判定对 | 2336 | **2348** | +12 |
| 支配边密度 | 46.6% | **47.4%** | +0.8pp |
| SCC 总数（含单点） | 30 | **31** | +1 |
| 长度 ≥3 的 SCC（克制环） | 1 | **1** | 不变 |
| 最大环长 | 65 | **65** | 不变 |
| 三元环 | 153 | **153** | 不变 |
| 克所有人（out-deg = N-1） | 0 | **0** | 不变 |
| 被所有人克 | 0 | **0** | 不变 |

**环结构变化：无。** 新增的 65 人强连通大环成员与 stage2 完全一致（mixed_bc **不在**环内）。

---

## 3. 去重矩阵 = 完全复现 stage2（"补赛未引入新信息"的硬证明）

把 `mixed_bc` 与别名合并为一个节点（剔除 93 对重复 + 1 对自打）后重算：

| 指标 | 去重矩阵实测 | stage2 原分析 | 一致 |
|---|---|---|---|
| N / 对数 | 94 / 4371 | 94 / 4371 | ✅ |
| 支配边 | 2035 | 2035 | ✅ |
| 无判定对 | 2336 | 2336 | ✅ |
| 支配边密度 | 46.6% | 46.6% | ✅ |
| SCC 总数 | 30 | 30 | ✅ |
| 长度≥3 的环 / 最大环长 | 1 / 65 | 1 / 65 | ✅ |
| 三元环 | 153 | 153 | ✅ |
| 克所有人 / 被所有人克 | 0 / 0 | 0 / 0 | ✅ |

→ **完全复现**。证明 94 对补赛没有给矩阵带来任何新的支配关系信息；
95 人版与 94 人版的唯一差别就是多了一个"同权重分身节点"。

---

## 4. mixed_bc 在环里的位置

| 指标 | mixed_bc | 别名 `tg__bc_best__68af96` | `ab3f_distill_bc` |
|---|---|---|---|
| 克对手数 | **81**（86.2%） | 82（87.2%） | 73（77.7%） |
| 被克数 | **1** | 0 | 2 |
| 无判定对 | 12 | — | — |
| Copeland | **80** | 82 | 71 |
| Copeland 排名 | **第 2 / 95** | 第 1 / 95 | 第 5 / 95 |
| 环内占据度 | **0.0%** | 0.0% | 0.0% |
| 在 65 人大环内 | **否**（环外） | 否 | 否 |
| 打到环数/总环数 | 1/1 | 1/1 | 1/1 |

**mixed_bc 不在克制环内**，与它的别名同侧：靠显著胜率压住环外绝大多数模型，但吃不下环内 65 人。

- 唯一"被克"项 = 与别名的自打对（`mixed_bc vs tg__bc_best__68af96` = **0/0/20 全平**，
  n=20，Wilson CI[0.000, 0.161]）——同权重自打必然全平，**不是能力劣势**，只是自打边在
  判据下无方向（CI 下界 ≤ 0.5）。除自打对之外，mixed_bc **没有任何模型能显著克它**。
- 因新增 mixed_bc，**82 个模型的 Copeland 发生变化**：81 个真对手各降 1
  （被 mixed_bc 克的对手各 +1 被克），其中包括 stage1 榜首 `yolo__latest__afa8c7`
  （Copeland 1 → 0）；另 1 个是**别名自身 Copeland 升 1**（81 → 82）——
  因为自打对被判为"别名克 mixed_bc"，给别名记了 1 次克。mixed_bc 自身
  Copeland = 80（克 81 − 被克 1）。
  即：mixed_bc 在 95 人矩阵里的净效果 = 对 81 个对手各压 1、对别名反向压 1。

### 4.1 mixed_bc vs ab3f_distill_bc（两个蒸馏克制手谁更强）

直接对局（`out_stage2b/ab3f_distill_bc__vs__mixed_bc.json`）：
- **mixed_bc 视角 13 胜 / 4 负 / 3 平，n=20，胜率 65.0%，Wilson CI[0.433, 0.819]**
- 锁定判据口径（记录 CI 判方向）→ **mixed_bc 克 ab3f_distill_bc**
- 敏感性标注（按 mixed_bc 自己算的 CI 口径）→ **无判定**（CI 跨 0.5）

**结论：mixed_bc 明显强于 ab3f_distill_bc**（Copeland 80 vs 71；直接对局 65% vs 20% 反向视角，
CI 上界 0.819 远高于 0.5）。唯一例外是 ab3f_distill_bc 在 94 人矩阵里被**别名**克过
（`ab3f_distill_bc vs tg__bc_best__68af96` = ab3f 4/13/3，n=20，ab3f 胜率 20%，
Wilson CI[0.081, 0.416]），这正是 mixed_bc 同一权重的成绩。

---

## 5. 全能假设检验

**Ln2 假设「全能模型 = 占据克制环所有生态位」→ 仍否证。**

- 锁定判据：存在 out-degree = 94 **且** 打到全部 1 个长度≥3 的 SCC 至少一员 → 成立；否则否证。
- 克所有人（out-degree=94）的模型数：**0**（最高是别名 82/94，mixed_bc 81/94）
- 打到全部环的模型数（环数=1）：**95**（只有 1 个环，此条件对所有模型平凡成立）
- 两者都满足（全能模型）：**0**

结论未变，且**不因补赛而动摇**：补赛新增的是同权重分身，既没有引入"克所有人"的模型，
也没有改变环结构（最大环长 65、三元环 153 均不变）。

---

## 6. stage1 ↔ stage2 Copeland ρ 变化

| 矩阵 | Spearman ρ(stage1 最好胜率, Copeland) | n |
|---|---|---|
| 94 人（stage2 原口径） | 0.485310 | 90 |
| **95 人（补 mixed_bc）** | **0.485148** | 90 |

变化 = **-0.00016**，实质不变（新增节点在 stage1_summary.md 中无成绩，未进入相关计算）。

stage1 前 5 名在 95 人矩阵里的 Copeland 排名（与 94 人版同序，名次 +1 因总人数变）：
- `yolo__latest__afa8c7`：stage1 95.0% → 第 44/95（克 28/被克 28，Copeland 0）
- `tg__u1500`：90.0% → 第 47/95（Copeland -5）
- `tg__u1400`：90.0% → 第 45/95（Copeland -3）
- `tg__best__28cc37`：90.0% → 第 18/95（Copeland 29）
- `yolo2__best`：90.0% → 第 35/95（Copeland 6）

背景（不换算）：mixed_bc 本地 teacher_faithful 78%→96% 是本地尺子，与线上口径不可比，
**未用于任何换算**；它也不在 `out_stage1/stage1_summary.md` 中，故不参与 ρ 计算。

---

## 7. 产物路径 + sha256

服务器根：`~/tankgo/`（`~` = 执行用户 home）

| 产物 | 路径 | 大小 | sha256 |
|---|---|---|---|
| 补赛逐对记录 | `ladder/out_stage2b/all.jsonl` | 27,572 B | `43f9bbcde148c47e4d6b9f991fbe05dcca0976f7edf321125a83135b068e5f2d` |
| 克制环分析（95 人） | `ladder/out_stage2b/克制环分析-补mixed.md` | 7,510 B | `562a12217f7f74bcb3ad5c79ce638de2781f4354fe7c09ebc39438e90fa19c73` |
| 机器可读汇总 | `ladder/out_stage2b/cycle_analysis_stage2b.json` | 22,594 B | `630441764f414d9ed11d987b0daa526ae395ce42cdbf5a3afbb21b18ee1d22c5` |
| side 敏感性对照（green） | `ladder/out_stage2b_green/all.jsonl` | 27,543 B | `bd1f9fee4216b405f1dd54a9ee3ad1fb7560bdf0a4f960f7c52e1146e1e91cac` |
| 补赛脚本 | `v10ln2_stage2b/stage2b_supplement.py` | — | — |
| 分析脚本 | `v10ln2_stage2b/analyze_stage2b.py` | — | — |
| 核对脚本 | `v10ln2_stage2b/verify_stage2b.py` / `final_check.py` / `mixed_bc_detail2.py` | — | — |

逐对明细：`ladder/out_stage2b/<a>__vs__<b>.json` 共 94 个。
本机副本：`tank-game/work/v10ln2_stage2b/`（all.jsonl / cycle_analysis_stage2b.json /
mixed_bc_detail.txt / 全部脚本）+ `tank-game/work/v10ln2_stage2/克制环分析-补mixed.md`
（本机副本 sha256 与服务器逐位一致，已核对）。

---

## 8. 异常 / 偏离 / 局限

1. **前提修正（最重要）**：任务书称 mixed_bc 未进过线清单，实测它**已在** stage2 矩阵内，
   别名 `tg__bc_best__68af96`，且两文件逐字节相同（`cmp` 通过）。已在 §0 如实登记，
   并补做去重复现核对（§3）证明补赛无新增信息。
2. **side 分配处理（主动决定）**：同一对 (X, Y) 换边会改变 side 分配，可能改变结果。
   为让 95 人矩阵里 mixed_bc 的边与它别名在 stage2 的边**逐对可比**，补赛按 `matched`
   口径复刻了别名的 side 位置；同时另跑 `green` 变体验证结论对 side 分配不敏感
   （93/93 一致）。口径未事后调整。
3. **Wilson CI 方向口径**：锁定判据用的是**记录里 side a 的 CI**。有平局时两侧 CI 互非镜像，
   故"按自己 CI 判"可能与锁定判据分歧——本卡发现 **4 对**分歧
   （`ab3f_distill_bc`、`tg__bc_best__01b3e0`、`tg__bc_best__3235c9`、`tg__bc_best__36cbf8`，
   锁定判据判 mixed_bc 克 / self-CI 判无判定）。**一律以锁定判据为准**，分歧已逐条列出。
4. **自打对的处理**：mixed_bc 与别名同权重自打必然 20 场全平，该对在锁定判据下无方向
   （CI 下界 ≤ 0.5），使 mixed_bc 记 1 次"被克"。这**不是**能力劣势，
   报告中已逐处标注，勿误读为"有人克 mixed_bc"。
5. **负结果照实报**：mixed_bc 的补赛**没有**给 Ln2 全能假设带来任何反证方向的证据；
   环结构（三元环 153、最大环长 65）与 stage2 完全一致，未出现新环或环扩张。
6. **资源纪律**：全程纯 CPU（`CUDA_VISIBLE_DEVICES=""`，torch 4 线程），未碰 GPU；
   未重跑已有 4371 对；未改 `ladder_full.py`（新脚本放 `~/tankgo/v10ln2_stage2b/`）；
   未碰线上账号 / 714a / 714b / 714 / collector；凭据仅运行时读取，未入任何文档。
7. **未 commit / 未 push**：全部产物落在 `work/` 与服务器 `~/tankgo/` 下，按红线未做 git 操作。

---

## 9. 交接摘要（对照任务书模板）

```
1. 补赛完成: 94 / 94 对，sha12 核对 通过（68af967ebcca）
2. 合并后 95 人矩阵: 4465 对（缺 0），支配边 2117 条（密度 47.4%）
3. 环结构: SCC 31 / 最大环长 65 / 三元环 153（与 94 人比变化：SCC +1，环数/环长/三元环均不变）
4. mixed_bc 位置: 克 81 / 被克 1（仅自打对）/ 无判定 12 / Copeland 80 / 环内占据度 0.0% /
   SCC 单点（环外，第 2/95）
5. mixed_bc vs ab3f_distill_bc: mixed_bc 明显更强（Copeland 80 vs 71；直接对局 13/4/3,
   n=20, 胜率 65.0%, Wilson CI[0.433,0.819] → 锁定判据判 mixed_bc 克）
6. 全能假设: 仍否证（克所有人 0 个；环结构不变）
7. 产物路径 + sha256: 见 §7（服务器 ~/tankgo/ladder/out_stage2b/ + 本机 work/v10ln2_stage2b/）
8. 异常/偏离: 前提修正——mixed_bc 早已在 stage2 矩阵内（同字节别名 tg__bc_best__68af96，
   Copeland 第 1/94）；去重后完全复现 stage2；side 敏感性 93/93 一致；Wilson 方向口径
   4 对分歧已标注；自打对 1 次"被克"非能力劣势
```
