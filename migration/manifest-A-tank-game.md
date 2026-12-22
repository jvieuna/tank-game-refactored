# V13-清单A · tank-game 本体迁移清单（只读）

- **任务号**：V13-清单A · **执行者**：dev-coder-x · **性质**：只读盘点
- **盘点根**：``（本仓）
- **目标**：为 `tank-game-refactored`（以 V11 为起点）列出 tank-game 本体该带走的产物
- **只读声明**：本次**未移动 / 未删除 / 未重命名 / 未修改**任何既有文件；本清单文件是本次唯一新增物。
- **度量口径**：文件级条目给「路径 + 字节数 + sha12(sha256 前 12 位)」；目录级条目给「文件数 + 字节数」。
  sha12 全部由本机实测计算（`hashlib.sha256`），可复现。

---

## 0. 结论速览

| 档位 | 文件数 | 大小 | 说明 |
|---|---:|---:|---|
| **必带**（新项目核心） | 9392 | **83.61 MB** | 表 1 |
| **可选带**（结论类，需脱敏审查） | 192 | **18.51 MB** | 表 2 |
| **不带**（留原地当历史） | 92 个目录级条目 / 20580 文件 | **7.28 GB** | 表 3 |
| **脱敏黑名单**（绝对不进 public） | 183 | — | 表 4（只列路径 + 命中类型） |

**关键判断**：

1. **必带的重量几乎全在 ONNX 权重上**——83.61 MB 里约 74.32 MB 是 `.onnx`（`outputs/` 106 份 + V11 冻结集 12 份 + V12 陪练 7 份）。
   代码/数据/报告类合计不足 20 MB，**git 友好**。
2. **`work/v12_opponent_distill/` 有 94.9% 的体积是 `replays/`+`data/`+`runs/`**（142.64 MB），这些是**可重建的中间产物**，必带只需要 `models/` 7 份 onnx + `registry.json` + `funnel_report.json` + `meta/` 9 份 + `scripts/` 6 份（7.63 MB）。
3. **`work/v11_seed_robust/ring65/` 8320 个逐对 .json 是本次必带里最碎的块**（7.35 MB / 8323 文件）。它们的结论已被 `cross_seed_analysis.json` + `report_numbers.json` + `facts/跨seed环稳健性.md` 三个文件浓缩；若只求「新项目能复现结论」，ring65 逐对明细可降级为可选带（省 7.35 MB / 8323 文件）。
4. **本仓与 `tank-game-server` 的 `train/` 源码快照重叠**：`work/v11_eval_panel/scripts/train/` 是 vendored 的 `tankgo_rl` 源码副本（403.6 KB），新项目应从 server 侧取活源码，不带这份快照。

---

## 1. 必带（新项目核心）

### 1.0 分组汇总

| 组 | 文件数 | 大小 |
|---|---:|---:|
| 1a | 1 | 0.02 MB |
| 1b | 1 | 0.05 MB |
| 1c | 5 | 0.05 MB |
| 1d1 | 3 | 0.03 MB |
| 1d2 | 6 | 0.02 MB |
| 1d3 | 6 | 0.07 MB |
| 1d4 | 105 | 0.03 MB |
| 1d5 | 4 | 0.01 MB |
| 1d6 | 12 | 12.63 MB |
| 1e1 | 6 | 0.09 MB |
| 1e2 | 3 | 0.02 MB |
| 1f1 | 14 | 0.49 MB |
| 1f2 | 3 | 1.92 MB |
| 1f3 | 8320 | 5.44 MB |
| 1f4 | 764 | 0.47 MB |
| 1f5 | 2 | 0.02 MB |
| 1g1 | 7 | 7.37 MB |
| 1g2 | 2 | 0.20 MB |
| 1g3 | 9 | 0.03 MB |
| 1g4 | 6 | 0.04 MB |
| 1g5 | 1 | 0.01 MB |
| 1h1 | 68 | 28.54 MB |
| 1h2 | 38 | 22.63 MB |
| 1h3 | 3 | 3.16 MB |
| 1i | 3 | 0.27 MB |
| **合计** | **9392** | **83.61 MB** |

### 1a · STATUS.md（V11 起点重写源；V11 段 = L86–L102，V12 段 = L68–L85）

小计：**1 个文件 / 0.02 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `STATUS.md` | 25349 | `cbd0b80f5220` |

### 1b · CONVENTIONS.md（§2.1 编号 L57–L130 / §3b cap L171–L183 / §3c 命名 L184–L205）

小计：**1 个文件 / 0.05 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `CONVENTIONS.md` | 48181 | `5dc7babf47fc` |

### 1c · facts/ 全部

小计：**5 个文件 / 0.05 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `facts/三层强度-抗剥削.md` | 7498 | `10d62cef27bd` |
| `facts/三层强度-长期存活.md` | 6110 | `a7f0ce9a2bc3` |
| `facts/与Ln4对账.md` | 13884 | `b14fbe37bbd7` |
| `facts/克制环结构.md` | 16657 | `40d3cdcd0c5b` |
| `facts/跨seed环稳健性.md` | 11200 | `ab6278b5a62b` |

### 1d1 · V11Ln8-1 评测面板 · 根与报告

小计：**3 个文件 / 0.03 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/frozen_set.json` | 13768 | `3aa6b7f522f4` |
| `work/v11_eval_panel/pulled_models.json` | 3156 | `f11303bba4e2` |
| `work/v11_eval_panel/reports/2026-12-22-V11Ln8-1-评测面板基线.md` | 12873 | `05784c5df41d` |

### 1d2 · V11Ln8-1 评测面板 · 脚本（*.py，不含 vendored train/ 与 __pycache__）

小计：**6 个文件 / 0.02 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/scripts/face2_historical.py` | 3827 | `3c98d21107eb` |
| `work/v11_eval_panel/scripts/ladder_full.py` | 8352 | `8ca6582d4394` |
| `work/v11_eval_panel/scripts/panel_analysis.py` | 4651 | `9031887fae99` |
| `work/v11_eval_panel/scripts/panel_eval.py` | 5008 | `df9dc97684d3` |
| `work/v11_eval_panel/scripts/pull_models.py` | 2895 | `6bed7727bd1a` |
| `work/v11_eval_panel/scripts/ssh_run.py` | 931 | `80d51f68b874` |

### 1d3 · V11Ln8-1 评测面板 · baseline_run 聚合产物

小计：**6 个文件 / 0.07 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/baseline_run/all.jsonl` | 31717 | `3e2ce19a3b93` |
| `work/v11_eval_panel/baseline_run/analysis.json` | 20190 | `a404c695a58c` |
| `work/v11_eval_panel/baseline_run/binary_cycle.json` | 1223 | `6435284eebcc` |
| `work/v11_eval_panel/baseline_run/weighted_graph.json` | 20378 | `d41c944161f7` |
| `work/v11_eval_panel/baseline_run/run_meta.json` | 458 | `4e0f4e018add` |
| `work/v11_eval_panel/baseline_run/summary.json` | 635 | `41fa713cefea` |

### 1d4 · V11Ln8-1 评测面板 · baseline_run 逐对明细（105 个 .json）

小计：**105 个文件 / 0.03 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best.json` | 349 | `f9ee171a41b0` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__01b3e0.json` | 360 | `df44c07ae943` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__2276e7.json` | 359 | `7301347c0a84` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__299285.json` | 360 | `488a8718d232` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__dca1f2.json` | 360 | `f9ab716dfc8b` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__f31180.json` | 358 | `66831cc8d4d5` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__bc_best__f50099.json` | 360 | `26867cb79940` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__best__28cc37.json` | 355 | `d44883a4774e` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__tg__cand_e3.json` | 351 | `c85f29997929` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__d00d1c__vs__v8_c_distill_u200.json` | 357 | `580fbd1264c4` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__vs__ab3f_distill_bc__d00d1c.json` | 353 | `e7ab4852e0d2` |
| `work/v11_eval_panel/baseline_run/ab3f_distill_bc__vs__tg__bc_best.json` | 343 | `07a6d42dc63a` |
| … 共 105 项 | | |

### 1d5 · V11Ln8-1 评测面板 · historical_run / external_proxy_run

小计：**4 个文件 / 0.01 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/historical_run/all.jsonl` | 5349 | `9817f24b332a` |
| `work/v11_eval_panel/historical_run/face2_summary.json` | 5087 | `437d2fcfa61c` |
| `work/v11_eval_panel/external_proxy_run/all.jsonl` | 889 | `ee678e177aaf` |
| `work/v11_eval_panel/external_proxy_run/face2_external_proxy.json` | 1141 | `20b36c8d8d2b` |

### 1d6 · V11Ln8-1 冻结集权重副本（12 个 .onnx，只读副本非源文件）

小计：**12 个文件 / 12.63 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_eval_panel/models/ab3f_distill_bc__d00d1c.onnx` | 1103676 | `d00d1c7e23e8` |
| `work/v11_eval_panel/models/tg__bc_best.onnx` | 1103676 | `ceaf47fbf467` |
| `work/v11_eval_panel/models/tg__bc_best__01b3e0.onnx` | 1103676 | `01b3e04a8941` |
| `work/v11_eval_panel/models/tg__bc_best__2276e7.onnx` | 1103677 | `2276e768b8a3` |
| `work/v11_eval_panel/models/tg__bc_best__299285.onnx` | 1103676 | `2992852d27d9` |
| `work/v11_eval_panel/models/tg__bc_best__dca1f2.onnx` | 1103677 | `dca1f2c69d9c` |
| `work/v11_eval_panel/models/tg__bc_best__f31180.onnx` | 1103676 | `f31180630189` |
| `work/v11_eval_panel/models/tg__bc_best__f50099.onnx` | 1103676 | `f50099d049d6` |
| `work/v11_eval_panel/models/tg__best__28cc37.onnx` | 1103676 | `28cc376bec1d` |
| `work/v11_eval_panel/models/tg__cand_best.onnx` | 1103676 | `9b14e450ebe0` |
| `work/v11_eval_panel/models/tg__cand_e3.onnx` | 1103676 | `7eae9d782d47` |
| `work/v11_eval_panel/models/tg__cand_e9.onnx` | 1103676 | `526e843d08f2` |

### 1e1 · V11Ln8-2 三层强度 · work 产物

