# V11Ln8-2 · 把「强」拆三层测：抗剥削 / 长期存活审计

- **任务号**：V11Ln8-2
- **执行者**：dev-coder-x
- **优先级**：高
- **计算资源**：本机 CPU（用户 2026-12-22 授权可用本机）
- **性质**：只读分析（复用现有矩阵数据 + 本地对打），不碰线上账号

## 背景

四份材料综合结论：**`mixed_bc` 只在「池平均收益」这层最强，另外两层——抗剥削（exploitability）和长期存活（α-Rank/Top Cycle）——从未测过**。文献 `[2208.05083]` 已知"强策略被专门对抗策略灾难性失败"；`[2312.03121]` 指出 Elo/BT 隐含传递性且可被 cloning 操纵，maximal lotteries 能识别博弈论循环。

**核心问题**：环内 65 个模型里，抗剥削最强的可能是另一个——单一胜率排序掩盖了这个信息。

## 数据（现成）

- Ln2 95 人矩阵：`work/v10ln2_stage2c/weighted_graph.json`（2163 支配边）+ `weighted_analysis.json`（环成员/占据度/三元环）
- 逐对记录：`~/tankgo/ladder/out_stage2/all.jsonl`（4371 对）+ `out_stage2b/`（94 对）
- mixed_bc / ab3f / 环内 Top5 清单：`weighted_analysis.json` 的 `ranked_by_weighted_occupancy`
- 本机 ONNX：`work/v10ln2_stage2c/` 有分析脚本；服务器 `~/tankgo/ladder/models/` 有全部模型

## 三件任务

### 1. 抗剥削（exploitability）审计
- 对 `mixed_bc`、ab3f_distill_bc、环内加权占据度 Top5，各算：
  - **population exploitability (PE)**：用现有 95 人池，看每个模型被池内最佳响应（BR）打到多少——从矩阵直接读"谁克它最多、最狠"
  - **外部 BR 最高胜率**：若现有池内有某模型对目标胜率显著>50%（Wilson 下界>0.5），记录该 BR 与目标、胜率、n
  - **within-ring vs 全池**：区分"被环内克"和"被环外克"
- 输出 `facts/三层强度-抗剥削.md`：每个目标的三类读数 + 谁是最强 BR + 与池平均排名的对比（找出"池平均强但可被剥削"的模型）

### 2. 长期存活（α-Rank / Top Cycle / Uncovered Set）
- 用 95 人支配图（2163 边）算：
  - **α-Rank 稳态分布**（若实现成本高，用简化的 Markov 稳态：转移概率按 win_rate 归一）——给出每个模型的稳态质量排名
  - **Top Cycle / 支配图 SCC 的 top set**：找出"不被任何环外模型克"的集合
  - **与池平均排名的 Spearman ρ**：看两种排名差多少
- 输出 `facts/三层强度-长期存活.md`：稳态分布 top10 + Top Cycle 成员 + 与池平均/Copeland 的 ρ

### 3. 三层对照报告
- `reports/2026-12-22-V11Ln8-2-三层强度.md`：
  - 一张表：每个目标模型 × 三层读数（池平均 / 抗剥削 / 长期存活）
  - **核心发现**：哪个模型在"池平均"强但"抗剥削"弱？哪个模型在三层都强？
  - **对 mixed_bc 的判定**：它是不是真的"准全能"，还是只是"池平均强"？
  - 方法与局限（α-Rank 用的是简化版还是完整版，说清楚）

## 硬约束

1. 只读现有矩阵 + 本地评测，不登录、不上传、不打线上、不碰 714/714a/714b。
2. 不改判据（n≥20、Wilson、win_rate decided 分母）。
3. 数字带出处（哪对记录 + n + Wilson CI）。
4. 若 α-Rank 完整实现困难，用简化 Markov 稳态并**如实标注**，不要假称完整 α-Rank。
5. 不改他人产物，新产物落 `work/v11_three_tiers/` + `facts/` + `reports/`。
6. 负结果也算结论（若三层排名一致，明说"没发现被掩盖的模型"）。

## 交接摘要

```
1. 抗剥削审计: __ 个目标，最强 BR = __ 打 __ 胜率 __
2. 池平均强但抗剥削弱: __（列出模型）
3. 长期存活: α-Rank/稳态 top5 __ / Top Cycle 成员 __
4. 三层排名 Spearman ρ: __
5. mixed_bc 判定: 真准全能 / 只是池平均强 → __
6. 产物路径 + sha256
7. 异常/偏离
```
