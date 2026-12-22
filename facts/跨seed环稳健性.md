# 跨 seed 环稳健性（V11Ln8-3）

> 任务号：V11Ln8-3（讲义 4.2 P21 ③ 跨随机条件轴）
> 真相源：`issues/V11Ln8-3-seed-robustness-task.md`
> 结论一句话：**65 人克制环不是 seed 假象——换 seed 后环仍在，且成员与三元环结构跨 seed 稳定；**
> **但环的「成员身份」有 7 人级别的漂移，且环内 58 个共有成员的环内占据度跨 seed 有 3–11pp 的漂移。**

---

## 0. 判据（开跑前锁定，未事后调）

来自任务书 §3：

| 判据 | 阈值 | 本卡实际执行 |
|---|---|---|
| 支配边（克） | n ≥ 20；a 克 b ⟺ `wilson_lo(a) > 0.5`；b 克 a ⟺ `wilson_hi(a) < 0.5`；否则无判定 | 与 V10Ln2-stage2 **逐字节一致**（复用同一 `build_edges` 语义） |
| 环存在 | 长度 ≥ 3 的 SCC 在 **≥ 2 个 seed** 下都出现 | 三个 seed 全部出现 → 成立 |
| 环稳定 | 最大 SCC 成员 **Jaccard ≥ 0.6** | 最小 0.8923 → 成立 |
| 三元环稳定 | 三元环集合 seed 间重叠（Jaccard）**≥ 0.5** | 最小 0.6761 → 成立 |

附加的**口径保真校验**（在跑数之前做）：用 seed=0 重跑子集若干对，与
`work/v10ln2_stage2/all.jsonl` 的既有记录逐位比对 W/D/L + Wilson CI，
**5/5 完全一致**（`fidelity_check.py`）。这保证本卡与 stage2 的唯一差异变量就是 seed。

---

## 1. 方法

- **口径**：`mirrored_bo2=False, swap_sides=False`，每对 20 场，`max_ticks=120`。
  在此口径下 `match_seed = seed + idx`，即**每场一张不同图**，换 seed = 换整批地图。
- **side 分配**：`(a, b)` 方向与 side 直接取自 stage2 既有记录，逐对一致 → 跨 seed 唯一变量是 seed。
- **数据来源**：
  - seed 0：`work/v10ln2_stage2/all.jsonl`（94 人全量 → 取子集内对）
  - seed 1 / seed 2：本卡新跑 `work/v11_seed_robust/{subset}/seed{1,2}/all.jsonl`
- **规模**：本卡**新跑 140,000 场**（ring65 三个 seed 各 41,600 场 + 阵营层 41,600 场 + top20 两子集各 2×3,800 场）；
  另复用 seed0 的 ring65 记录 41,600 场（`work/v10ln2_stage2/all.jsonl`），
  **合计分析 181,600 场**，纯 CPU。

### 1.1 子集口径的偏离与更正（重要）

任务书原文：「从 stage2 的 94 人里选**环内加权占据度 Top20**
（`work/v10ln2_stage2c/weighted_analysis.json` 的 `ranked_by_weighted_occupancy`）」。

逐字核对发现：JSON 里 `ranked_by_weighted_occupancy` 这个键是**全图**（95/94 人）
加权占据度榜，**不是**环内榜；真正的环内榜字段是同文件 `models[]` 里的
`weighted_occupancy_in_ring`。按字面取前 20：

| 读法 | 子集 | 其中属于 65 人环的 | seed0 诱导子图是否有环 |
|---|---|---|---|
| A 字面读法（`ranked_by_weighted_occupancy` 前 20） | 20 人 | **2 / 20** | **无环**（0 个长度≥3 SCC，0 个三元环） |
| B 忠实读法（环内加权占据度 Top20） | 20 人 | **20 / 20** | **无环**（0 个长度≥3 SCC，0 个三元环） |
| C 环成员全体（本卡补充的有效检验） | 65 人 | 65 / 65 | **有环**（1 个 65 人 SCC，153 个三元环） |

**读法 A 无法回答任务问题**：它的 20 人里只有 2 人在环内，子集在 seed 0 就没有环，
换 seed 也必然没有环——这是零信息量的检验。读法 B（真环内 Top20）同样在 seed 0 无环：
**65 人环不是任意 20 个环内成员都能撑出来的**，它需要 65 人全体闭合。

所以本卡除 A/B 两个子集外，**补跑了 C（65 人环成员全体，2080 对 × 3 seed）**，
用 C 作「环存在 / 环稳定 / 三元环稳定」的判定依据；A/B 仍保留，作为「子集规模不足以
支撑环」的独立证据。

---

## 2. 三 seed 对账（ring65 子集，2080 对/seed）