小计：**6 个文件 / 0.09 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_three_tiers/SHA256SUMS.txt` | 818 | `60b0bea14206` |
| `work/v11_three_tiers/compute.py` | 16323 | `5bae14c46da4` |
| `work/v11_three_tiers/compute_stdout.txt` | 4633 | `e625b37101a2` |
| `work/v11_three_tiers/exploitability.json` | 35336 | `e89c6ff4aa96` |
| `work/v11_three_tiers/longterm.json` | 27239 | `85686d04a042` |
| `work/v11_three_tiers/tiers.json` | 4945 | `6e2880fc988e` |

### 1e2 · V11Ln8-2 三层强度 · facts + 报告

小计：**3 个文件 / 0.02 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `facts/三层强度-抗剥削.md` | 7498 | `10d62cef27bd` |
| `facts/三层强度-长期存活.md` | 6110 | `a7f0ce9a2bc3` |
| `reports/2026-12-22-V11L8-2-三层强度.md` | 9998 | `07de27bd4181` |

### 1f1 · V11Ln8-3 跨 seed · 顶层脚本与 JSON（14 个）

小计：**14 个文件 / 0.49 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_seed_robust/cross_seed_analysis.json` | 422751 | `cc17c9368886` |
| `work/v11_seed_robust/cross_seed_analysis.py` | 10107 | `9479f39a7328` |
| `work/v11_seed_robust/cross_seed_final.py` | 8801 | `ef23b7b89872` |
| `work/v11_seed_robust/fidelity_check.py` | 2527 | `60fd194e2637` |
| `work/v11_seed_robust/report_numbers.json` | 30773 | `d5f35128c6ba` |
| `work/v11_seed_robust/report_numbers.py` | 7384 | `89d701731b36` |
| `work/v11_seed_robust/ring_check.py` | 3723 | `a317019ad155` |
| `work/v11_seed_robust/ring_membership.json` | 2882 | `d0874a5a96ed` |
| `work/v11_seed_robust/run_seed.py` | 6973 | `e4b0fd6b7e69` |
| `work/v11_seed_robust/run_side.py` | 6087 | `442579da78c9` |
| `work/v11_seed_robust/side_analysis.json` | 2678 | `39752c230a30` |
| `work/v11_seed_robust/side_analysis.py` | 5107 | `0e0fbdc27711` |
| … 共 14 项 | | |

### 1f2 · V11Ln8-3 跨 seed · ring65 三 seed 聚合 all.jsonl

小计：**3 个文件 / 1.92 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_seed_robust/ring65/seed1/all.jsonl` | 634579 | `512630fd7669` |
| `work/v11_seed_robust/ring65/seed2/all.jsonl` | 634708 | `1083067f1f8d` |
| `work/v11_seed_robust/ring65/side_seed0/all.jsonl` | 739533 | `3b31094c9c31` |

### 1f3 · V11Ln8-3 跨 seed · ring65 逐对明细（8320 个 .json）

小计：**8320 个文件 / 5.44 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__residual_fusion_ppo.json` | 341 | `5fafd12b9b97` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__1be674.json` | 341 | `67eb056daefd` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__2de87c.json` | 339 | `968dce70853e` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__42fc25.json` | 340 | `547649eba7cb` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__5088a5.json` | 339 | `5a59ee82ceb0` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__76dea2.json` | 341 | `7baf247f4893` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__8422ab.json` | 340 | `dbf06d786c7f` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__c02271.json` | 339 | `1986c77e856a` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__c20e4b.json` | 341 | `ba78078fef33` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__d1f269.json` | 324 | `3653aa8ef41f` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__d22d8f.json` | 339 | `0f591b520ffd` |
| `work/v11_seed_robust/ring65/seed1/SOTA__vs__tg__bc_best__e79ef4.json` | 340 | `ee6eac914f8b` |
| … 共 8320 项 | | |

### 1f4 · V11Ln8-3 跨 seed · top20_faithful / seed1 / seed2 三组（573 个）

小计：**764 个文件 / 0.47 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__bc_best__76dea2.json` | 341 | `360b432948dd` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__koth_probe_lock3.json` | 340 | `478f81a0b5f2` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1000.json` | 328 | `ad8cab21035d` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1100.json` | 330 | `7ce0f86cdbef` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1200.json` | 326 | `b4ccf7a6a1b2` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1300.json` | 327 | `a30081ecfcb2` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1400.json` | 329 | `823f5fc95105` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u1500.json` | 331 | `837b7de16829` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__u300.json` | 327 | `a387b7233cf9` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__v8l3-1_trinity_merge.json` | 345 | `122d1196bf36` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__tg__v8l3-3_distill_koth_fill_dead.json` | 355 | `64c38893517c` |
| `work/v11_seed_robust/top20_faithful/seed1/SOTA__vs__v8_c_distill_u200.json` | 340 | `1181c7a97870` |
| … 共 764 项 | | |

### 1f5 · V11Ln8-3 跨 seed · facts + 报告

小计：**2 个文件 / 0.02 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `facts/跨seed环稳健性.md` | 11200 | `ab6278b5a62b` |
| `reports/2026-12-22-V11Ln8-3-跨seed环稳健性.md` | 11986 | `c6b2c0da0e60` |

### 1g1 · V12Ln1-1 · 7 份陪练对手 ONNX

小计：**7 个文件 / 7.37 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v12_opponent_distill/models/opponent_19ce75dc7ad2_bc.onnx` | 1103677 | `fecaf4a66f24` |
| `work/v12_opponent_distill/models/opponent_5bb5669fb483_bc.onnx` | 1103677 | `1042c0f68541` |
| `work/v12_opponent_distill/models/opponent_75d79f980cc2_bc.onnx` | 1103677 | `152f20222395` |
| `work/v12_opponent_distill/models/opponent_ab3f71d94118_bc.onnx` | 1103677 | `54eda3820183` |
| `work/v12_opponent_distill/models/opponent_dc75b2d2a362_bc.onnx` | 1103677 | `c01d3ab8bfa1` |
| `work/v12_opponent_distill/models/opponent_ddcfc0990d7b_bc.onnx` | 1103677 | `ae0a43b24417` |
| `work/v12_opponent_distill/models/opponent_e8c466b27e36_bc.onnx` | 1103677 | `5d04103168ec` |

### 1g2 · V12Ln1-1 · registry.json + funnel_report.json

小计：**2 个文件 / 0.20 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v12_opponent_distill/registry.json` | 30986 | `2f1dbafe4d7b` |
| `work/v12_opponent_distill/funnel_report.json` | 178872 | `39a795ba3e6d` |

### 1g3 · V12Ln1-1 · 导出审计与门禁 meta（9 个）

小计：**9 个文件 / 0.03 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v12_opponent_distill/meta/export_audit_19ce75dc7ad2.json` | 1634 | `a8ab1da5781e` |
| `work/v12_opponent_distill/meta/export_audit_5bb5669fb483.json` | 1636 | `972637e0437d` |
| `work/v12_opponent_distill/meta/export_audit_75d79f980cc2.json` | 1635 | `91bb56b5baf1` |
| `work/v12_opponent_distill/meta/export_audit_ab3f71d94118.json` | 1637 | `11168c2bbbeb` |
| `work/v12_opponent_distill/meta/export_audit_dc75b2d2a362.json` | 1635 | `c82980fdf6b5` |
| `work/v12_opponent_distill/meta/export_audit_ddcfc0990d7b.json` | 1622 | `7604564f5a80` |
| `work/v12_opponent_distill/meta/export_audit_e8c466b27e36.json` | 1634 | `4cc7c7993436` |
| `work/v12_opponent_distill/meta/export_audits.json` | 12437 | `5973857b0f99` |
| `work/v12_opponent_distill/meta/gate_report.json` | 6863 | `f8d64dafc166` |

### 1g4 · V12Ln1-1 · 脚本（6 个 .py）

小计：**6 个文件 / 0.04 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/v12_opponent_distill/scripts/availability_server.py` | 15089 | `8176d0284930` |
| `work/v12_opponent_distill/scripts/export_bc_targets.py` | 7625 | `8acda4856818` |
| `work/v12_opponent_distill/scripts/gate_targets.py` | 5333 | `c0f5a8c08539` |
| `work/v12_opponent_distill/scripts/generate_registry.py` | 6067 | `7164d2569afa` |
| `work/v12_opponent_distill/scripts/pull_replays.py` | 2588 | `a3ac2b8713a6` |
| `work/v12_opponent_distill/scripts/run_availability.py` | 1583 | `b87d621b1956` |

### 1g5 · V12Ln1-1 · 报告

小计：**1 个文件 / 0.01 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md` | 13370 | `ec123a44efa9` |

### 1h1 · 我方自有 ONNX · outputs/ 顶层（68 份）

小计：**68 个文件 / 28.54 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `outputs/koth_aggressive.onnx` | 26155 | `7111acd9bd57` |
| `outputs/l3_scaling_u200.onnx` | 1103676 | `4579ff09d05e` |
| `outputs/l3_scaling_u2000.onnx` | 1103676 | `32aa0da75c71` |
| `outputs/l3_scaling_u20000.onnx` | 1103676 | `80cf4e8b70c0` |
| `outputs/pure_d_u200.onnx` | 1103677 | `32460f37a4b4` |
| `outputs/pure_d_u40.onnx` | 1103677 | `dd8bbd16eec0` |
| `outputs/residual_fusion.onnx` | 427497 | `576ad0f61557` |
| `outputs/residual_fusion_ppo.onnx` | 420666 | `347f10230af3` |
| `outputs/residual_fusion_ppo400.onnx` | 420666 | `2b42255b5dc2` |
| `outputs/residual_fusion_unfreeze_ppo.onnx` | 420666 | `b95a9c99cfe5` |
| `outputs/residual_transformer_coop_init.onnx` | 407038 | `1b62e4f38866` |
| `outputs/residual_transformer_coop_ppo.onnx` | 409524 | `e8280e5488a3` |
| … 共 68 项 | | |

### 1h2 · 我方自有 ONNX · outputs/ 子目录（38 份：goodd/goodd_bc/teacher/exploit/t_L7_*）

小计：**38 个文件 / 22.63 MB**

本组条目超过 12 项，逐条清单见附录 A（同目录 `manifest-A-appendix-A.md`）。前 12 项示例：

