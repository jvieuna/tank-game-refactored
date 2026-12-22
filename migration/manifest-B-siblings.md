# V13-清单B · 兄弟项目可复用产物清单（只读盘点）

- **任务号**：V13-清单B
- **性质**：**只读**。本次盘点**未移动、未删除、未重命名任何文件**（全部操作为 `os.walk` + `sha256` 读取）。
- **盘点范围**：`` 下 `tank-game-codex` / `tank-game-yolo` / `tank-game-yolo2` / `tank-game-yolo3`
- **去重口径**：**按完整 sha256**（256 位全量）比对 `tank-game/` 现有资产；**不按文件名、不按路径前缀**。这正是此前 `mixed_bc` vs `tg__bc_best__68af96` 同权重不同名那类坑的防线。
- **扫描口径**：排除依赖/构建缓存目录（`.cache` / `.venv` / `.venv-gpu` / `venv` / `.tmp` / `__pycache__` / `node_modules` / `site-packages` / `.git`），只盘项目自身内容。
- **判断层纪律**：兄弟项目的 `DEVLOG.md` / `HYPOTHESES.md` / `CONVENTIONS.md` / `PLAN.md` / `work/` 方法与配置 **只统计大小，不入清单细节，不搬**。
- **凭据纪律**：本文不含任何账号密码/凭据；兄弟项目里出现的服务器账号行一律按脱敏占位处理，不复制。

---

## 0. 交接摘要（先看这里）

```
1. 四项目可复用 ONNX: 43 个（去重后 43 个 —— 四项目之间零重复，43 个权重 sha 互不相同）
   其中 13 个「推荐搬」+ 10 个「可选」+ 20 个「不搬」（低分/冒烟/同实验 latest 冗余）
2. 可复用事实文件: 20 个（另有 77 个已逐字节存在于 tank-game，不需搬）
3. 可复用数据: 107.32 MB（1,129 个文件，全部与 tank-game 现有 data 无 sha256 重复）
4. 与 tank-game 重复(免搬): 84 个 ONNX + 77 个事实文件 + 174 个数据文件
5. 遗留历史总大小: 300.88 MB（去依赖缓存后的项目内容）；含依赖缓存的原始体积 4,586.88 MB
6. 清单路径: tank-game/migration/manifest-B-siblings.md
```

**关键结论（先看这三条）**

1. **codex 的模型资产几乎全在 tank-game 里了**：92 个唯一权重里 83 个 sha256 完全相同（`outputs/` 全套 rule/residual/L7/teacher/GooDd 系），真正新的只有 9 个 —— 8 个 `codex_goodd_{control,focus}_s43` 权重 + 1 个 pytest 冒烟产物（不搬）。
2. **codex 的 174 个回放文件也全在 tank-game 里**：`data/replay/diag_teacher/` + `diag_5a03/` 174 个文件 **174/174 sha256 相同**，无需搬。
3. **yolo / yolo2 / yolo3 的模型是新资产**（22+8+4=34 个全新权重），但**能力普遍弱于 tank-game 现有线**：yolo SOTA 真教师 10%、yolo2 SOTA 真教师 3%、yolo3 融合 composite 0.3411 —— 建议**当陪练对手/评测素材**，不当成品候选。

---

## 1. 汇总表

### 1.1 四项目合计

| 项目 | 唯一 ONNX 权重 | 全新（可复用） | 与 tank-game 重复 | 事实文件（sha 全新 / 已在 tank-game / 其中建议搬） | 可复用数据（大小 / 文件数） | 与 tank-game 重复数据 | 项目内容总量 | 其中建议搬走 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tank-game-codex | 92 | 9 | 83 | 5 / 77 / **2** | 41.22 MB / 605 | 16.14 MB / 174 | 120.44 MB | 44.5 MB |
| tank-game-yolo | 23 | 22 | 1 | 3 / 0 / **3** | 0.99 MB / 1 | 0 | 97.19 MB | 5.2 MB |
| tank-game-yolo2 | 8 | 8 | 0 | 7 / 0 / **7** | 47.84 MB / 510 | 0 | 65.74 MB | 53.0 MB |
| tank-game-yolo3 | 4 | 4 | 0 | 5 / 0 / **5** | 17.27 MB / 13 | 0 | 17.51 MB | 17.3 MB |
| **合计** | **127** | **43** | **84** | **20 / 77 / 17** | **107.32 MB / 1,129** | **16.14 MB / 174** | **300.88 MB** | **≈120 MB** |

> 「事实文件 / 其中建议搬」：codex 有 3 份文件 sha256 与 tank-game 不同，但**内容是 tank-game 版的子集**（`SCOREBOARD.md` codex 独有 0 行、`STATUS.md` codex 独有 0 行、`RESEARCH.md` 只差 1 行服务器账号行的脱敏占位）→ 不搬。故事实层真正建议搬的是 **17 份**。

> 说明：「与 tank-game 重复数据」只统计 `data/` 目录下的回放/数据集；兄弟项目把回放放在 `work/results/` 下的部分（yolo2 的 500 场线上回放）**不在 tank-game/data 里、也不重复**，算作可复用。

### 1.2 遗留历史（留在原地的内容）

| 项目 | 原始体积（含依赖缓存） | 依赖/构建缓存 | **项目内容（判断层 + 未选中的产物）** | 文件数 |
|---|---:|---:|---:|---:|
| tank-game-codex | 4,394.93 MB | 4,274.49 MB | **120.44 MB** | 1,118 |
| tank-game-yolo | 108.63 MB | 11.44 MB | **97.19 MB** | 202 |
| tank-game-yolo2 | 65.80 MB | 0.10 MB | **65.74 MB** | 606 |
| tank-game-yolo3 | 17.53 MB | 0.02 MB | **17.51 MB** | 51 |
| **合计** | **4,586.88 MB** | **4,286.05 MB** | **300.88 MB** | **1,977** |

- codex 的 4.27 GB 几乎全是 `.cache/uv`（28,112 个文件）与 `.venv-gpu`（18,946 个文件）—— **不是历史，是可重建的依赖**，删了可再生，与「遗留历史档案」无关。
- 真正需要留档的历史 = **300.88 MB**，其中判断层（DEVLOG 114 KB / HYPOTHESES 37.6 KB / CONVENTIONS 40 KB / PLAN / STATUS / SCOREBOARD / reports 1.04 MB）与 `work/` 下的方法配置占大头；这些按任务书**留原地**。

---

## 2. 可复用模型 ONNX


#### tank-game-codex — 可复用模型 ONNX（唯一权重 92，全新 9 / 与 tank-game 重复 83）