| 指标 | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| 模型数 / 对数 | 65 / 2080 | 65 / 2080 | 65 / 2080 |
| 总场次 | 41,600 | 41,600 | 41,600 |
| 支配边数 | 811 | 794 | 777 |
| 无判定对（CI 跨 0.5） | 1,269 | 1,286 | 1,303 |
| 长度≥3 的 SCC | 1 | 1 | 1 |
| **最大环长** | **65** | **65** | **58** |
| **三元环数** | **153** | **153** | **142** |
| 含平局的对 / 总平局 | 953 / 2,690 | 953 / 2,717 | 927 / 2,664 |
| wr_a 中位 | 0.400 | 0.400 | 0.400 |
| 环内边权中位（win_rate） | 0.842 | 0.800 | 0.842 |
| 边权 < 0.70 的边数 | 27 | 28 | 29 |
| 边权 < 0.60 的边数 | 19 | 21 | 21 |

### 2.1 跨 seed 重叠度

| 比较 | 最大 SCC 成员 Jaccard | 三元环集合 Jaccard | 边集 Jaccard |
|---|---|---|---|
| seed0 ↔ seed1 | **1.0000** | 0.8545 | 0.9222 |
| seed0 ↔ seed2 | **0.8923** | 0.6761 | 0.8551 |
| seed1 ↔ seed2 | **0.8923** | 0.7771 | 0.8996 |
| **最小值** | **0.8923** | **0.6761** | 0.8551 |

- 三个 seed 合起来共有 **58** 个环成员同时出现在三个 seed 的最大 SCC 里。
- seed2 的环从 65 人缩到 58 人（少 7 人），这 7 人在 seed2 的图里掉出了强连通分量
  （多为 0.5 附近的「小赢」边翻转，见 §4）。

---

## 3. 判定

| 判据 | 阈值 | 实测 | 结论 |
|---|---|---|---|
| 环存在（≥2 seed 出现长度≥3 SCC） | ≥ 2 个 seed | 3 / 3 个 seed | ✅ **成立** |
| 环稳定（最大 SCC 成员 Jaccard） | ≥ 0.6 | 最小 0.8923 | ✅ **稳定** |
| 三元环稳定（三元环集合重叠） | ≥ 0.5 | 最小 0.6761 | ✅ **稳定** |

### 最终判定：**环跨 seed 稳定**

**不是 seed 假象。** 任务书预期的最坏情形（换 seed 后环消失、克制环只是 seed 假象）
**没有发生**。环的存在性、成员构成、三元环拓扑三者都在三个独立地图批次下复现。

---

## 4. 但必须加的限定：环是「小赢撑起来」的，seed 敏感的是**强度**不是**存在性**

「环不稳」的反面不等于「环稳定就万事大吉」。数据里同时存在两个互相拉扯的事实：

**事实 A（存在性稳）**：三个 seed 下 65 人环都在，三元环都在（153/153/142）。

**事实 B（强度不稳）**：环内边权中位数只有 0.80–0.84，且每 seed 都有 19–21 条
边权 < 0.60 的「小赢边」——这些边是环的骨架，也是最容易被地图批次翻转的部分。
样本量决定了这点：n=20 时要 Wilson 下界 > 0.5，胜率必须 ≥ 15/20 = 0.75；
但 n=20 也让 0.5 附近的真实胜率有约 ±10pp 的噪声，于是**边本身就坐在判定边界上**。

逐个 seed 看 58 个共有成员的**环内占据度**（该成员在 SCC 内部克掉同伴的比例）：

| 成员 | seed0 | seed1 | seed2 | 跨 seed 漂移 |
|---|---|---|---|---|
| `tg__koth_probe_orbit5` | 0.281 | 0.250 | 0.175 | **10.6pp** |
| `tg__koth_probe_gr5` | 0.250 | 0.219 | 0.158 | **9.2pp** |
| `yolo2__best` | 0.375 | 0.375 | 0.456 | 8.1pp |
| `tg__koth_probe_lock3` | 0.328 | 0.359 | 0.404 | 7.5pp |
| `tg__v8l3-1_trinity_merge` | 0.328 | 0.375 | 0.404 | 7.5pp |
| `yolo__best__912164` | 0.484 | 0.500 | 0.544 | 5.9pp |
| `yolo__best` | 0.453 | 0.438 | 0.491 | 5.4pp |
| `yolo__latest__afa8c7` | 0.438 | 0.438 | 0.491 | 5.4pp |

同一模型在三个 seed 下的环内生态位可以差 3–11pp。**环的存在是稳的，环内的强弱排序是 seed 敏感的。**

---

## 5. 阵营层（side layer）—— 讲义 P21 ③ 的另一半

主口径 `swap_sides=False` 意味着 **A 恒占 side 0（绿）**：seed 层只换地图不换阵营。
要覆盖「跨随机条件」的阵营轴，必须额外跑一套**同图换边**的变体：
`run_side.py` 对每对在同样 20 张图上各打两次（A 绿 / A 橙），即 `a_side = idx % 2`、
`match_seed = seed + idx // 2`。