| 路径 | 字节 | sha12 |
|---|---:|---|
| `outputs/exploit/exploit_A10_koth_stack.onnx` | 34819 | `f81d5d407320` |
| `outputs/exploit/exploit_A6_overkill_refund.onnx` | 32784 | `7787142eff06` |
| `outputs/goodd/baseline_assault.onnx` | 4789612 | `9324d09e3470` |
| `outputs/goodd/baseline_sniper.onnx` | 4789612 | `7815da5750e9` |
| `outputs/goodd_bc/assault.onnx` | 1103677 | `39ef003d7b5b` |
| `outputs/goodd_bc/sniper.onnx` | 1103677 | `b9acae332c58` |
| `outputs/t_L7_ctrl/u040.onnx` | 420666 | `8fc3b408bbfb` |
| `outputs/t_L7_ctrl/u080.onnx` | 420666 | `2714a47752b9` |
| `outputs/t_L7_ctrl/u120.onnx` | 420666 | `fa3af3c636e2` |
| `outputs/t_L7_ctrl/u160.onnx` | 420666 | `188da90ca4ec` |
| `outputs/t_L7_ctrl/u200.onnx` | 420666 | `4350b2d7a2e8` |
| `outputs/t_L7_teacher/u002.onnx` | 420667 | `667d5a5bcb32` |
| … 共 38 项 | | |

### 1h3 · 我方自有 ONNX · work 侧成品（3 份）

小计：**3 个文件 / 3.16 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `work/distill_ab3f/outputs/ab3f_distill_bc.onnx` | 1103676 | `69597231b61e` |
| `work/v10ln1/outputs/v10ln1_mixed_bc.onnx` | 1103676 | `68af967ebcca` |
| `work/distill_ab3f_run111/outputs/ab3f_distill_bc.onnx` | 1103676 | `d00d1c7e23e8` |

### 1i · 克制图离线 HTML（3 份）

小计：**3 个文件 / 0.27 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `reports/克制图/Ln2_克制图_离线.html` | 243183 | `8f99263253e5` |
| `reports/克制图/Ln5_克制图_离线.html` | 41502 | `84d8c0203948` |
| `reports/克制图/README.md` | 2263 | `f28c1e068d7f` |

### 1.j 我方自有 ONNX · sha12 ↔ 规范名对照（CONVENTIONS §3c）

§3c 格式 `<role>_<src_sha12>[_<variant>]`。历史模型不追溯改名，但按 §3c 硬规则 1 登记「规范名 + 别名」。
下表的 sha12 取自本机实测；「规范名」列中带 `opponent_` 前缀的 7 份已是 §3c 合规命名，其余为建议补登的规范名。

