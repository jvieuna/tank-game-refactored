# PREREGISTER — V10Ln4-B融 · 融合蒸馏（多个天敌模型的全部对局）

> 锁定时间：2026-12-22，**取样/训练/评测之前**。任务书
> `tank-game-shared/issues/V10Ln4Bfused-model-distill-task.md`（卡 `t_92fcee1f`）。
> 本文件一旦写下不得修改；负结果如实报，不改判据凑达标。
> 与并行卡 **A（t_8943aa14）**、**B单（t_71bbd403）** 同起点、同判据，**只差取样方式**。

## 0. 与并行卡的对照设计（唯一变量 = 取样方式）

| 卡 | 取样 | 数据源 |
|---|---|---|
| A（t_8943aa14） | 只取胜局 | 赢未来道具的 1,318 场，取**赢家侧** last_action |
| B单（t_71bbd403） | 单模型取全部 | `969e53215969` 的**全部**对局（4,706 场），取该侧 last_action |
| **B融（本卡）** | **多模型取全部** | **top4 天敌模型各自的全部对局**，取该侧 last_action |

三卡共同点（全部照抄，不因本卡而改）：init 起点、loss 形式、split 方式、导出契约、评测协议、判据。

## 1. 成员选择（任务书写死，不事后改）

按"赢未来道具场次"取 **top 4**：

| # | sha12 | 赢未来道具场次（任务书已实测） |
|---|---|---|
| 1 | `969e53215969` | 505 |
| 2 | `19ce75dc7ad2` | 363 |
| 3 | `ab3f71d94118` | 214 |
| 4 | `f29bcc219fcd` | 44 |

未来道具自身 sha（用于统计"赢未来场次占比"）= `75d79f980cc2`。

**成员选择不做任何事后增删**；某个成员筛后样本为 0 就如实报 0。

## 2. 取样规则（B融路，与 A 路的唯一区别）

- 对每个成员：取它出现在 `home_model_sha256`/`away_model_sha256` 的**全部**对局。
- 取**该侧**（成员所在那侧）的 `last_action`。
- **不做"只取胜局"筛选**——这是与 A 路的区别（B单路也是取全部）。
- 标签 = 该侧 `last_action` → `ACTION_V2_TO_ID`；side==1 旋转 180°；dead→guard(6)。
- 观测 = `encode_grid_obs_v3(tk, st)` at frame t，契约与 `train/export_bc_data.py` 逐字一致。

## 3. 筛选门槛（沿用既有口径，逐条照抄）

- `status = completed`
- **候选侧** `rating_before ≥ 1400`（`MIN_STRONG_RATING`）
- **候选侧** `guard_rate ≤ 0.5`
- **候选侧** `shots ≥ 1`
- **候选侧** `objective > 0`（`base_capture > 0` 或 `koth_ticks > 0`）
- **每对手 ≤ 30%**（ticks 口径固定点收缩，与 `export_bc_data.apply_opponent_cap` 同算法）
- `illegal = 0`（导出后统计；illegal 不为 0 的成员不入选，见 §4.4）

## 4. 采样量上限（防 969e 淹没其他，照抄 V10Ln1 / V10Ln4B单）

- **每成员样本上限 60,000**（不足全取，超出按 seed=42 随机下采样）
- **混合总量上限 250,000**
- 纳入顺序：**按任务书写死的成员顺序**（969e → 19ce → ab3f → f29b），逐成员累积直到达总量上限。
  - **注意**：这与 V10Ln1（按 Wilson CI 下界降序）不同，但与 V10Ln4-B单/B融 任务书一致——任务书写死 top4 顺序，
    本卡照任务书执行。

### 4.4 illegal 门禁

导出后若某成员 `illegal_labels > 0`，该成员**整体剔除**并重跑导出（其余成员不动），在报告中如实记录。

## 5. 必须报告的量（任务书写死）

1. 各成员**筛后场数**、**样本数**
2. 混合后**赢未来道具的场次占比**（未来道具 sha = `75d79f980cc2`；按"该场对手侧是未来道具"计）
3. 各成员**贡献比例**（样本占比）
4. **趋同风险判定**：若某成员样本贡献 > 60% → 标注"融蒸趋同于单蒸"风险

## 6. 训练（与 A、B单完全对齐）

- loss = **mask-aware soft-CE on `last_action`**（`logits.masked_fill(~mask, -1e9)` + CrossEntropy）
- init = **`v8_c_distill_u200` 权重重建** = `train/runs/v8_c_distill_ppo/latest_model.pt`
  （sha256 `bddb6d848f3af59fe1c4f52d4bfb20ce534b9ae22758efe5376ccd85b15ff660`，275,184 参数 TankGridCNN）
- **match_id group split 95/5** 防帧泄漏
- epochs 12 / batch 256 / lr 3e-4 / patience 3 / seed 42（与 V10Ln1 同）

## 7. 合规门禁（不过不进判据）

- **G1 契约**：`grid_v3` `[B,22,15,15]→[B,7]`、opset17、无 Loop/Scan/If、<10MB、无 EXTERNAL 权重、`validate_onnx_file` valid
- **G2 ORT-vs-torch**：结构化 obs batch=1/2/3/8/16，max|Δlogit| < 1e-4 且 argmax 0 分歧
- **G3 自检**：定版 20 场×7 对手逐字段与项目参考 `eval_summary.json` 一致

## 8. 评测协议（与 A、B单同）

- 评测器：`tankgo_rl.cli.evaluate`，`--practice --mirrored-bo2 --seed 0 --matches 100`
- **基线** = 定版 `residual_fusion_ppo.onnx` **同协议重跑行**
- **焦点对手** = `teacher_faithful`（assault=`rule_rush.onnx` + sniper=`teacher_crit_faithful.onnx`）
- **约束对手** = `goodd` / `base_rusher` / `rule_defend` / `rule_sniper` / `koth_aggressive` / `self_mirror`
  —— **零显著下降**（任一对手 Fisher p<0.05 且 Δpp<0 → 约束失败）
- **判据（本卡，筛选级）**：
  1. 合规门禁 3/3 PASS
  2. 七类 gauntlet **零显著下降**
  3. **teacher_faithful 不崩**（相对基线不显著下降）
- **不下裁决**：本卡**不能**宣布"能打败未来道具"——那需要线上验真。只交模型 + 初筛 + 验真建议。
- 读法 B（教师代理 3 模型组 pooled）只作旁证登记，**不作交付结论**（事后换口径）。

## 9. 边界

- 服务器**只读**：DB `file:...?mode=ro`，replay 只 gzip 读；不写库、不改 collector 配置、不重启 collector。
- **不碰账号/线上**：不打任何线上对局、不登录、不上传；不碰 714/714a/714b。
- **不改 `train/` 源码**：新脚本全在服务器 `~/tankgo/v10ln4b_fused/`。
- CPU 限线程 4（`OMP_NUM_THREADS=4`/`MKL_NUM_THREADS=4`）；若用 GPU 先实测剩余 >8GB。
- 产物落 `~/tankgo/v10ln4b_fused/` + 本机 `tank-game/work/v10ln4b_fused/`；
  报告落 `tank-game/reports/2026-12-22-V10Ln4B融-融合蒸馏.md`。
- 凭据只从项目凭据文件读入内存，不打印、不进文档/git。
- **本机零计算**：所有 SQLite 扫描 / replay 解析 / 导出 / 训练 / 评测 / 门禁全在服务器跑。