产物：`work/v11_seed_robust/ring65/side_seed0/`（逐对记录 + 逐场 per-map 明细，含每场
winner_side）。见 §6 的阵营层结论与报告。

---

## 6. 阵营层结论

阵营层（seed0，同图换边，2080 对 × 20 场 = 41,600 场）：

| 指标 | 值 |
|---|---|
| 支配边 / 无判定对 | 903 / 1,177 |
| 长度≥3 的 SCC | 1（**62 人**） |
| **三元环** | **163** |
| 绿方胜率（绿方视角） | **0.4288**（19,665 场） |
| 橙方胜率（橙方视角） | **0.4288**（21,935 场） |
| 阵营层边集 vs 主口径 seed0 边集 Jaccard | 0.6371（811 vs 903 条边） |
| 环内边权中位 | 0.889；边权 < 0.70 的边仅 9 条 |

**结论**：换边口径下环依然存在（62 人 SCC / 163 三元环），且绿橙两侧胜率**完全相等**——
该环境无阵营偏置，环不是靠「固定占边」撑起来的。换边比换地图扰动更大
（边集 Jaccard 0.637 vs seed 层的 0.855–0.922），但环的存在性没变（62/65 人仍在 SCC 内）。

---

## 7. 出处

| 产物 | sha256 | 说明 |
|---|---|---|
| `work/v11_seed_robust/seed1/all.jsonl` | `84b9714e14bea25af57993347584405a11a659645b927ced6655c3845ad7a0ec` | top20_literal 子集，seed1，190 对 |
| `work/v11_seed_robust/seed2/all.jsonl` | `e6e3c3a322524121cc6e5ddc74d277b3eed2cc86f51357c6333fee9de7d30c78` | top20_literal 子集，seed2，190 对 |
| `work/v11_seed_robust/top20_faithful/seed1/all.jsonl` | `99b66631a1207740dca4887d0a1bdc63c9cf3e5ecc9f8e4ec4eb32956e8eb258` | 环内 Top20，seed1，190 对 |
| `work/v11_seed_robust/top20_faithful/seed2/all.jsonl` | `7f10e440167fb09146e4f7d6dfb452ec4090fa12f7a4e5c1c46d4ae5b403b25c` | 环内 Top20，seed2，190 对 |
| `work/v11_seed_robust/ring65/seed1/all.jsonl` | `512630fd766911be71530e225566c74f277e35cf2b09e4d59cad6f3ce99ccb21` | 环成员全体，seed1，2080 对 |
| `work/v11_seed_robust/ring65/seed2/all.jsonl` | `1083067f1f8d97de67275d85a83f2cb1222b6a61ad43093744acb026ded90e8a` | 环成员全体，seed2，2080 对 |
| `work/v11_seed_robust/cross_seed_analysis.json` | `cc17c93688862eda38606dc7d299758ebeb020ee09bf4231b425e855bb41503f` | 三子集 × 三 seed 完整对账 |
| `work/v11_seed_robust/report_numbers.json` | `d5f35128c6ba21e58b7b8408a0ef11ae8485f26f580ec6a95724a53446cf61fb` | 报告用统计量 |
| `work/v11_seed_robust/ring65/side_seed0/all.jsonl` | `3b31094c9c3181b5ec3090ce4e40fee064a95b1804e2be81e78215c195480c80` | 阵营层（换边）seed0，2080 对 |
| `work/v11_seed_robust/side_analysis.json` | `39752c230a30ccd48be69e7113d68b80ce2271e7664a5c1e3974e77097403bd7` | 阵营层统计量 |
| `work/v11_seed_robust/ring_membership.json` | `d0874a5a96edc816fae183d6c7f347e625d80893887af249b61c35c1b709addc` | 65 人环成员名单 |
| `work/v11_seed_robust/subset_choice.json` | `47a7cf12aa597b0075c5ce33d8f4d52c7cd5f45fb92ecbc199459beb5b68ed2a` | 子集口径核对 |

脚本（全部在 `work/v11_seed_robust/`，未改 `work/v10ln2_stage2/ladder_full.py`）：
`run_seed.py`（换 seed 重跑）、`run_side.py`（阵营层换边）、`fidelity_check.py`（seed0 保真校验）、
`cross_seed_analysis.py` / `cross_seed_final.py`（对账）、`report_numbers.py`（统计量）、
`subset_choice.py`（子集口径核对）、`ring_check.py`（环复现核对）。

**数字带出处**：每个对局记录含 `a/b/wins_a/wins_b/draws/n/wr_a/wilson_lo/wilson_hi/seed/max_ticks`；
Wilson CI 按 `wilson(w,n,z=1.96)` 现场重算，与记录字段一致；逐对 JSON 在
`work/v11_seed_robust/<subset>/seed<N>/<a>__vs__<b>.json`。