| 本地路径 | sha12 | 建议规范名（§3c） | 现有别名 / 出处 |
|---|---|---|---|
| `outputs/v8_pipeline_s43_u200.onnx` | `021c30959300` | `candidate_021c30959300` | 历史命名，未登记 |
| `outputs/rule_based.onnx` | `0c7ca227d31e` | `candidate_0c7ca227d31e` | 历史命名，未登记 |
| `outputs/v9l1-1_puct_ppo.onnx` | `0dfb542df7b7` | `candidate_0dfb542df7b7` | 历史命名，未登记 |
| `outputs/v5_pool_full_ppo.onnx` | `106e245f47fb` | `candidate_106e245f47fb` | 历史命名，未登记 |
| `outputs/v5_unfreeze_param_u200.onnx` | `1527e81614f4` | `candidate_1527e81614f4` | 历史命名，未登记 |
| `outputs/t_L7_ctrl/u160.onnx` | `188da90ca4ec` | `candidate_188da90ca4ec` | 历史命名，未登记 |
| `outputs/residual_transformer_coop_init.onnx` | `1b62e4f38866` | `candidate_1b62e4f38866` | 历史命名，未登记 |
| `outputs/t_b505_poolB_u80_ppo.onnx` | `1cca23166150` | `candidate_1cca23166150` | 历史命名，未登记 |
| `outputs/v8l3-1_trinity_merge.onnx` | `1d8068eb97ce` | `candidate_1d8068eb97ce` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_gmlp_u200_ppo.onnx` | `20a7eca620a0` | `candidate_20a7eca620a0` | 历史命名，未登记 |
| `outputs/t_L7_ctrl/u080.onnx` | `2714a47752b9` | `candidate_2714a47752b9` | 历史命名，未登记 |
| `outputs/v9l1-1_puct_distill.onnx` | `2795daf7f384` | `candidate_2795daf7f384` | 历史命名，未登记 |
| `outputs/t_L7_teacher15smoke/u002.onnx` | `28952ab722a7` | `candidate_28952ab722a7` | 历史命名，未登记 |
| `outputs/residual_fusion_ppo400.onnx` | `2b42255b5dc2` | `candidate_2b42255b5dc2` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u800.onnx` | `2dc62e219ae2` | `candidate_2dc62e219ae2` | 历史命名，未登记 |
| `outputs/pure_d_u200.onnx` | `32460f37a4b4` | `candidate_32460f37a4b4` | 历史命名，未登记 |
| `outputs/l3_scaling_u2000.onnx` | `32aa0da75c71` | `candidate_32aa0da75c71` | 历史命名，未登记 |
| `outputs/residual_fusion_ppo.onnx` | `347f10230af3` | `candidate_347f10230af3` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_gmlp_u40_ppo.onnx` | `358f655f5876` | `candidate_358f655f5876` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u1200.onnx` | `376afd7cebec` | `candidate_376afd7cebec` | 历史命名，未登记 |
| `outputs/goodd_bc/assault.onnx` | `39ef003d7b5b` | `candidate_39ef003d7b5b` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_cnn_u40_ppo.onnx` | `3d56cf54db41` | `candidate_3d56cf54db41` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u400.onnx` | `3e85d977048c` | `candidate_3e85d977048c` | 历史命名，未登记 |
| `outputs/t_h10_ladder_ppo.onnx` | `414ff9cebc66` | `candidate_414ff9cebc66` | 历史命名，未登记 |
| `outputs/t_L7_ctrl/u200.onnx` | `4350b2d7a2e8` | `candidate_4350b2d7a2e8` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_cnn_u200_ppo.onnx` | `44982da3e39b` | `candidate_44982da3e39b` | 历史命名，未登记 |
| `outputs/l3_scaling_u200.onnx` | `4579ff09d05e` | `candidate_4579ff09d05e` | 历史命名，未登记 |
| `outputs/v8l2-2_grab_only.onnx` | `46037858ba06` | `candidate_46037858ba06` | 历史命名，未登记 |
| `outputs/v8_pipeline_s42_u200.onnx` | `470c48511260` | `candidate_470c48511260` | 历史命名，未登记 |
| `outputs/t_L7_teacher/u040.onnx` | `502ca0fdfbf0` | `candidate_502ca0fdfbf0` | 历史命名，未登记 |
| `outputs/v8l2-4_koth_fill_sniper_dead.onnx` | `532db97e4505` | `candidate_532db97e4505` | 历史命名，未登记 |
| `outputs/t_L7_teacher/u080.onnx` | `53e44a5072d5` | `candidate_53e44a5072d5` | 历史命名，未登记 |
| `outputs/rule_defend.onnx` | `54a94c5ad49b` | `candidate_54a94c5ad49b` | 历史命名，未登记 |
| `outputs/teacher/teacher_home_camp.onnx` | `54a94c5ad49b` | `candidate_54a94c5ad49b` | 历史命名，未登记 |
| `outputs/residual_fusion.onnx` | `576ad0f61557` | `candidate_576ad0f61557` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u300.onnx` | `591df6db9e4f` | `candidate_591df6db9e4f` | 历史命名，未登记 |
| `outputs/v8l1-4_cover_cut_assault_strong.onnx` | `5a894ef58f03` | `candidate_5a894ef58f03` | 历史命名，未登记 |
| `outputs/t_b505_poolA_ppo.onnx` | `5ccaa33169d2` | `candidate_5ccaa33169d2` | 历史命名，未登记 |
| `outputs/v8l3-2_distill_sniperhold.onnx` | `60f799118e68` | `candidate_60f799118e68` | 历史命名，未登记 |
| `outputs/teacher/teacher_combined.onnx` | `625957e98016` | `candidate_625957e98016` | 历史命名，未登记 |
| `outputs/v8_c_distill_u200.onnx` | `652e63f72cd3` | `candidate_v8_c_distill_u200` | v8_c_distill_u200（frozen_set rank#17，唯一 in_ring） |
| `outputs/t_L7_teacher/u002.onnx` | `667d5a5bcb32` | `candidate_667d5a5bcb32` | 历史命名，未登记 |
| `work/v10ln1/outputs/v10ln1_mixed_bc.onnx` | `68af967ebcca` | `candidate_mixed_bc` | mixed_bc（frozen_set rank#1）别名 tg__bc_best__68af96 |
| `work/distill_ab3f/outputs/ab3f_distill_bc.onnx` | `69597231b61e` | `candidate_ab3f_distill_bc` | ab3f_distill_bc（frozen_set 冻结集 rank#4） |
| `outputs/t_L7_teacher15/u1000.onnx` | `709275625281` | `candidate_709275625281` | 历史命名，未登记 |
| `outputs/koth_aggressive.onnx` | `7111acd9bd57` | `candidate_7111acd9bd57` | 历史命名，未登记 |
| `outputs/v8l1-5_survival_sniper.onnx` | `733449b01542` | `candidate_733449b01542` | 历史命名，未登记 |
| `outputs/t_h10_smoke_ladder_ppo.onnx` | `765840e55b63` | `candidate_765840e55b63` | 历史命名，未登记 |
| `outputs/exploit/exploit_A6_overkill_refund.onnx` | `7787142eff06` | `candidate_7787142eff06` | 历史命名，未登记 |
| `outputs/v8l3-3_distill_koth_fill_dead.onnx` | `77970e539478` | `candidate_77970e539478` | 历史命名，未登记 |
| `outputs/goodd/baseline_sniper.onnx` | `7815da5750e9` | `candidate_7815da5750e9` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_conformer_u200_ppo.onnx` | `794fdd44d31d` | `candidate_794fdd44d31d` | 历史命名，未登记 |
| `outputs/v8l1-2_conformer100_u200_ppo.onnx` | `794fdd44d31d` | `candidate_794fdd44d31d` | 历史命名，未登记 |
| `outputs/t_b505_poolB_u40_ppo.onnx` | `7c2893feb764` | `candidate_7c2893feb764` | 历史命名，未登记 |
| `outputs/t_L7_teacher/u200.onnx` | `7ecdd884647e` | `candidate_7ecdd884647e` | 历史命名，未登记 |
| `outputs/v5_unfreeze_param_u40.onnx` | `7f1c5df5bf1a` | `candidate_7f1c5df5bf1a` | 历史命名，未登记 |
| `outputs/v8l2-1_hazard_escape.onnx` | `80b682fd0147` | `candidate_80b682fd0147` | 历史命名，未登记 |
| `outputs/l3_scaling_u20000.onnx` | `80cf4e8b70c0` | `candidate_80cf4e8b70c0` | 历史命名，未登记 |
| `outputs/t_L7_teacher15smoke/u001.onnx` | `855884b95760` | `candidate_855884b95760` | 历史命名，未登记 |
| `outputs/rule_noisy.onnx` | `8620166857c0` | `candidate_8620166857c0` | 历史命名，未登记 |
| `outputs/t_L7_ctrl/u040.onnx` | `8fc3b408bbfb` | `candidate_8fc3b408bbfb` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u500.onnx` | `911b663d9423` | `candidate_911b663d9423` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u1400.onnx` | `92b8d4bc8c45` | `candidate_92b8d4bc8c45` | 历史命名，未登记 |
| `outputs/goodd/baseline_assault.onnx` | `9324d09e3470` | `candidate_9324d09e3470` | 历史命名，未登记 |
| `outputs/v5_kl_off_only_ppo.onnx` | `93c2c9e3e2ca` | `candidate_93c2c9e3e2ca` | 历史命名，未登记 |
| `outputs/v8l2-2_doorgrab.onnx` | `95a16c4f4782` | `candidate_95a16c4f4782` | 历史命名，未登记 |
| `outputs/teacher/teacher_crit_faithful.onnx` | `98dd93e21ce7` | `candidate_98dd93e21ce7` | 历史命名，未登记 |
| `outputs/v8_pipeline_s42_u40.onnx` | `994e5e02a684` | `candidate_994e5e02a684` | 历史命名，未登记 |
| `outputs/v8_pipeline_s43_u40.onnx` | `9a8d71dee3d3` | `candidate_9a8d71dee3d3` | 历史命名，未登记 |
| `outputs/teacher/teacher_crit_sniper.onnx` | `9c91ef34fe81` | `candidate_9c91ef34fe81` | 历史命名，未登记 |
| `outputs/t_h10_mixed_ppo.onnx` | `9d9485070d02` | `candidate_9d9485070d02` | 历史命名，未登记 |
| `outputs/t_0d6bcb26_conformer_u40_ppo.onnx` | `9e10b929c6d7` | `candidate_9e10b929c6d7` | 历史命名，未登记 |
| `outputs/v8l2-3_home_division.onnx` | `a217f762342d` | `candidate_a217f762342d` | 历史命名，未登记 |
| `outputs/v5_unfreeze_param_v2_u40.onnx` | `a737a01d2571` | `candidate_a737a01d2571` | 历史命名，未登记 |
| `outputs/v8l2-4_koth_fill_sniper.onnx` | `a74970f12e9a` | `candidate_a74970f12e9a` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u100.onnx` | `a9f6dbf465f6` | `candidate_a9f6dbf465f6` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u700.onnx` | `ae35af0d40fd` | `candidate_ae35af0d40fd` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u1300.onnx` | `b238cfa2a23b` | `candidate_b238cfa2a23b` | 历史命名，未登记 |
| `outputs/residual_fusion_unfreeze_ppo.onnx` | `b95a9c99cfe5` | `candidate_b95a9c99cfe5` | 历史命名，未登记 |
| `outputs/goodd_bc/sniper.onnx` | `b9acae332c58` | `candidate_b9acae332c58` | 历史命名，未登记 |
| `outputs/t_L7_teacher/u160.onnx` | `ba34f84d6857` | `candidate_ba34f84d6857` | 历史命名，未登记 |
| `outputs/rule_rush.onnx` | `babf989b6193` | `candidate_babf989b6193` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u900.onnx` | `c50067e4e56c` | `candidate_c50067e4e56c` | 历史命名，未登记 |
| `outputs/rule_aggressive.onnx` | `c6d7290f96af` | `candidate_c6d7290f96af` | 历史命名，未登记 |
| `outputs/v8l2-2_guard_only.onnx` | `c79f330b2b42` | `candidate_c79f330b2b42` | 历史命名，未登记 |
| `outputs/v8l3-4_combo_sniper_fragments.onnx` | `c7ac356ec481` | `candidate_c7ac356ec481` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u1500.onnx` | `c815ba37d19c` | `candidate_c815ba37d19c` | 历史命名，未登记 |
| `outputs/v5_unfreeze_only_u200.onnx` | `cc5cd8c7b7be` | `candidate_cc5cd8c7b7be` | 历史命名，未登记 |
| `work/distill_ab3f_run111/outputs/ab3f_distill_bc.onnx` | `d00d1c7e23e8` | `candidate_ab3f_distill_bc_d00d1c` | ab3f_distill_bc__d00d1c（frozen_set rank#6） |
| `outputs/t_L7_teacher15/u600.onnx` | `d4399a970261` | `candidate_d4399a970261` | 历史命名，未登记 |
| `outputs/residual_transformer_hist_init.onnx` | `d7d71c5d5567` | `candidate_d7d71c5d5567` | 历史命名，未登记 |
| `outputs/v8l1-6_engagement.onnx` | `d8ad0aade30b` | `candidate_d8ad0aade30b` | 历史命名，未登记 |
| `outputs/v8l1-4_cover_cut_assault.onnx` | `db82ad37026d` | `candidate_db82ad37026d` | 历史命名，未登记 |
| `outputs/pure_d_u40.onnx` | `dd8bbd16eec0` | `candidate_dd8bbd16eec0` | 历史命名，未登记 |
| `outputs/residual_transformer_init.onnx` | `e2e83f7c2ae3` | `candidate_e2e83f7c2ae3` | 历史命名，未登记 |
| `outputs/t_L7_teacher/u120.onnx` | `e80beb732c3c` | `candidate_e80beb732c3c` | 历史命名，未登记 |
| `outputs/residual_transformer_coop_ppo.onnx` | `e8280e5488a3` | `candidate_e8280e5488a3` | 历史命名，未登记 |
| `outputs/v5_unfreeze_only_u40.onnx` | `e922916cf14d` | `candidate_e922916cf14d` | 历史命名，未登记 |
| `outputs/residual_transformer_hist_ppo.onnx` | `e99e41056f6c` | `candidate_e99e41056f6c` | 历史命名，未登记 |
| `outputs/v5_unfreeze_param_v2_u200.onnx` | `ec89527bb77c` | `candidate_ec89527bb77c` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u200.onnx` | `ed49c601e8c8` | `candidate_ed49c601e8c8` | 历史命名，未登记 |
| `outputs/residual_transformer_ppo.onnx` | `f29d0a81fdfe` | `candidate_f29d0a81fdfe` | 历史命名，未登记 |
| `outputs/t_h10_smoke_mixed_ppo.onnx` | `f648100e6b65` | `candidate_f648100e6b65` | 历史命名，未登记 |
| `outputs/exploit/exploit_A10_koth_stack.onnx` | `f81d5d407320` | `candidate_f81d5d407320` | 历史命名，未登记 |
| `outputs/t_L7_ctrl/u120.onnx` | `fa3af3c636e2` | `candidate_fa3af3c636e2` | 历史命名，未登记 |
| `outputs/t_b505_poolB_teacher_ppo.onnx` | `fc2adefc10a8` | `candidate_fc2adefc10a8` | 历史命名，未登记 |
| `outputs/t_L7_teacher15/u1100.onnx` | `fc3abe51e430` | `candidate_fc3abe51e430` | 历史命名，未登记 |
| `outputs/rule_sniper_suppress.onnx` | `fe2a2a395a99` | `candidate_fe2a2a395a99` | 历史命名，未登记 |
| `outputs/rule_turtle.onnx` | `ff651616fa54` | `candidate_ff651616fa54` | 历史命名，未登记 |

**V12 陪练对手（已是 §3c 合规名）**：

| 规范名 | 本地路径 | sha12(产物) | 源 sha12 | 角色 |
|---|---|---|---|---|
| `opponent_e8c466b27e36_bc` | `work/v12_opponent_distill/models/opponent_e8c466b27e36_bc.onnx` | `5d04103168ec` | `e8c466b27e36` | 教师 |
| `opponent_75d79f980cc2_bc` | `work/v12_opponent_distill/models/opponent_75d79f980cc2_bc.onnx` | `152f20222395` | `75d79f980cc2` | 未来道具A |
| `opponent_ddcfc0990d7b_bc` | `work/v12_opponent_distill/models/opponent_ddcfc0990d7b_bc.onnx` | `ae0a43b24417` | `ddcfc0990d7b` | 未来道具B |
| `opponent_dc75b2d2a362_bc` | `work/v12_opponent_distill/models/opponent_dc75b2d2a362_bc.onnx` | `c01d3ab8bfa1` | `dc75b2d2a362` | 顶层擂主 |
| `opponent_5bb5669fb483_bc` | `work/v12_opponent_distill/models/opponent_5bb5669fb483_bc.onnx` | `1042c0f68541` | `5bb5669fb483` | 顶层擂主 |
| `opponent_19ce75dc7ad2_bc` | `work/v12_opponent_distill/models/opponent_19ce75dc7ad2_bc.onnx` | `fecaf4a66f24` | `19ce75dc7ad2` | 打老师冠军 |
| `opponent_ab3f71d94118_bc` | `work/v12_opponent_distill/models/opponent_ab3f71d94118_bc.onnx` | `54eda3820183` | `ab3f71d94118` | 打老师亚军的蒸馏源 |

> V12 侧校验：`work/v12_opponent_distill/runs/<src_sha12>/bc_best.onnx` 与 `models/opponent_<src_sha12>_bc.onnx` **7/7 逐字节相同**（sha12 一致），故 `runs/` 不必带。

---

## 2. 可选带（结论类，需脱敏审查）

### 2.0 分组汇总

| 组 | 文件数 | 大小 |
|---|---:|---:|
| 2a | 6 | 0.35 MB |
| 2b | 91 | 1.19 MB |
| 2c | 8 | 0.20 MB |
| 2d | 35 | 7.25 MB |
| 2e | 16 | 0.04 MB |
| 2f | 15 | 0.06 MB |
| 2g | 2 | 0.01 MB |
| 2h | 5 | 9.25 MB |
| 2i | 14 | 0.16 MB |
| **合计** | **192** | **18.51 MB** |

### 2a · 顶层结论类文档（6 份）

小计：**6 个文件 / 0.35 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `MEETING-NOTES.md` | 18586 | `7c3221c2d41b` |
| `DEVLOG.md` | 186084 | `d7ff99f419a9` |
| `HYPOTHESES.md` | 42773 | `3a8c3971a74e` |
| `SCOREBOARD.md` | 108284 | `8fa70463f27e` |
| `MODELS.md` | 7482 | `ade00869ed85` |
| `RESEARCH.md` | 6819 | `08ffa6170a93` |

### 2b · reports/ 事实·结论类报告（91 份 .md）

小计：**91 个文件 / 1.19 MB**

（本组 91 项，逐条清单见附录 A）

### 2c · reports/ 过程日志·调研提案类（8 份 .md）

小计：**8 个文件 / 0.20 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `reports/2026-12-17-BC拴绳方案.md` | 33037 | `149df005befc` |
| `reports/2026-12-17-scaling调研.md` | 26992 | `b6732343fd53` |
| `reports/2026-12-17-复盘工具调研.md` | 19044 | `39c450ec3e42` |
| `reports/2026-12-17-实战持续变强调研.md` | 25707 | `56747cd5564b` |
| `reports/2026-12-17-规则策略调研.md` | 33233 | `b9b5aebe16cd` |
| `reports/2026-12-17-课程学习提案.md` | 28692 | `813e47a43869` |
| `reports/2026-12-18-顶尖架构与融合训练调研.md` | 33803 | `dcf2072f6467` |
| `reports/2026-12-19-V8L1-2-探索卡.md` | 9601 | `0c1c38e13e7a` |

### 2d · reports/ 原始对局记录（35 份 .jsonl/.log，过程数据）

小计：**35 个文件 / 7.25 MB**

（本组 35 项，逐条清单见附录 A）

### 2e · atoms/（16 份知识卡片）

小计：**16 个文件 / 0.04 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `atoms/BC拴绳.md` | 2176 | `dde1ae7611e5` |
| `atoms/Bellman方程与自举.md` | 1837 | `1b8032ab77e3` |
| `atoms/GAE与搜索的区别.md` | 1846 | `a16d9835f94e` |
| `atoms/P与gamma-序贯决策的两个特殊分量.md` | 2106 | `08f05ab03224` |
| `atoms/TankGo-V2游戏规则.md` | 5123 | `2173d0f655e2` |
| `atoms/主动探索-改写概率分布.md` | 3601 | `3ba217a3a8e1` |
| `atoms/交叉熵损失-logp.md` | 2646 | `6c3fb83afae3` |
| `atoms/动作坍缩.md` | 1804 | `7426fd78b604` |
| `atoms/对手驱动的弱点暴露.md` | 3051 | `df5c660bd0cb` |
| `atoms/折扣因子与远期奖励.md` | 2982 | `f1ddafd568ca` |
| `atoms/标尺两难-过高与代理失真.md` | 3081 | `ca7f39be1d4c` |
| `atoms/残差头.md` | 2184 | `10c2ca813b01` |
| `atoms/残差连接.md` | 1798 | `2bb4bac0091f` |
| `atoms/约束起点与约束轨迹.md` | 2169 | `4c1541a82572` |
| `atoms/训练对手池与标尺对手池.md` | 2495 | `5620bd8541e4` |
| `atoms/重要性采样比率-从旧数据估新期望.md` | 2068 | `5b98f24ae371` |

### 2f · issues/（15 份任务书）

小计：**15 个文件 / 0.06 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `issues/V10Ln2-stage2-task.md` | 4490 | `8318dd5051b2` |
| `issues/V10Ln2-stage2b-task.md` | 4317 | `190895563aa4` |
| `issues/V10Ln2-stage2c-weighted-graph-task.md` | 6387 | `1ea45ceb66ef` |
| `issues/V10Ln4-closeout-task.md` | 5290 | `665f643d27a9` |
| `issues/V10Ln4-online-verify-task.md` | 5533 | `40aae9dd31ed` |
| `issues/V10Ln4-topup-task.md` | 4144 | `f19d9a0052bc` |
| `issues/V10Ln5-task.md` | 4769 | `2d71f806d63d` |
| `issues/V10Ln5b-weighted-graph-task.md` | 5405 | `6ce48275e90e` |
| `issues/V11Ln8-1-eval-panel-task.md` | 3503 | `cb4b261027e1` |
| `issues/V11Ln8-2-three-tiers-task.md` | 3948 | `be7b79ff961a` |
| `issues/V11Ln8-3-seed-robustness-task.md` | 3682 | `1149b1a391dc` |
| `issues/V12Ln1-1-top-opponent-distill-task.md` | 4647 | `7869e997803b` |
| `issues/V13-manifest-A-task.md` | 3216 | `531447bc91a2` |
| `issues/V13-manifest-B-task.md` | 2428 | `fb385159d10d` |
| `issues/V13-manifest-C-task.md` | 3151 | `aa954db9ead7` |

### 2g · PLANS/（2 份）

小计：**2 个文件 / 0.01 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `PLANS/V1-planning.md` | 7151 | `693ff815911a` |
| `PLANS/V1a-planning.md` | 6493 | `dc8586829117` |

### 2h · docs/（5 份：2 svg + tankgo-ref/）

小计：**5 个文件 / 9.25 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `docs/discount_factor.svg` | 61663 | `29b5340430c2` |
| `docs/neg_log_p_plot.svg` | 42075 | `ac562e3e14ee` |
| `docs/tankgo-ref/GooDd/baseline_assault.onnx` | 4789612 | `9324d09e3470` |
| `docs/tankgo-ref/GooDd/baseline_sniper.onnx` | 4789612 | `7815da5750e9` |
| `docs/tankgo-ref/tankgo.md` | 17094 | `db6810ea836c` |

### 2i · 其它零散说明（14 份）

小计：**14 个文件 / 0.16 MB**

| 路径 | 字节 | sha12 |
|---|---:|---|
| `PLAN.md` | 2756 | `3bc3fed2ec32` |
| `GAME-RULES.md` | 8444 | `2671722818f7` |
| `BENCHMARK-DESIGN.md` | 8254 | `200610a04074` |
| `HYPOTHESIS-TREE-USAGE.md` | 4434 | `425d102cfec8` |
| `timeline.md` | 4978 | `9c0c053f8647` |
| `sessions.md` | 5583 | `36a4862bdd14` |
| `一些说明.md` | 238 | `1e0bf4ee0332` |
| `战时情报.md` | 4021 | `2cb6781ceaef` |
| `REPORT-TEMPLATE.md` | 5852 | `b9e5072da810` |
| `archive/HANDOVER-2026-12-21.md` | 14242 | `361370277c7d` |
| `external-suggestions__agent-codex__model-gpt-6__time-20261219-120633/README.md` | 8355 | `3266a53b034e` |
| `replay_viewer/README.md` | 5977 | `c2cd2746e762` |
| `replay_viewer/index.html` | 44714 | `05f29bae5d28` |
| `replay_viewer/offline.html` | 44722 | `d9abfd6f4f9c` |

### 2.k DEVLOG.md 摘要 vs 全文 —— 建议

**实测：`DEVLOG.md` = 186,084 字节（181.7 KB，101 个 `## ` 小节），确实已 >160 KB。**