| 路径（兄弟项目内，相对路径） | 大小 B | sha256 前12 | 与 tank-game 重复? | 建议规范名 | 建议 | 依据（实测事实） |
|---|---:|---|---|---|---|---|
| `outputs/codex_goodd_control_s43_ppo.onnx` | 420,666 | `c3a14529f39a` | 否 | `candidate_c3a14529f39a_goodd_control_ppo` | 推荐 | GooDd 对手池对照组 200u 末点（composite 0.5781；起点 v5_pool_full，seed43） |
| `outputs/codex_goodd_control_s43_u040.onnx` | 420,667 | `16234f0570e6` | 否 | `candidate_16234f0570e6_goodd_control_u040` | 可选 | 对照组 u40 检查点（对 GooDd 42%） |
| `outputs/codex_goodd_control_s43_u100.onnx` | 420,667 | `3d724d3b3f6f` | 否 | `candidate_3d724d3b3f6f_goodd_control_u100` | 可选 | 对照组 u100 检查点（对 GooDd 36%） |
| `outputs/codex_goodd_control_s43_u200.onnx` | 420,667 | `1a851f2ab1b5` | 否 | `candidate_1a851f2ab1b5_goodd_control_u200` | 推荐 | 对照组 u200 检查点（对 GooDd 32%） |
| `outputs/codex_goodd_focus_s43_ppo.onnx` | 420,666 | `694af984d3b9` | 否 | `candidate_694af984d3b9_goodd_focus_ppo` | 推荐 | GooDd 聚焦组 200u 末点（composite 0.2344） |
| `outputs/codex_goodd_focus_s43_u040.onnx` | 420,667 | `78cad10e9497` | 否 | `candidate_78cad10e9497_goodd_focus_u040` | 可选 | 聚焦组 u40：合法动作分歧率 0%（曝光 22% 仍无分歧） |
| `outputs/codex_goodd_focus_s43_u100.onnx` | 420,667 | `38544f503cd2` | 否 | `candidate_38544f503cd2_goodd_focus_u100` | 可选 | 聚焦组 u100：分歧率 1.76%（首次出现，集中在 sniper 槽） |
| `outputs/codex_goodd_focus_s43_u200.onnx` | 420,667 | `721151ad924a` | 否 | `candidate_721151ad924a_goodd_focus_u200` | 推荐 | 聚焦组 u200：分歧率 1.07%，未带来 GooDd 胜率增益 |
| `train/runs/ppo_smoke/best.onnx` | 150,289 | `ab0afc93dcef` | 否 | `—` | 不搬 | pytest/CPU 冒烟产物，非资产 |

#### tank-game-yolo — 可复用模型 ONNX（唯一权重 23，全新 22 / 与 tank-game 重复 1）