按日期分桶的体量（实测字节）：

| 日期桶 | 字节 | KB |
|---|---:|---:|
| 2026-12-11 | 289 | 0.3 |
| 2026-12-17 | 26174 | 25.6 |
| 2026-12-18 | 70793 | 69.1 |
| 2026-12-19 | 53698 | 52.4 |
| 2026-12-20 | 1764 | 1.7 |
| 2026-12-21 | 9557 | 9.3 |
| 2026-12-22 | 22459 | 21.9 |

**建议：带「V10/V11/V12 段摘要」，不带全文。** 理由：

1. **新项目以 V11 为起点**，V10/V11/V12 段（11962 字节 / 11.7 KB，占全文 6.5%）是当前状态的关键上下文，**必须带**。
2. V1–V9 段（12-17 ~ 12-19，共 168.9 KB）本质是**过程日志**：大量「判据 (b) 负结果」「踩坑复盘」。它们对新项目的**判据纪律**有参考价值，但**结论已沉淀在 `facts/`、`reports/` 与 `atoms/` 里**，全文带进 public 仓既冗余又扩大脱敏面。
3. `DEVLOG.md` 命中脱敏黑名单（服务器主机名 / 公网 IP / 账号 team_id 明文），全文带进 public 必然触发审查；只带 V10/V11/V12 段可把审查面缩到约 4 个小节。

**具体做法**：把 `DEVLOG.md` 的 V10/V11/V12 段抽成 `docs/DEVLOG-V10-V12.md`（约 11.7 KB），原始 `DEVLOG.md` 留原地当历史；若阿哲要「判据纪律」的完整脉络，再单独抽 V1–V9 的**负结果标题行**（每节仅标题+判据结论，不带正文）。

### 2.l reports/ 下其它报告的「事实·结论」vs「过程日志」分类

分类判据：文件名含 `调研/提案/方案/综述/探索/计划/教程/用法/设计/规范` 且不含 `验真/实测/诊断/分析/对照` → 判**过程日志**；其余 .md → 判**事实·结论**；`-raw.jsonl` → 判**原始过程数据**。

| 分类 | 文件数 | 大小 | 说明 |
|---|---:|---:|---|
| 事实·结论（.md） | 91 | 1.19 MB | 报告正文，含数字与判据结论 |
| 过程日志（.md） | 8 | 0.20 MB | 调研/提案/方案/探索类，无最终判据 |
| 原始过程数据（.jsonl 等） | 35 | 7.25 MB | 逐场原始记录，**不进 git**（大且噪声高） |

**过程日志 8 份清单**（若要精简，可只带结论、不带过程）：

- `reports/2026-12-17-BC拴绳方案.md`（33037 B）
- `reports/2026-12-17-scaling调研.md`（26992 B）
- `reports/2026-12-17-复盘工具调研.md`（19044 B）
- `reports/2026-12-17-实战持续变强调研.md`（25707 B）
- `reports/2026-12-17-规则策略调研.md`（33233 B）
- `reports/2026-12-17-课程学习提案.md`（28692 B）
- `reports/2026-12-18-顶尖架构与融合训练调研.md`（33803 B）
- `reports/2026-12-19-V8L1-2-探索卡.md`（9601 B）

---

## 3. 不带（留原地当历史）

### 3.1 汇总

| 条目 | 文件数 | 大小 | 原因 |
|---|---:|---:|---|
| kanban_*_scratch/ （70 个目录全部） | 9174 | 5940.98 MB | 其中 kanban_t_6f3c172b_scratch 5.05 GB、kanban_t_72f85d56_scratch 541 MB；其余 68 个合计 <32 MB |
| data/ （线上回放原始数据） | 3237 | 942.60 MB | 952 MB 级回放，新项目可从 collector 重新拉 |
| train/ （训练运行产物） | 383 | 247.58 MB | 含旧 PPO/BC runs 与 .pt 权重 |
| .git/ （版本历史） | 823 | 5.14 MB | 新项目独立 git init |
| .pytest_cache/ | 4 | 0.00 MB | 缓存 |
| monitor/ （监控面板 + .secret.json） | 12 | 0.08 MB | 含凭据文件，见表 4 |
| replay_viewer/ （除 index.html/offline.html 已列入 2i 外其余脚本） | — | — | 两 HTML 已在可选带；serve.py 等脚本与本地地址不进 public |
| scratch_lv0_v9l1_1/ （一次性本地脚本） | 5 | 0.30 MB | 含硬编码凭据，见表 4 |
| work/ 下非 V11/V12 的部分（10 个目录） | 1642 | 172.98 MB | 大目录见 §3.2 |
| work/v12_opponent_distill/replays/ （训练用回放副本） | 5239 | 47.84 MB | 新项目可从 collector 重拉 |
| work/v12_opponent_distill/data/ （7 份 .npz 训练集） | 7 | 72.61 MB | 可由 replays + 脚本重建 |
| work/v12_opponent_distill/runs/ （7 个 run 目录，含 .pt 与重复 onnx） | 28 | 22.19 MB | 其中 7 份 bc_best.onnx 与 models/ 逐字节相同，已在必带 |
| work/v11_eval_panel/scripts/train/ （vendored tankgo_rl 源码快照 + __pycache__） | 30 | 0.39 MB | 可从 tankgo-server 拉源码；pyc 不带 |
| **合计** | — | **7.28 GB** | |

### 3.2 work/ 下非 V11/V12 的部分（10 个目录）

| 目录 | 文件数 | 大小 |
|---|---:|---:|
| `work/v10ln1` | 145 | 64.29 MB |
| `work/distill_ab3f` | 1398 | 59.75 MB |
| `work/v10ln5` | 39 | 38.25 MB |
| `work/v10ln2_stage2c` | 14 | 7.98 MB |
| `work/v10ln2_stage2` | 16 | 1.38 MB |
| `work/distill_ab3f_run111` | 6 | 1.12 MB |
| `work/v10ln2_stage2b` | 10 | 0.13 MB |
| `work/v10ln4b_fused` | 6 | 0.04 MB |
| `work/v10ln4-closeout` | 7 | 0.04 MB |
| `work/scripts` | 1 | 0.01 MB |
| **合计** | **1642** | **172.98 MB** |

### 3.3 kanban_*_scratch/ 明细（Top 12，其余 58 个合计 <32 MB）

| 目录 | 文件数 | 大小 |
|---|---:|---:|
| `kanban_t_6f3c172b_scratch` | 333 | 5045.81 MB |
| `kanban_t_72f85d56_scratch` | 244 | 540.55 MB |
| `kanban_t_321e6a97_scratch` | 172 | 70.74 MB |
| `kanban_t_e7af1292_scratch` | 1996 | 68.95 MB |
| `kanban_t_b2f96acc_scratch` | 276 | 56.62 MB |
| `kanban_t_b0864cf7_scratch` | 320 | 47.60 MB |
| `kanban_t_t_b4e0ec64_scratch` | 2937 | 24.95 MB |
| `kanban_t_124d943d_scratch` | 365 | 23.90 MB |
| `kanban_t_0d6bcb26_scratch` | 70 | 10.97 MB |
| `kanban_t_c8d375ca_scratch` | 269 | 7.04 MB |
| `kanban_t_a39c27d8_scratch` | 45 | 6.01 MB |
| `kanban_t_10f4e50b_scratch` | 283 | 5.98 MB |
| **其余 58 个** | 1864 | 31.85 MB |
| **合计（70 个目录）** | **9174** | **5.80 GB** |

### 3.4 本仓总体积

| 口径 | 文件数 | 大小 |
|---|---:|---:|
| 全仓（不含 .git） | 29407 | 7.38 GB |
| 必带 | 9392 | 83.61 MB |
| 可选带 | 192 | 18.51 MB |
| 不带 | — | 7.28 GB |

---

## 4. 脱敏黑名单（绝对不进 public 仓库）

### 4.1 扫描口径

- **扫描面**：本仓 9834 个文本文件（已排除 `.git/`、`data/`、`train/`、`__pycache__/`、`kanban_*_scratch/`）。
- **判定器**：值级正则，命中只报「文件路径 + 命中类型名」，**不打印任何匹配内容、不打印匹配值**。
- **命中类型**（11 类，口径对齐清单 C §3.1）：凭据字面量 / PEM 私钥块 / 凭据文件名 / 账号 team_id 明文 / 服务器主机名 / 公网 IP 字面量 / 用户主目录绝对路径 / 本机用户目录路径 / URL 内嵌账号密码 / SSH 连接参数硬编码。
- **与清单 C 的关系**：`migration/manifest-C-shared-and-privacy.md` 是 sibling 卡产物，其 §3.2 给出 127 个 A 档（禁入原样）文件的**全量名单与命中类型**（shared 31 / server 5 / tank-game 91）。本表是 tank-game 本体的**独立复核**：本卡只扫 tank-game 本仓（不含 shared/server），且判定器比 C 略宽（额外启用「服务器主机名」的正则域匹配）。两份清单的 tank-game 部分口径一致，**以本表为 tank-game 本体的权威名单**；C 表的 shared/server 部分不受本表影响。

> **本清单自身的脱敏声明**：全文不出现 team_id 明文、密码明文、服务器地址明文、用户名明文；只出现「文件名 + 命中类型名」。

### 4.2 禁入清单（183 个文件）—— 只列路径 + 命中类型

| 命中类型 | 文件数 |
|---|---:|
| 公网 IP 字面量,凭据文件名,服务器主机名 | 1 |
| 公网 IP 字面量,服务器主机名,账号 team_id 明文 | 2 |
| 账号 team_id 明文 | 96 |
| 服务器主机名 | 29 |
| 公网 IP 字面量,服务器主机名 | 4 |
| 服务器主机名,账号 team_id 明文 | 20 |
| 凭据文件名 | 1 |
| 公网 IP 字面量 | 3 |
| SSH 连接参数硬编码,公网 IP 字面量,服务器主机名 | 1 |
| 公网 IP 字面量,账号 team_id 明文 | 1 |
| 用户主目录绝对路径 | 10 |
| 凭据字面量,服务器主机名,账号 team_id 明文 | 2 |
| SSH 连接参数硬编码,服务器主机名 | 8 |
| 凭据字面量,服务器主机名 | 1 |
| 用户主目录绝对路径,账号 team_id 明文 | 1 |
| 服务器主机名,用户主目录绝对路径,账号 team_id 明文 | 1 |
| SSH 连接参数硬编码,凭据字面量,服务器主机名 | 1 |
| SSH 连接参数硬编码,凭据字面量 | 1 |

**公网 IP 字面量,凭据文件名,服务器主机名（1 个）**

- `.pms.yml`

**公网 IP 字面量,服务器主机名,账号 team_id 明文（2 个）**

- `CONVENTIONS.md`
- `DEVLOG.md`

**账号 team_id 明文（96 个）**

- `HYPOTHESES.md`
- `STATUS.md`
- `facts/与Ln4对账.md`
- `facts/克制环结构.md`
- `reports/2026-12-17-H7H8-模型间对打.md`
- `reports/2026-12-17-M2-基模饱和.md`
- `reports/2026-12-17-πBC线上验真-raw.jsonl`
- `reports/2026-12-18-714b-sniper陪练接近局BC.md`
- `reports/2026-12-18-714b主动刷数据蒸馏对手BC.md`
- `reports/2026-12-18-L1-数据增密BC重训.md`
- `reports/2026-12-18-L6-练习赛验真-raw.jsonl`
- `reports/2026-12-18-L7-tm_u200-同分段验真-raw.jsonl`
- `reports/2026-12-18-L7-tm_u200-教师L0验真-raw.jsonl`
- `reports/2026-12-18-batch-queue执行器.md`
- `reports/2026-12-18-πBC-v3线上验真-raw.jsonl`
- `reports/2026-12-18-同分段L0基线-raw.jsonl`
- `reports/2026-12-18-四候选模型教师L0验真-raw.jsonl`
- `reports/2026-12-18-四胜机制前瞻验证-raw.jsonl`
- `reports/2026-12-18-教师小队L0基线-raw.jsonl`
- `reports/2026-12-18-样本外确认-raw.jsonl`
- `reports/2026-12-18-酱味大鸡10场验真-raw.jsonl`
- `reports/2026-12-19-V8L1-3-数据蒸馏合流卡.md`
- `reports/2026-12-19-V9Ln1-3-lv0真教师验真-raw.jsonl`
- `reports/2026-12-20-V9Ln1-4-lv0真教师验真-raw.jsonl`
- `reports/2026-12-21-ab3f新教师50场.md`
- `reports/2026-12-21-ab3f蒸馏L0验真-raw.jsonl`
- `reports/2026-12-21-ab3f蒸馏L0验真100场-raw.jsonl`
- `reports/2026-12-21-ab3f蒸馏L0验真100场.md`
- `reports/2026-12-22-V10Ln4-线上验真.md`
- `reports/2026-12-22-V10Ln4-补样本裁决.md`
- `reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md`
- `reports/V10Ln5-线上克制环.md`
- `scratch_lv0_v9l1_1/l0_matches_raw.jsonl`
- `work/distill_ab3f/map50/replays/m_08c36a48b17b.json`
- `work/distill_ab3f/map50/replays/m_0dd96c31dbdc.json`
- `work/distill_ab3f/map50/replays/m_194cf0f4d2f4.json`
- `work/distill_ab3f/map50/replays/m_19edb9abd155.json`
- `work/distill_ab3f/map50/replays/m_1dea1a53e291.json`
- `work/distill_ab3f/map50/replays/m_22f5a3c8d1f0.json`
- `work/distill_ab3f/map50/replays/m_2911dfbbc34a.json`
- `work/distill_ab3f/map50/replays/m_2a5bf325ecd2.json`
- `work/distill_ab3f/map50/replays/m_2ac79805a19b.json`
- `work/distill_ab3f/map50/replays/m_3171521c91fb.json`
- `work/distill_ab3f/map50/replays/m_40119a4aa9b0.json`
- `work/distill_ab3f/map50/replays/m_41de55c92728.json`
- `work/distill_ab3f/map50/replays/m_43537abb711b.json`
- `work/distill_ab3f/map50/replays/m_475256a8d223.json`
- `work/distill_ab3f/map50/replays/m_5b701b319996.json`
- `work/distill_ab3f/map50/replays/m_5d5d2b34a6dc.json`
- `work/distill_ab3f/map50/replays/m_6e852eb5701e.json`
- `work/distill_ab3f/map50/replays/m_6fc39e335dbb.json`
- `work/distill_ab3f/map50/replays/m_7140eb933773.json`
- `work/distill_ab3f/map50/replays/m_73170765eae8.json`
- `work/distill_ab3f/map50/replays/m_74dbc4a63c68.json`
- `work/distill_ab3f/map50/replays/m_7c6f229c9dde.json`
- `work/distill_ab3f/map50/replays/m_7e9106012196.json`
- `work/distill_ab3f/map50/replays/m_7fcd4ad68c3a.json`
- `work/distill_ab3f/map50/replays/m_8711c838d917.json`
- `work/distill_ab3f/map50/replays/m_8d4ba90f5785.json`
- `work/distill_ab3f/map50/replays/m_97430612e086.json`
- `work/distill_ab3f/map50/replays/m_9e84f69b771f.json`
- `work/distill_ab3f/map50/replays/m_a0d3c799346f.json`
- `work/distill_ab3f/map50/replays/m_a16876c950b8.json`
- `work/distill_ab3f/map50/replays/m_a6d49643d52b.json`
- `work/distill_ab3f/map50/replays/m_a9928471dcc8.json`
- `work/distill_ab3f/map50/replays/m_b157dd2051fa.json`
- `work/distill_ab3f/map50/replays/m_b17036be931c.json`
- `work/distill_ab3f/map50/replays/m_b853a7655172.json`
- `work/distill_ab3f/map50/replays/m_b86f1167a6f0.json`
- `work/distill_ab3f/map50/replays/m_ba0308d5dd9b.json`
- `work/distill_ab3f/map50/replays/m_c0f3c14189f7.json`
- `work/distill_ab3f/map50/replays/m_c4efd6ddfb24.json`
- `work/distill_ab3f/map50/replays/m_c62710b02a1c.json`
- `work/distill_ab3f/map50/replays/m_d20a8f60ea43.json`
- `work/distill_ab3f/map50/replays/m_d63bfa7e71d7.json`
- `work/distill_ab3f/map50/replays/m_dabeb0b173ef.json`
- `work/distill_ab3f/map50/replays/m_e4b787d0513e.json`
- `work/distill_ab3f/map50/replays/m_e72908a6e558.json`
- `work/distill_ab3f/map50/replays/m_f4c3e817a878.json`
- `work/distill_ab3f/map50/replays/m_f6579ba800d8.json`
- `work/distill_ab3f/map50/replays/m_f7ef426b49be.json`
- `work/distill_ab3f/map50/replays/m_fac05c6edc0e.json`
- `work/distill_ab3f/map50/replays/m_fd048c192dc1.json`
- `work/distill_ab3f/meta/funnel_report.json`
- `work/v10ln1/meta/pool_dump.json`
- `work/v10ln4-closeout/2026-12-22-V10Ln4-收尾-done.md`
- `work/v10ln4-closeout/cap_recheck_B单_definitions.json`
- `work/v10ln4b_fused/scripts/probe_future_def_server.py`
- `work/v10ln5/out/account_rotation.json`
- `work/v10ln5/out/ring_structure.json`
- `work/v10ln5/out/seat_resolve.json`
- `work/v10ln5/out/weighted_graph.json`
- `work/v10ln5/scripts/account_rotation.py`
- `work/v12_opponent_distill/funnel_report.json`
- `work/v12_opponent_distill/registry.json`
- `work/v12_opponent_distill/scripts/generate_registry.py`