| 路径（兄弟项目内，相对路径） | 大小 B | sha256 前12 | 与 tank-game 重复? | 建议规范名 | 建议 | 依据（实测事实） |
|---|---:|---|---|---|---|---|
| `outbox/SOTA/SOTA.onnx` | 1,127,053 | `9d99f6de3024` | 否 | `candidate_9d99f6de3024_r4only` | 推荐 | yolo SOTA（REDESIGN-v2 规则覆盖 + 蒸馏底子）：本地 gauntlet 0.7167 / 真教师 10%(n=100, Wilson [5.5,17.4]) |
| `outbox/SOTA/SOTA_v4_best_archive.onnx` | 1,103,676 | `01bf481ba4d6` | 否 | `candidate_01bf481ba4d6_goalaligned_v4` | 推荐 | 上一任 SOTA（goalaligned_v4 best）：本地 0.7078 / 真教师 7%(n=100) |
| `work/runs/bc_v6/bc_best.onnx` | 1,103,676 | `ffd14f0a3ba0` | 否 | `opponent_ffd14f0a3ba0_bc_v6` | 推荐 | 教师 replay 蒸馏 BC（warm start=goalaligned_v4），val_acc 0.6908 / 18 节点 / 275,055 参数 / opset17 |
| `work/runs/goalaligned_v1/best.onnx` | 1,103,676 | `caa30f7fb07f` | 否 | `—` | 不搬 | 早期低分版本（best composite 0.2844） |
| `work/runs/goalaligned_v1/latest.onnx` | 1,103,676 | `67b1bed6a25d` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v10_rpm/best.onnx` | 1,103,676 | `370dc0f07193` | 否 | `candidate_370dc0f07193_goalaligned_v10_rpm` | 推荐 | goalaligned 系列最高 composite 0.8306（best 检查点） |
| `work/runs/goalaligned_v10_rpm/latest.onnx` | 1,103,676 | `3a4f29772179` | 否 | `—` | 不搬 | v10 的末期 latest 权重（best 已按 370dc0f07193 收录） |
| `work/runs/goalaligned_v11_mobility/best.onnx` | 1,103,676 | `cf15f91b4ef9` | 否 | `candidate_cf15f91b4ef9_goalaligned_v11_mobility` | 可选 | 机动性变体（best composite 0.8000），best 与 latest 是不同权重 |
| `work/runs/goalaligned_v11_mobility/latest.onnx` | 1,103,676 | `147448f77922` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v2/best.onnx` | 1,103,676 | `d8bd99c363ac` | 否 | `—` | 不搬 | 早期低分版本（0.2917） |
| `work/runs/goalaligned_v2/latest.onnx` | 1,103,676 | `1e7cb80501d2` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v3/best.onnx` | 1,103,676 | `b0c29a25e1aa` | 否 | `—` | 不搬 | 早期低分版本（0.3222） |
| `work/runs/goalaligned_v3/latest.onnx` | 1,103,676 | `e8e3e3109e28` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v4/latest.onnx` | 1,103,676 | `86368c178f9f` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v5/best.onnx` | 1,103,676 | `b7ea3e1be103` | 否 | `—` | 不搬 | 与 v4 同分同族（0.8139），已被 v4 覆盖 |
| `work/runs/goalaligned_v5/latest.onnx` | 1,103,676 | `5085fefdb4ee` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v7/best.onnx` | 1,103,676 | `f541243cdc5b` | 否 | `—` | 不搬 | 较低分版本（0.6528） |
| `work/runs/goalaligned_v7/latest.onnx` | 1,103,676 | `afa8c773ec38` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/goalaligned_v8_borrow/best.onnx` | 1,103,676 | `912164dd210b` | 否 | `—` | 不搬 | 借权重版本（0.7361） |
| `work/runs/goalaligned_v9_random20/best.onnx` | 1,103,676 | `f4f6754744b4` | 否 | `—` | 不搬 | 随机 20 对手版本（0.7278） |
| `work/runs/goalaligned_v9_random20/latest.onnx` | 1,103,676 | `fd94333b9726` | 否 | `—` | 不搬 | 同一实验的末期 latest 权重（best 已单列） |
| `work/runs/smoke_goalaligned/best.onnx` | 266,514 | `86df42f6228d` | 否 | `—` | 不搬 | 冒烟训练产物（2 updates） |

#### tank-game-yolo2 — 可复用模型 ONNX（唯一权重 8，全新 8 / 与 tank-game 重复 0）

| 路径（兄弟项目内，相对路径） | 大小 B | sha256 前12 | 与 tank-game 重复? | 建议规范名 | 建议 | 依据（实测事实） |
|---|---:|---|---|---|---|---|
| `outbox/models/colab_v1.onnx` | 1,103,677 | `d7dbe2f7a897` | 否 | `candidate_d7dbe2f7a897_colab_v1` | 推荐 | yolo2 SOTA：本地 gauntlet A 三判据全过（LB 0.7947）/ 真教师 3%(n=100)；起点 v9l1-1 |
| `outbox/models/soup_a025.onnx` | 1,103,677 | `680d486149cf` | 否 | `candidate_680d486149cf_soup_a025` | 推荐 | 权重空间插值 α=0.25（v8_c ↔ v9l1-1）：A 全过 / 真教师 5%(n=100) |
| `outbox/models/soup_a075.onnx` | 1,103,677 | `86b4c91feba5` | 否 | `candidate_86b4c91feba5_soup_a075` | 推荐 | 权重空间插值 α=0.75，有 outbox SOTA 卡片 |
| `work/runs/local_v2/best.onnx` | 420,666 | `dc59d5a39cb8` | 否 | `candidate_dc59d5a39cb8_local_v2` | 可选 | 从 tank-game tm_u200 checkpoint 起训 200u（composite 0.6488） |
| `work/runs/local_v2/latest.onnx` | 420,666 | `50a8eabf057a` | 否 | `—` | 不搬 | 与 local_v2 best 同一实验的末期 latest 权重 |
| `work/runs/local_v3_repairA/best.onnx` | 420,666 | `f16adc31fa12` | 否 | `candidate_f16adc31fa12_local_v3_repairA` | 可选 | local_v2 续训修复版（composite 0.6818） |
| `work/runs/local_v3_repairA/latest.onnx` | 420,666 | `d1eaa0bb0d32` | 否 | `—` | 不搬 | 与 local_v3_repairA best 同一实验的末期 latest 权重 |
| `work/runs/soup_a050/best.onnx` | 1,103,677 | `bb66e51bae08` | 否 | `candidate_bb66e51bae08_soup_a050` | 可选 | 权重空间插值 α=0.50（只有 work 产物，无 outbox 卡片） |

#### tank-game-yolo3 — 可复用模型 ONNX（唯一权重 4，全新 4 / 与 tank-game 重复 0）

| 路径（兄弟项目内，相对路径） | 大小 B | sha256 前12 | 与 tank-game 重复? | 建议规范名 | 建议 | 依据（实测事实） |
|---|---:|---|---|---|---|---|
| `work/runs/fusion_crit.onnx` | 16,566 | `9a4cbd54aca7` | 否 | `candidate_9a4cbd54aca7_crit` | 可选 | 单一战术 crit（209 节点）：composite 0.2778 |
| `work/runs/fusion_defend.onnx` | 19,020 | `84898cce0215` | 否 | `candidate_84898cce0215_defend` | 可选 | 单一战术 defend（244 节点）：composite 0.2522 |
| `work/runs/fusion_fusion.onnx` | 25,698 | `59f183efa2a8` | 否 | `candidate_59f183efa2a8_fusion` | 推荐 | 情境门控三战术融合（321 节点）：composite 0.3411 / pooled Wilson LB 0.3109 |
| `work/runs/fusion_rush.onnx` | 10,106 | `9109956d354c` | 否 | `candidate_9109956d354c_rush` | 推荐 | 单一战术 rush（128 节点）：composite 0.3700 —— 四者中最强，融合未显著超过它（Fisher p=1.0） |

### 2.0 去重说明（按完整 sha256）

- tank-game 现有 ONNX 索引：**476 个文件 / 346 个唯一 sha256**（含 `work/v11_eval_panel/`、`work/v12_opponent_distill/`、`kanban_*_scratch/` 下的副本；判定「已在 tank-game」时优先取 `outputs/`、`docs/tankgo-ref/`、`train/`、`work/v11_eval_panel/`、`work/v12_opponent_distill/`、`work/distill_ab3f/` 这几个 canonical 位置）。
- 四项目合计：**135 个 ONNX 文件 / 127 个唯一 sha256**。**四项目之间没有任何一组 sha256 相同**（跨项目重复组 = 0 组）—— 所以「去重后」与「去重前」在兄弟项目侧没有损失，但**与 tank-game 相比有 84 个重复**。
- 一个必须单独说明的例子：`tank-game-yolo/work/runs/ab3f_import/ab3f_distill_bc.onnx`（sha12 `69597231b61e`）在 tank-game 里的对应物是 `work/distill_ab3f/outputs/ab3f_distill_bc.onnx`（**work 目录级**），不是 `outputs/` 里的任何文件 —— 若按「只看 outputs/」会误判成全新资产。
- 规范名格式按 CONVENTIONS §3c：`<role>_<src_sha12>[_<variant>]`，`role` ∈ {`opponent`, `candidate`, `baseline`}，**不写强弱**（top/mid 会随判据变）。表中「不搬」的条目规范名留 `—`。


**tank-game-codex**（83 个与 tank-game 已有资产 sha256 完全相同 → 已在 tank-game，不需搬）

| 兄弟项目路径 | 大小 B | sha256 前12 | tank-game 已有路径（canonical） |
|---|---:|---|---|
| `outputs/exploit/exploit_A10_koth_stack.onnx` | 34,819 | `f81d5d407320` | `outputs/exploit/exploit_A10_koth_stack.onnx` |
| `outputs/exploit/exploit_A6_overkill_refund.onnx` | 32,784 | `7787142eff06` | `outputs/exploit/exploit_A6_overkill_refund.onnx` |
| `outputs/goodd/baseline_assault.onnx` | 4,789,612 | `9324d09e3470` | `outputs/goodd/baseline_assault.onnx` |
| `outputs/goodd/baseline_sniper.onnx` | 4,789,612 | `7815da5750e9` | `outputs/goodd/baseline_sniper.onnx` |
| `outputs/goodd_bc/assault.onnx` | 1,103,677 | `39ef003d7b5b` | `outputs/goodd_bc/assault.onnx` |
| `outputs/goodd_bc/sniper.onnx` | 1,103,677 | `b9acae332c58` | `outputs/goodd_bc/sniper.onnx` |
| `outputs/koth_aggressive.onnx` | 26,155 | `7111acd9bd57` | `outputs/koth_aggressive.onnx` |
| `outputs/l3_scaling_u200.onnx` | 1,103,676 | `4579ff09d05e` | `outputs/l3_scaling_u200.onnx` |
| `outputs/l3_scaling_u2000.onnx` | 1,103,676 | `32aa0da75c71` | `outputs/l3_scaling_u2000.onnx` |
| `outputs/l3_scaling_u20000.onnx` | 1,103,676 | `80cf4e8b70c0` | `outputs/l3_scaling_u20000.onnx` |
| `outputs/pure_d_u200.onnx` | 1,103,677 | `32460f37a4b4` | `outputs/pure_d_u200.onnx` |
| `outputs/pure_d_u40.onnx` | 1,103,677 | `dd8bbd16eec0` | `outputs/pure_d_u40.onnx` |
| `outputs/residual_fusion.onnx` | 427,497 | `576ad0f61557` | `outputs/residual_fusion.onnx` |
| `outputs/residual_fusion_ppo.onnx` | 420,666 | `347f10230af3` | `outputs/residual_fusion_ppo.onnx` |
| `outputs/residual_fusion_ppo400.onnx` | 420,666 | `2b42255b5dc2` | `outputs/residual_fusion_ppo400.onnx` |
| `outputs/residual_fusion_unfreeze_ppo.onnx` | 420,666 | `b95a9c99cfe5` | `outputs/residual_fusion_unfreeze_ppo.onnx` |
| `outputs/residual_transformer_coop_init.onnx` | 407,038 | `1b62e4f38866` | `outputs/residual_transformer_coop_init.onnx` |
| `outputs/residual_transformer_coop_ppo.onnx` | 409,524 | `e8280e5488a3` | `outputs/residual_transformer_coop_ppo.onnx` |
| `outputs/residual_transformer_hist_init.onnx` | 394,690 | `d7d71c5d5567` | `outputs/residual_transformer_hist_init.onnx` |
| `outputs/residual_transformer_hist_ppo.onnx` | 396,308 | `e99e41056f6c` | `outputs/residual_transformer_hist_ppo.onnx` |
| `outputs/residual_transformer_init.onnx` | 383,936 | `e2e83f7c2ae3` | `outputs/residual_transformer_init.onnx` |
| `outputs/residual_transformer_ppo.onnx` | 385,554 | `f29d0a81fdfe` | `outputs/residual_transformer_ppo.onnx` |
| `outputs/rule_aggressive.onnx` | 18,833 | `c6d7290f96af` | `outputs/rule_aggressive.onnx` |
| `outputs/rule_based.onnx` | 19,429 | `0c7ca227d31e` | `outputs/rule_based.onnx` |
| `outputs/rule_defend.onnx` | 18,610 | `54a94c5ad49b` | `outputs/rule_defend.onnx` |
| `outputs/rule_noisy.onnx` | 21,184 | `8620166857c0` | `outputs/rule_noisy.onnx` |
| `outputs/rule_rush.onnx` | 19,360 | `babf989b6193` | `outputs/rule_rush.onnx` |
| `outputs/rule_sniper_suppress.onnx` | 20,031 | `fe2a2a395a99` | `outputs/rule_sniper_suppress.onnx` |
| `outputs/rule_turtle.onnx` | 19,697 | `ff651616fa54` | `outputs/rule_turtle.onnx` |
| `outputs/t_0d6bcb26_cnn_u200_ppo.onnx` | 420,666 | `44982da3e39b` | `outputs/t_0d6bcb26_cnn_u200_ppo.onnx` |
| `outputs/t_0d6bcb26_cnn_u40_ppo.onnx` | 420,666 | `3d56cf54db41` | `outputs/t_0d6bcb26_cnn_u40_ppo.onnx` |
| `outputs/t_0d6bcb26_conformer_u200_ppo.onnx` | 748,684 | `794fdd44d31d` | `outputs/t_0d6bcb26_conformer_u200_ppo.onnx` |
| `outputs/t_0d6bcb26_conformer_u40_ppo.onnx` | 748,684 | `9e10b929c6d7` | `outputs/t_0d6bcb26_conformer_u40_ppo.onnx` |
| `outputs/t_0d6bcb26_gmlp_u200_ppo.onnx` | 593,898 | `20a7eca620a0` | `outputs/t_0d6bcb26_gmlp_u200_ppo.onnx` |
| `outputs/t_0d6bcb26_gmlp_u40_ppo.onnx` | 593,898 | `358f655f5876` | `outputs/t_0d6bcb26_gmlp_u40_ppo.onnx` |
| `outputs/t_L7_ctrl/u040.onnx` | 420,666 | `8fc3b408bbfb` | `outputs/t_L7_ctrl/u040.onnx` |
| `outputs/t_L7_ctrl/u080.onnx` | 420,666 | `2714a47752b9` | `outputs/t_L7_ctrl/u080.onnx` |
| `outputs/t_L7_ctrl/u120.onnx` | 420,666 | `fa3af3c636e2` | `outputs/t_L7_ctrl/u120.onnx` |
| `outputs/t_L7_ctrl/u160.onnx` | 420,666 | `188da90ca4ec` | `outputs/t_L7_ctrl/u160.onnx` |
| `outputs/t_L7_ctrl/u200.onnx` | 420,666 | `4350b2d7a2e8` | `outputs/t_L7_ctrl/u200.onnx` |
| `outputs/t_L7_teacher/u002.onnx` | 420,667 | `667d5a5bcb32` | `outputs/t_L7_teacher/u002.onnx` |
| `outputs/t_L7_teacher/u040.onnx` | 420,666 | `502ca0fdfbf0` | `outputs/t_L7_teacher/u040.onnx` |
| `outputs/t_L7_teacher/u080.onnx` | 420,666 | `53e44a5072d5` | `outputs/t_L7_teacher/u080.onnx` |
| `outputs/t_L7_teacher/u120.onnx` | 420,666 | `e80beb732c3c` | `outputs/t_L7_teacher/u120.onnx` |
| `outputs/t_L7_teacher/u160.onnx` | 420,666 | `ba34f84d6857` | `outputs/t_L7_teacher/u160.onnx` |
| `outputs/t_L7_teacher/u200.onnx` | 420,666 | `7ecdd884647e` | `outputs/t_L7_teacher/u200.onnx` |
| `outputs/t_L7_teacher15/u100.onnx` | 420,666 | `a9f6dbf465f6` | `outputs/t_L7_teacher15/u100.onnx` |
| `outputs/t_L7_teacher15/u1000.onnx` | 420,666 | `709275625281` | `outputs/t_L7_teacher15/u1000.onnx` |
| `outputs/t_L7_teacher15/u1100.onnx` | 420,666 | `fc3abe51e430` | `outputs/t_L7_teacher15/u1100.onnx` |
| `outputs/t_L7_teacher15/u1200.onnx` | 420,666 | `376afd7cebec` | `outputs/t_L7_teacher15/u1200.onnx` |
| `outputs/t_L7_teacher15/u1300.onnx` | 420,666 | `b238cfa2a23b` | `outputs/t_L7_teacher15/u1300.onnx` |
| `outputs/t_L7_teacher15/u1400.onnx` | 420,666 | `92b8d4bc8c45` | `outputs/t_L7_teacher15/u1400.onnx` |
| `outputs/t_L7_teacher15/u1500.onnx` | 420,666 | `c815ba37d19c` | `outputs/t_L7_teacher15/u1500.onnx` |
| `outputs/t_L7_teacher15/u200.onnx` | 420,666 | `ed49c601e8c8` | `outputs/t_L7_teacher15/u200.onnx` |
| `outputs/t_L7_teacher15/u300.onnx` | 420,666 | `591df6db9e4f` | `outputs/t_L7_teacher15/u300.onnx` |
| `outputs/t_L7_teacher15/u400.onnx` | 420,666 | `3e85d977048c` | `outputs/t_L7_teacher15/u400.onnx` |
| `outputs/t_L7_teacher15/u500.onnx` | 420,666 | `911b663d9423` | `outputs/t_L7_teacher15/u500.onnx` |
| `outputs/t_L7_teacher15/u600.onnx` | 420,666 | `d4399a970261` | `outputs/t_L7_teacher15/u600.onnx` |
| `outputs/t_L7_teacher15/u700.onnx` | 420,666 | `ae35af0d40fd` | `outputs/t_L7_teacher15/u700.onnx` |
| `outputs/t_L7_teacher15/u800.onnx` | 420,666 | `2dc62e219ae2` | `outputs/t_L7_teacher15/u800.onnx` |
| `outputs/t_L7_teacher15/u900.onnx` | 420,666 | `c50067e4e56c` | `outputs/t_L7_teacher15/u900.onnx` |
| `outputs/t_L7_teacher15smoke/u001.onnx` | 420,666 | `855884b95760` | `outputs/t_L7_teacher15smoke/u001.onnx` |
| `outputs/t_L7_teacher15smoke/u002.onnx` | 420,666 | `28952ab722a7` | `outputs/t_L7_teacher15smoke/u002.onnx` |
| `outputs/t_b505_poolA_ppo.onnx` | 420,666 | `5ccaa33169d2` | `outputs/t_b505_poolA_ppo.onnx` |
| `outputs/t_b505_poolB_teacher_ppo.onnx` | 420,666 | `fc2adefc10a8` | `outputs/t_b505_poolB_teacher_ppo.onnx` |
| `outputs/t_b505_poolB_u40_ppo.onnx` | 420,666 | `7c2893feb764` | `outputs/t_b505_poolB_u40_ppo.onnx` |
| `outputs/t_b505_poolB_u80_ppo.onnx` | 420,666 | `1cca23166150` | `outputs/t_b505_poolB_u80_ppo.onnx` |
| `outputs/t_h10_ladder_ppo.onnx` | 420,666 | `414ff9cebc66` | `outputs/t_h10_ladder_ppo.onnx` |
| `outputs/t_h10_mixed_ppo.onnx` | 420,666 | `9d9485070d02` | `outputs/t_h10_mixed_ppo.onnx` |
| `outputs/t_h10_smoke_ladder_ppo.onnx` | 420,667 | `765840e55b63` | `outputs/t_h10_smoke_ladder_ppo.onnx` |
| `outputs/t_h10_smoke_mixed_ppo.onnx` | 420,667 | `f648100e6b65` | `outputs/t_h10_smoke_mixed_ppo.onnx` |
| `outputs/teacher/teacher_combined.onnx` | 36,626 | `625957e98016` | `outputs/teacher/teacher_combined.onnx` |
| `outputs/teacher/teacher_crit_faithful.onnx` | 17,508 | `98dd93e21ce7` | `outputs/teacher/teacher_crit_faithful.onnx` |
| `outputs/teacher/teacher_crit_sniper.onnx` | 19,565 | `9c91ef34fe81` | `outputs/teacher/teacher_crit_sniper.onnx` |
| `outputs/v5_kl_off_only_ppo.onnx` | 420,666 | `93c2c9e3e2ca` | `outputs/v5_kl_off_only_ppo.onnx` |
| `outputs/v5_pool_full_ppo.onnx` | 420,666 | `106e245f47fb` | `outputs/v5_pool_full_ppo.onnx` |
| `outputs/v5_unfreeze_only_u200.onnx` | 420,667 | `cc5cd8c7b7be` | `outputs/v5_unfreeze_only_u200.onnx` |
| `outputs/v5_unfreeze_only_u40.onnx` | 420,667 | `e922916cf14d` | `outputs/v5_unfreeze_only_u40.onnx` |
| `outputs/v5_unfreeze_param_u200.onnx` | 421,794 | `1527e81614f4` | `outputs/v5_unfreeze_param_u200.onnx` |
| `outputs/v5_unfreeze_param_u40.onnx` | 421,794 | `7f1c5df5bf1a` | `outputs/v5_unfreeze_param_u40.onnx` |
| `outputs/v5_unfreeze_param_v2_u200.onnx` | 421,794 | `ec89527bb77c` | `outputs/v5_unfreeze_param_v2_u200.onnx` |
| `outputs/v5_unfreeze_param_v2_u40.onnx` | 421,794 | `a737a01d2571` | `outputs/v5_unfreeze_param_v2_u40.onnx` |
| `train/runs/bc_l1_ge1500/bc_best.onnx` | 1,103,677 | `2276e768b8a3` | `train/runs/bc_l1_ge1500/bc_best.onnx` |

**tank-game-yolo**（1 个与 tank-game 已有资产 sha256 完全相同 → 已在 tank-game，不需搬）

| 兄弟项目路径 | 大小 B | sha256 前12 | tank-game 已有路径（canonical） |
|---|---:|---|---|
| `work/runs/ab3f_import/ab3f_distill_bc.onnx` | 1,103,676 | `69597231b61e` | `work/distill_ab3f/outputs/ab3f_distill_bc.onnx` |

**tank-game-yolo2**（0 个与 tank-game 已有资产 sha256 完全相同 → 已在 tank-game，不需搬）

| 兄弟项目路径 | 大小 B | sha256 前12 | tank-game 已有路径（canonical） |
|---|---:|---|---|

**tank-game-yolo3**（0 个与 tank-game 已有资产 sha256 完全相同 → 已在 tank-game，不需搬）

| 兄弟项目路径 | 大小 B | sha256 前12 | tank-game 已有路径（canonical） |
|---|---:|---|---|


---

## 3. 可复用事实 / 结论（不搬判断层）

> 口径：`facts/`、`REFERENCE.md`、SOTA 档案卡、判据结果这类**事实层**产物进清单；
> `DEVLOG.md` / `HYPOTHESES.md` / `CONVENTIONS.md` / `PLAN.md` / `work/` 下的方法与配置 **只统计大小，不入细节、不搬**。
> 「与 tank-game 重复?」一列同样按**完整 sha256** 判定；标「部分重复」的按文件逐个核。

| 路径 | 大小 | sha256 前12 | 与 tank-game 重复? | 一句话摘要 |
|---|---:|---|---|---|

| `tank-game-codex/GAME-RULES.md` | 8,444 | `2671722818f7` | 是 → `GAME-RULES.md` | 规则契约唯一依据：15×15/2v2/120tick、突击 HP6 射程5 冷却2、狙击 HP3 射程9 冷却3 距≥6 暴击2伤、砖墙 HP2、起始位与 HQ、计分与占点直胜、毒圈 T≥60 —— **与 tank-game/GAME-RULES.md 逐字节相同** |
| `tank-game-codex/MODELS.md` | 7,482 | `ade00869ed85` | 是 → `MODELS.md` | 模型版本台账：定版 residual_fusion_ppo（sha 347f1023，线上同分段 56%/教师 0%）、各线废弃与候选状态 —— **与 tank-game/MODELS.md 逐字节相同** |
| `tank-game-codex/BENCHMARK-DESIGN.md` | 8,254 | `200610a04074` | 是 → `BENCHMARK-DESIGN.md` | 评测设计文档 —— 与 tank-game 副本逐字节相同 |
| `tank-game-codex/REPORT-TEMPLATE.md` | 5,852 | `b9e5072da810` | 是 → `REPORT-TEMPLATE.md` | 报告模板 —— 与 tank-game 副本逐字节相同 |
| `tank-game-codex/SCOREBOARD.md` | 51,728 | `bbea46af43ff` | 否（全新） | 跑分总表（codex 12-17~12-19 段）：tank-game 版是本文件 + 233 行的超集，**codex 独有内容 0 行** → 不需搬 |
| `tank-game-codex/STATUS.md` | 19,753 | `0f383f8a6329` | 否（全新） | 项目状态页（V3~V10 段）：tank-game 版是本文件 + 35 行的超集，**codex 独有内容 0 行** → 不需搬 |
| `tank-game-codex/RESEARCH.md` | 6,829 | `8fc3fceba3af` | 否（全新） | 作业调研（规则速览/模型接口/资源）与 tank-game 版只差 1 行服务器账号行的脱敏占位，实质内容相同 → 免搬 |
| `tank-game-codex/reports/codex_baseline/BASELINE-2026-12-19.md` | 2,888 | `1d1eaeeb81c8` | 否（全新） | codex 首轮本地基线：固定协议（practice/ranked:false/seed0/mirrored_bo2）100 场对 rule_defend 54%、rule_sniper 32%、koth 44%、v5_pool_full 0%、官方 GooDd 36%；记录本地 CPU-only 环境与服务器 SSH 认证失败事实 |
| `tank-game-codex/reports/codex_baseline/EXPERIMENT-GOODD-FOCUS.md` | 6,727 | `109bf0a2936e` | 否（全新） | GooDd 聚焦对手池实验卡与 seed43 结果：预注册 +10pp 判据未达成（聚焦组 u200 对 GooDd 配对差 -4pp [-10,0]），动作分歧率 u40 0% → u100 1.76% → u200 1.07%；含 KL 下溢 inf 事故与修复记录 |
| `tank-game-yolo/REFERENCE.md` | 13,567 | `297e506aab18` | 否（全新） | 给新执行者的事实层入口：任务契约（7 动作/22 通道/opset17/不杀不占必输）、可调度资源、§3 已验证的坑（标尺失真/双目标不能共用一把尺/代理≠真教师/小样本假结论/覆盖度≠效度）、管理办法 —— **判断层只统计不搬** |
| `tank-game-yolo2/REFERENCE.md` | 19,422 | `8458e6127d20` | 否（全新） | REFERENCE v2（实战修订版）：在 yolo v1 基础上补资源面盘点、zoo 全貌、线上 API 与回放细节、工具坑、v1–v7 本轮实测数字 |
| `tank-game-yolo2/inventory/env_contract.md` | 21,518 | `6241717e6936` | 否（全新） | 模拟器/训练/评测代码契约清单（带行号）：包结构、环境/动作/观测/奖励契约、ONNX 合规与导出、PPO 与评测 API、CLI 签名、线上脚本、测试基线、关键坑速记 |
| `tank-game-yolo2/inventory/zoo_summary.md` | 19,110 | `619f901022c9` | 否（全新） | ONNX zoo 盘点摘要：106 个 onnx / 104 个唯一权重 / 全部 opset17 无 Loop·Scan·EXTERNAL、按目录与结构指纹（参数量·节点数·算子集）分家族，附评测锚点候选读数与账号红线 |
| `tank-game-yolo2/inventory/zoo_inventory.json` | 180,382 | `4fd90812c16e` | 否（全新） | zoo 机器可读明细：每个 onnx 的路径/大小/sha256/opset/IO shape/节点数/initializer 数/参数量/算子分布/家族/角色 |
| `tank-game-yolo2/facts/README.md` | 1,115 | `1fe67c6c44f5` | 否（全新） | facts 层指针文件（不复制内容，只指向本项目内真相源）—— 本身是协作规范 §4 的适配层，非事实内容 |
| `tank-game-yolo3/REFERENCE.md` | 3,128 | `4d5e94518108` | 否（全新） | yolo3 事实层：硬边界（不参考既有训练方法当配方）、开工三读、共享计算资源与账号一人一号纪律、跨项目协作走 issues、红线（凭据不进文档 / 只打非排位练习赛 / 封存号不碰） |
| `tank-game-yolo/outbox/SOTA/README.md` | 3,277 | `84068fba12b3` | 否（全新） | yolo SOTA 档案卡：r4only（sha12 9d99f6de）本地 gauntlet 0.7167 / 真教师 10%(n=100, Wilson [5.5,17.4])、入选理由与四条警示（CI 重叠、加样本塌缩 20%→10%、场均比分劣势、对 v8_c 71 场平局） |
| `tank-game-yolo/outbox/SOTA/README_v4_archive.md` | 3,013 | `358199e1ad0e` | 否（全新） | 上一任 SOTA（goalaligned_v4）档案卡（本地 0.7078 / 真教师 7%） |
| `tank-game-yolo2/outbox/2026-12-21-colab_v1-SOTA.md` | 6,324 | `8047f3f7330a` | 否（全新） | yolo2 SOTA 档案卡：colab_v1 本地 gauntlet A 三判据全过（LB 0.7947）/ 真教师 3%(n=100)；并记「A 涨 B 掉」双目标独立的证据与线上账号纪律（账号编号见原文，不转抄） |
| `tank-game-yolo2/outbox/2026-12-21-soup_a025-SOTA.md` | 4,669 | `af5a99c47cf2` | 否（全新） | soup_a025 档案卡：权重空间插值 A=B 两端来源（v8_c 884a0a76 / v9l1-1 ce3391a4），A 全过 / 真教师 5%(n=100) |
| `tank-game-yolo2/outbox/2026-12-21-soup_a075-SOTA.md` | 3,875 | `1b27221c75dc` | 否（全新） | soup_a075 档案卡 |
| `tank-game-yolo3/work/results/gauntlet_summary.md` | 4,155 | `28c5fd64ec3f` | 否（全新） | yolo3 四候选 gauntlet 汇总（9 对手 × 100 场，mirrored_bo2+swap_sides，seed0，CPU）：fusion 0.3411/WLB 0.3109、rush 0.3700/0.3391、defend 0.2522、crit 0.2778 —— 融合未显著超过最强单一战术 |
| `tank-game-yolo3/work/results/decision.json` | 4,660 | `6aacab8eafdc` | 否（全新） | yolo3 判据判定结果：criterion_a 不通过（融合 vs 最优单战术 delta_lb -0.0282，p=1.0）、criterion_b 字面 PASS 但两个分层退化为空箱（n=0） |
| `tank-game-yolo3/work/results/investigation_stats.json` | 7,625 | `c5336789d7d6` | 否（全新） | 情境特征对齐口径与分层统计（sit.threat 定义、q2_threat 0.2059、n_common 900、各分支触发比例） |
| `tank-game-codex/reports` | 73 文件 / 1,029,710 B | 73 个唯一 sha（02e0f486b9fb, 0a7eba489469, 0f964e506829…） | 是 → 已在 tank-game（73/73 逐字节相同） | codex 12-17~12-18 阶段的 73 份报告（BC 拴绳、模型间对打、课程学习、规则策略、教师蒸馏、四胜机制前瞻验证等）—— **73/73 逐字节与 tank-game/reports/ 同名文件相同**，已在 tank-game 不需搬（`reports/codex_baseline/` 下另有 2 份，已单列） |


---

## 4. 可复用数据（回放 / 数据集 / 特征表）

> 「与 tank-game 已有 data 重复?」按**完整 sha256** 与 `tank-game/data/` 下 **3,237 个文件 / 3,235 个唯一 sha** 逐个比对。

| 路径 | 文件数 | 全新大小 | 全新文件数 | 与 tank-game 重复大小 | 重复文件数 | 内容说明 |
|---|---:|---:|---:|---:|---:|---|

| `tank-game-codex/data/replay/` | 174 | 0.00 MB | 0 | 16.14 MB | 174 | diag_teacher/diag_5a03 线上回放 + 诊断摘要（teacher 侧 160 场带 last_action） |
| `tank-game-codex/reports/codex_baseline/trajectories_goodd_s43_u200/` | 601 | 39.23 MB | 601 | 0.00 MB | 0 | 本地 mirrored-Bo2 练习轨迹 npz（3 组候选 × 50 seed × 双方 = 601 文件，含 obs/mask） |
| `tank-game-codex/reports/codex_baseline/paired_eval_s43_.json` | 3 | 1.76 MB | 3 | 0.00 MB | 0 | 逐场配对评测原始结果（u040/u100/u200 各 1 份） |
| `tank-game-codex/reports/codex_baseline/trajectory_failure_analysis.json` | 1 | 0.23 MB | 1 | 0.00 MB | 0 | 轨迹失败模式统计 |
| `tank-game-yolo/work/runs/bc_v6/bc_dataset.npz` | 1 | 0.99 MB | 1 | 0.00 MB | 0 | 教师 replay 蒸馏用 BC 数据集（5,069 样本，obs/mask/action） |
| `tank-game-yolo2/work/results/online_colab_v1/` | 102 | 9.62 MB | 102 | 0.00 MB | 0 | colab_v1 线上练习赛 100 场（replays + matches.jsonl） |
| `tank-game-yolo2/work/results/online_local_v2/` | 102 | 9.72 MB | 102 | 0.00 MB | 0 | local_v2 线上练习赛 100 场 |
| `tank-game-yolo2/work/results/online_soup_a025/` | 102 | 9.60 MB | 102 | 0.00 MB | 0 | soup_a025 线上练习赛 100 场 |
| `tank-game-yolo2/work/results/online_soup_a075/` | 102 | 9.15 MB | 102 | 0.00 MB | 0 | soup_a075 线上练习赛 100 场 |
| `tank-game-yolo2/work/results/online_v9l1-1_puct_ppo/` | 102 | 9.75 MB | 102 | 0.00 MB | 0 | v9l1-1 起点本体线上练习赛 100 场 |
| `tank-game-yolo3/work/results/gran_ticks_full.jsonl` | 1 | 7.26 MB | 1 | 0.00 MB | 0 | 逐 tick 情境特征表（threat/crit/lowhp/sniper/e2h 分支标签） |
| `tank-game-yolo3/work/results/gran_ticks_noswitch.jsonl` | 1 | 7.02 MB | 1 | 0.00 MB | 0 | 同上，no-switch 对照 |
| `tank-game-yolo3/work/results/gran_raw_.jsonl` | 7 | 1.99 MB | 7 | 0.00 MB | 0 | 逐帧原始特征（debounce2/3/5/full/noswitch/sniper） |
| `tank-game-yolo3/work/results/raw_.jsonl` | 4 | 1.00 MB | 4 | 0.00 MB | 0 | 四单一战术原始特征（crit/defend/fusion/rush） |


### 4.1 数据资产可用性备注（实测）

- **codex 的 174 个回放文件已全部在 tank-game**（`data/replay/diag_teacher/` 160 场教师侧回放 + `diag_5a03/` 7 场 + 摘要/digest/analysis），sha256 174/174 相同 → **不需要搬**，直接用 tank-game 里的。
- **codex 的 601 个 npz 轨迹**（`reports/codex_baseline/trajectories_goodd_s43_u200/`）是本清单里**唯一真正新增的大体量本地轨迹数据**：3 组候选（control_u200 / focus_u200 / v5_parent）× 50 seed × 双方 = 601 文件，npz 内含 `obs_a/obs_b [T,2,22,15,15]` 与 `mask_a/mask_b [T,2,7]` —— **可直接当 BC 蒸馏数据源或探针样本**，且与 tank-game 现有 data 零重复。
- **yolo 的 `bc_dataset.npz`**：5,069 样本（train 4,034 / val 1,035）的教师 replay BC 数据集（来源为本地 scratch 目录下的 `v4_replays/*.json`，教师侧 side 判定 + side-1 旋转归一化），对应模型 `ffd14f0a3ba0`（val_acc 0.6908）。
- **yolo2 的 5 组线上练习赛回放**（colab_v1 / local_v2 / soup_a025 / soup_a075 / v9l1-1 各 100 场 + matches.jsonl）：全部 `ranked:false`，**对手全是真教师 `e8c466b27e36`**（500/500 场），且 **31,487 帧教师存活坦克帧全部带 `last_action`**（5 组分别 6391/6455/6330/5832/6479）→ 可直接用于 V12Ln1 那条线的教师蒸馏漏斗补充。注意：**对手模型权重本地不可得**（只有 sha），所以这些回放只能提供教师行为标签，不能本地对打。
- **yolo3 的特征表**（`gran_ticks_full/noswitch.jsonl` 7.26+7.02 MB、`gran_raw_*.jsonl` 1.99 MB、`raw_*.jsonl` 1.00 MB）：逐 tick / 逐帧的情境特征（threat / crit / lowhp / sniper / e2h / 分支标签 / streak），是**做情境门控蒸馏的现成监督信号**。

---

## 5. 整合建议（下一步怎么做）

1. **ONNX**：先只搬「推荐」的 13 个（codex 4 + yolo 4 + yolo2 3 + yolo3 2），命名一律走 CONVENTIONS §3c 的 `<role>_<src_sha12>_<variant>`，并在 `REGISTRY.md` / `frozen_set.json` 的 `aliases` 里登记旧名（`SOTA.onnx` → `candidate_9d99f6de3024_r4only` 等），**不新建别名文件**。
2. **事实**：sha 全新 20 份，但 codex 的 3 份（SCOREBOARD/STATUS/RESEARCH）是 tank-game 版的子集 → 真正值得搬 **17 份**。其中 `inventory/env_contract.md` + `inventory/zoo_summary.md` + `inventory/zoo_inventory.json` 是**价值最高的一份**（带行号的代码契约 + 106 个 onnx 的结构指纹台账），建议整体进 `tank-game/docs/`；三份 `REFERENCE.md` 与 SOTA 档案卡按「事实层」摘录进 `tank-game/facts/`。
3. **数据**：优先搬 codex 的 601 个 npz 轨迹（39.23 MB，新颖度最高）+ yolo3 的特征表（17.27 MB）；yolo2 的 500 场线上回放（47.9 MB）视磁盘预算决定搬不搬（内容价值高但 tank-game 已有 collector 通道可复采）。
4. **不搬**：所有 `DEVLOG.md` / `HYPOTHESES.md` / `CONVENTIONS.md` / `PLAN.md` / `work/` 下的方法配置 —— 留原地当历史档案；兄弟项目自身的 `work/` 依赖（`venv`）同样不留。

---

## 6. 本次盘点的可复现命令（只读）

```bash
# 唯一权重 + 与 tank-game 的 sha256 去重
python - <<'PY'
import hashlib, os, collections
ROOT=r"D:/fs/workspace/projects/ml_homework"
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
DEPS={'.cache','.venv','.venv-gpu','venv','.tmp','.git','__pycache__','.pytest_cache','node_modules','site-packages'}
def walk(base):
    for dp,dn,fns in os.walk(base):
        dn[:]=[d for d in dn if d not in DEPS]
        for fn in fns:
            p=os.path.join(dp,fn)
            try: yield p, os.path.getsize(p)
            except OSError: pass
tank=collections.defaultdict(list)
for p,s in walk(os.path.join(ROOT,'tank-game')):
    if p.lower().endswith('.onnx'): tank[sha(p)].append(p)
for sib in ['tank-game-codex','tank-game-yolo','tank-game-yolo2','tank-game-yolo3']:
    u={}
    for p,s in walk(os.path.join(ROOT,sib)):
        if p.lower().endswith('.onnx'): u.setdefault(sha(p),(p,s))
    dup=[k for k in u if k in tank]; new=[k for k in u if k not in tank]
    print(sib, 'unique', len(u), 'new', len(new), 'dup', len(dup))
PY
```

---

## 7. 遗留与边界声明

- 本卡**只读**：未移动/删除/重命名兄弟项目任何文件；全部产出只是本仓 `tank-game/migration/manifest-B-siblings.md` 一个新文件。
- **未读兄弟项目判断层内容**：`DEVLOG.md` / `HYPOTHESES.md` / `CONVENTIONS.md` / `PLAN.md` / `work/scripts` 的方法与配置一律只统计大小，未摘录进本清单；文中出现的实测数字全部来自**事实层产物**（summary.json / README 档案卡 / decision.json / 实验报告 / 对局回放）。
- **未输出任何凭据或账号信息**：兄弟项目文档中的服务器账号行、线上账号行在本清单中均未复制。
- **诚实缺口**：① 线上教师 `e8c466b27e36` / 未来道具 `75d79f` 等**权重本地不可得**，兄弟项目留存的 500 场教师回放只能当行为标签，不能本地对打；② yolo2 的 `bc_ab3f/` 目录为空（BC 数据集未落盘）；③ yolo3 的 `model/` 目录为空（产物在 `work/runs/`）；④ 本清单未对 43 个全新 ONNX 做合规门禁（opset/节点/参数/ORT parity）复核 —— **搬入 tank-game 前必须补过 `work/distill_ab3f/scripts/gate.py` 的 G1+G2（tol=1e-4）**。