**服务器主机名（29 个）**

- `PLAN.md`
- `TASK-collector.md`
- `_pytest_tmp.txt`
- `external-suggestions__agent-codex__model-gpt-6__time-20261219-120633/README.md`
- `monitor/tasks.json`
- `reports/2026-12-17-M2c-本地对照.md`
- `reports/2026-12-17-复盘工具调研.md`
- `reports/2026-12-17-实战持续变强调研.md`
- `reports/2026-12-17-规则策略调研.md`
- `reports/2026-12-18-L3三点收口.md`
- `reports/2026-12-18-四胜机制前瞻验证.md`
- `reports/2026-12-18-换底子B-只去KL锚.md`
- `reports/2026-12-18-换底子C-只解冻.md`
- `reports/2026-12-18-换底子D-纯PPO从头.md`
- `reports/2026-12-18-教师小队对局复盘诊断.md`
- `reports/2026-12-18-顶尖架构与融合训练调研.md`
- `reports/2026-12-19-V8L1-1-组合卡.md`
- `reports/2026-12-19-V8L2-4-KOTH目标优先级.md`
- `reports/2026-12-19-V8L3-3-蒸馏加KOTH.md`
- `reports/2026-12-19-V8L3-4-战术碎片不加蒸馏.md`
- `reports/2026-12-19-V9Ln1-2-混合源蒸馏.md`
- `reports/2026-12-21-V10Ln2-试跑.md`
- `timeline.md`
- `work/distill_ab3f/map50/fetch_replays.py`
- `work/distill_ab3f/reports/MAP-BIMODALITY-ANALYSIS.md`
- `work/v10ln2_stage2/2026-12-22-V10Ln2-stage2-done.md`
- `work/v10ln2_stage2/2026-12-22-V10Ln2-stage2b-done.md`
- `work/v10ln4b_fused/remote.py`
- `一些说明.md`

**公网 IP 字面量,服务器主机名（4 个）**

- `RESEARCH.md`
- `archive/HANDOVER-2026-12-21.md`
- `issues/V13-manifest-C-task.md`
- `sessions.md`

**服务器主机名,账号 team_id 明文（20 个）**

- `RESOURCES.md`
- `SCOREBOARD.md`
- `TASK-collector-filter.md`
- `issues/V10Ln4-closeout-task.md`
- `issues/V10Ln4-online-verify-task.md`
- `issues/V10Ln4-topup-task.md`
- `reports/2026-12-17-BC拴绳方案.md`
- `reports/2026-12-17-πBC线上验真.md`
- `reports/2026-12-18-L4规则策略线上验真.md`
- `reports/2026-12-18-L7-tm_u200-教师L0验真.md`
- `reports/2026-12-18-L7加预算重训.md`
- `reports/2026-12-18-πBC-v3线上验真.md`
- `reports/2026-12-18-同分段L0基线.md`
- `reports/2026-12-18-四候选模型教师L0验真.md`
- `reports/2026-12-18-教师小队L0基线.md`
- `reports/2026-12-18-样本外确认50场.md`
- `reports/2026-12-18-融合模型PPO阶段线上验真.md`
- `reports/2026-12-18-酱味大鸡10场验真.md`
- `reports/2026-12-18-酱味大鸡短板诊断.md`
- `work/distill_ab3f_run111/reports/export_report.json`

**凭据文件名（1 个）**

- `monitor/.secret.json`

**公网 IP 字面量（3 个）**

- `monitor/dashboard.log`
- `replay_viewer/README.md`
- `replay_viewer/serve.py`

**SSH 连接参数硬编码,公网 IP 字面量,服务器主机名（1 个）**

- `monitor/dashboard.py`

**公网 IP 字面量,账号 team_id 明文（1 个）**

- `reports/2026-12-18-batch-queue暂停与插队.md`

**用户主目录绝对路径（10 个）**

- `reports/2026-12-21-V10Ln2-raw/run_logs_main.log`
- `work/v10ln1/meta/server_upload_manifest.json`
- `work/v10ln2_stage2/ladder_full.py`
- `work/v10ln2_stage2/logs_stage2.log`
- `work/v10ln4-closeout/gate_final_A.json`
- `work/v10ln4-closeout/gate_final_Bsingle_strict_1e-4.json`
- `work/v10ln4-closeout/gate_final_B单.json`
- `work/v10ln4-closeout/gate_final_B融.json`
- `work/v11_eval_panel/pulled_models.json`
- `work/v11_eval_panel/scripts/ladder_full.py`

**凭据字面量,服务器主机名,账号 team_id 明文（2 个）**

- `scratch_lv0_v9l1_1/l0_run.py`
- `scratch_lv0_v9l1_1/l0_upload.py`

**SSH 连接参数硬编码,服务器主机名（8 个）**

- `work/distill_ab3f/map50/remote.py`
- `work/distill_ab3f/scripts/pull_replays.py`
- `work/v10ln1/scripts/check_src_match.py`
- `work/v10ln1/scripts/pull_pool_replays.py`
- `work/v10ln1/scripts/pull_server_eval.py`
- `work/v10ln1/scripts/push_script.py`
- `work/v10ln1/scripts/upload_to_server.py`
- `work/v10ln5/scripts/rsh.py`

**凭据字面量,服务器主机名（1 个）**

- `work/scripts/restore_slot_sota.py`

**用户主目录绝对路径,账号 team_id 明文（1 个）**

- `work/v10ln4-closeout/cap_recheck_B单.json`

**服务器主机名,用户主目录绝对路径,账号 team_id 明文（1 个）**

- `work/v11_eval_panel/frozen_set.json`

**SSH 连接参数硬编码,凭据字面量,服务器主机名（1 个）**

- `work/v11_eval_panel/scripts/pull_models.py`

**SSH 连接参数硬编码,凭据字面量（1 个）**

- `work/v11_eval_panel/scripts/ssh_run.py`

### 4.3 必带/可选带条目中的黑名单交集（搬移前必须先脱敏）

| 组 | 黑名单命中数 | 命中文件 |
|---|---:|---|
| 1a | 1 | `STATUS.md` |
| 1b | 1 | `CONVENTIONS.md` |
| 1c | 2 | `facts/与Ln4对账.md`, `facts/克制环结构.md` |
| 1d1 | 2 | `work/v11_eval_panel/frozen_set.json`, `work/v11_eval_panel/pulled_models.json` |
| 1d2 | 3 | `work/v11_eval_panel/scripts/ladder_full.py`, `work/v11_eval_panel/scripts/pull_models.py`, `work/v11_eval_panel/scripts/ssh_run.py` |
| 1g2 | 2 | `work/v12_opponent_distill/registry.json`, `work/v12_opponent_distill/funnel_report.json` |
| 1g4 | 1 | `work/v12_opponent_distill/scripts/generate_registry.py` |
| 1g5 | 1 | `reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md` |
| 2a | 4 | `DEVLOG.md`, `HYPOTHESES.md`, `SCOREBOARD.md`, `RESEARCH.md` |
| 2b | 38 | `reports/2026-12-17-H7H8-模型间对打.md`, `reports/2026-12-17-M2-基模饱和.md`, `reports/2026-12-17-M2c-本地对照.md`, `reports/2026-12-17-πBC线上验真.md`, `reports/2026-12-18-714b-sniper陪练接近局BC.md`, `reports/2026-12-18-714b主动刷数据蒸馏对手BC.md`, `reports/2026-12-18-L1-数据增密BC重训.md`, `reports/2026-12-18-L3三点收口.md`, `reports/2026-12-18-L4规则策略线上验真.md`, `reports/2026-12-18-L7-tm_u200-教师L0验真.md`, `reports/2026-12-18-L7加预算重训.md`, `reports/2026-12-18-batch-queue执行器.md`, `reports/2026-12-18-batch-queue暂停与插队.md`, `reports/2026-12-18-πBC-v3线上验真.md`, `reports/2026-12-18-同分段L0基线.md`, `reports/2026-12-18-四候选模型教师L0验真.md`, `reports/2026-12-18-四胜机制前瞻验证.md`, `reports/2026-12-18-换底子B-只去KL锚.md`, `reports/2026-12-18-换底子C-只解冻.md`, `reports/2026-12-18-换底子D-纯PPO从头.md`, `reports/2026-12-18-教师小队L0基线.md`, `reports/2026-12-18-教师小队对局复盘诊断.md`, `reports/2026-12-18-样本外确认50场.md`, `reports/2026-12-18-融合模型PPO阶段线上验真.md`, `reports/2026-12-18-酱味大鸡10场验真.md`, `reports/2026-12-18-酱味大鸡短板诊断.md`, `reports/2026-12-19-V8L1-1-组合卡.md`, `reports/2026-12-19-V8L1-3-数据蒸馏合流卡.md`, `reports/2026-12-19-V8L2-4-KOTH目标优先级.md`, `reports/2026-12-19-V8L3-3-蒸馏加KOTH.md`, `reports/2026-12-19-V8L3-4-战术碎片不加蒸馏.md`, `reports/2026-12-19-V9Ln1-2-混合源蒸馏.md`, `reports/2026-12-21-V10Ln2-试跑.md`, `reports/2026-12-21-ab3f新教师50场.md`, `reports/2026-12-21-ab3f蒸馏L0验真100场.md`, `reports/2026-12-22-V10Ln4-线上验真.md`, `reports/2026-12-22-V10Ln4-补样本裁决.md`, `reports/V10Ln5-线上克制环.md` |
| 2c | 5 | `reports/2026-12-17-BC拴绳方案.md`, `reports/2026-12-17-复盘工具调研.md`, `reports/2026-12-17-实战持续变强调研.md`, `reports/2026-12-17-规则策略调研.md`, `reports/2026-12-18-顶尖架构与融合训练调研.md` |
| 2d | 16 | `reports/2026-12-17-πBC线上验真-raw.jsonl`, `reports/2026-12-18-L6-练习赛验真-raw.jsonl`, `reports/2026-12-18-L7-tm_u200-同分段验真-raw.jsonl`, `reports/2026-12-18-L7-tm_u200-教师L0验真-raw.jsonl`, `reports/2026-12-18-πBC-v3线上验真-raw.jsonl`, `reports/2026-12-18-同分段L0基线-raw.jsonl`, `reports/2026-12-18-四候选模型教师L0验真-raw.jsonl`, `reports/2026-12-18-四胜机制前瞻验证-raw.jsonl`, `reports/2026-12-18-教师小队L0基线-raw.jsonl`, `reports/2026-12-18-样本外确认-raw.jsonl`, `reports/2026-12-18-酱味大鸡10场验真-raw.jsonl`, `reports/2026-12-19-V9Ln1-3-lv0真教师验真-raw.jsonl`, `reports/2026-12-20-V9Ln1-4-lv0真教师验真-raw.jsonl`, `reports/2026-12-21-V10Ln2-raw/run_logs_main.log`, `reports/2026-12-21-ab3f蒸馏L0验真-raw.jsonl`, `reports/2026-12-21-ab3f蒸馏L0验真100场-raw.jsonl` |
| 2f | 4 | `issues/V10Ln4-closeout-task.md`, `issues/V10Ln4-online-verify-task.md`, `issues/V10Ln4-topup-task.md`, `issues/V13-manifest-C-task.md` |
| 2i | 7 | `PLAN.md`, `timeline.md`, `sessions.md`, `一些说明.md`, `archive/HANDOVER-2026-12-21.md`, `external-suggestions__agent-codex__model-gpt-6__time-20261219-120633/README.md`, `replay_viewer/README.md` |

**必带档的黑名单命中集中在 6 处**，处理建议：

1. `work/v11_eval_panel/scripts/ssh_run.py`（凭据字面量）——**必带组里唯一的真实凭据字面量**。迁移前必须改成从环境变量读，或只带不含连接参数的版本。
2. `work/v11_eval_panel/scripts/pull_models.py`（凭据字面量 + 服务器主机名 + SSH 连接参数硬编码）——同上。
3. `work/v11_eval_panel/frozen_set.json` / `pulled_models.json`（服务器主机名 / 用户主目录绝对路径 / 账号 team_id 明文）——这是**必带的真相源**，不能删。处理方式：把 `server_path` / `local_path` 里的绝对路径改成相对路径或 `<project-root>` 占位，把 team_id 改成 `team-<id>` 泛称；`frozen_set.json` 的 `notes` 字段同理。
4. `work/v12_opponent_distill/registry.json` / `funnel_report.json` / `scripts/generate_registry.py`（账号 team_id 明文）——registry 是**必带的台账**，需把 `aliases` / `opponent_tick_share` 里的 team_id 换成中性标签；`funnel_report.json` 的 `opponent_tick_share` 同理。
5. `reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md`（服务器主机名 + 账号 team_id 明文）与 `reports/2026-12-22-V11Ln8-3-跨seed环稳健性.md`（用户主目录绝对路径 / 本机用户目录路径）——**必带报告**，需就地脱敏（改路径、泛化 team_id）。
6. `CONVENTIONS.md`（服务器主机名 + 公网 IP + 凭据文件名 + 账号 team_id 明文）——**必带**。§6「环境事实（服务器，2026-12-17 实测）」整段是服务器事实，迁到新项目时应改为相对路径 + 主机名占位，不影响 §2.1 / §3b / §3c 三段规范内容。

### 4.4 结构性禁入（不在文本命中里，但同样不能进 public）

| 路径 | 类型 |
|---|---|
| `.pms.yml` | PMS 项目配置（凭据文件名 + 服务器主机名 + 公网 IP） |
| `monitor/.secret.json` | 凭据文件 |
| `work/v11_eval_panel/scripts/train/src/tankgo_rl.egg-info/` | vendored 打包元数据 |
| `scratch_lv0_v9l1_1/`（`l0_run.py` / `l0_upload.py`） | 一次性脚本，含凭据字面量 |
| `work/scripts/restore_slot_sota.py` | 含凭据字面量 |
| `work/v10ln1/scripts/*`（`upload_to_server.py` / `pull_server_eval.py` / `push_script.py` / `check_src_match.py` / `pull_pool_replays.py`） | 含 SSH 连接参数硬编码 + 服务器主机名 |
| `work/v10ln4b_fused/remote.py`、`work/v10ln5/scripts/rsh.py`、`work/distill_ab3f/map50/remote.py`、`work/distill_ab3f/scripts/pull_replays.py` | 含 SSH 连接参数硬编码 + 服务器主机名 |
| `replay_viewer/serve.py`、`monitor/dashboard.py` | 本机地址 + 端口 |

---

## 5. 交接摘要

```
1. 必带: 9392 个文件 / 83.61 MB
2. 可选带: 192 个文件 / 18.51 MB（含脱敏审查结论）
3. 不带(历史): 92 个目录级条目 / 7.28 GB
4. 脱敏黑名单: 183 个文件（只列类型）
5. 清单路径: tank-game/migration/manifest-A-tank-game.md
```

**脱敏审查结论**：

- 黑名单 183 个文件全部**只报路径 + 命中类型**，本清单正文**不含任何凭据值、team_id 明文、主机名、IP**。
- **必带档有 13 个文件落在黑名单里**（可选带另有 74 个）。其中 `ssh_run.py` / `pull_models.py` 是**凭据字面量**，必须在搬移前改成 env 读取；其余为「主机名 / 绝对路径 / team_id」级，可就地泛化。
- 建议新项目根 `.gitignore` 至少包含：`.pms.yml`、`monitor/.secret.json`、`**/scratch_lv0_*/`、`work/**/replays/`、`work/**/data/*.npz`、`**/__pycache__/`、`train/`、`data/`。

---

## 6. 异常与偏离

1. **任务书给的 `work/v10ln1/models/mixed_bc.onnx` 路径在本仓不存在**。实际路径是 `work/v10ln1/outputs/v10ln1_mixed_bc.onnx`（sha12 `68af967ebcca`，1103676 B）；`work/v10ln1/models/` 目录不存在。已按实际路径列入必带 1h3。
2. **任务书给的 `work/distill_ab3f/outputs/ab3f_distill_bc.onnx`** 实际存在且与 `work/distill_ab3f/runs/ab3f_bc/bc_best.onnx` **逐字节相同**（同为 `69597231b61e`）；另有一份 `work/distill_ab3f_run111/outputs/ab3f_distill_bc.onnx`（sha12 `d00d1c7e23e8`，与 `work/v11_eval_panel/models/ab3f_distill_bc__d00d1c.onnx` 相同）——即**同一权重两个 sha 两个别名**，正是 §3c 要消除的情况，迁移时应合并登记。
3. **任务书说「reports/克制图/ 三份」**，实际该目录是 3 个文件（2 份 HTML + 1 份 README），而非「三份 HTML」。仓库里另有两份 HTML 副本在 `work/v10ln2_stage2c/` 与 `work/v10ln5/out/`，与 `reports/克制图/` 下同名文件 sha12 相同（`8f99263253e5` / `84d8c0203948`）——**按 sha 去重，只带 reports/ 下那一份**。
4. **本仓没有 `.venv*` 目录**（任务书列为不带项，但实际不存在）；也没有顶层 `.cache/`。实际存在的隐藏目录只有 `.git/`、`.pytest_cache/`、`.pms.yml`、`.atom-project`、`.gitignore`。
5. **`work/v11_eval_panel/scripts/train/`** 是 vendored 的 `tankgo_rl` 源码快照（含多版本 `__pycache__`），与 `tank-game-server` 侧的活源码重叠。必带组只收了 `scripts/` 下的 6 个 `.py`（不含 `train/`）。
6. **本卡执行中曾误在仓库根生成 1 个临时文件** `credhits.json`（扫描脚本的工作目录副作用），**已即时删除**；`git status` 复核确认仓库回到只读前状态（本次只新增 `migration/manifest-A-tank-game.md` 与 `migration/manifest-A-appendix-A.md` 两个文件，未动任何既有文件）。

