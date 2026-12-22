# V10Ln2-stage2 · 全量天梯复赛（94 过线模型两两互打，看克制环）

- **任务号**：V10Ln2-stage2
- **执行者**：dev-coder-x
- **优先级**：中
- **服务器**：纯 CPU（`CUDA_VISIBLE_DEVICES=""`），torch 4 线程
- **预计耗时**：约 4.3 小时（4371 对 × 20 场，中位 3.56s/对）

## 背景

V10Ln2 本地天梯分两阶段：
- **stage1 初赛**（已完成）：361 模型 × 4 锚点 × 20 场，1428 对中 1388 成功（40 对因模型输出非法失败），结果在 `~/tankgo/ladder/out_stage1/all.jsonl` + `stage1_summary.md`。
- **stage2 复赛**（本卡）：用 stage1 结果分档，只对过线模型两两互打，看克制环形态。

**过线判据（阿哲 2026-12-22 定）**：最好胜率 ≥0.5 且 n≥20。宽松门槛，接受"含只会打弱锚点的"——stage2 两两互打本身会把软柿子筛掉。

## 已完成的环境预检（派卡人实测，直接采信，不要重做）

1. **过线清单已生成**：`~/tankgo/ladder/qualified.tsv`，94 行，每行 `name\t/path/to/model.onnx`，全部路径存在（缺路径 0）。生成脚本 `~/tankgo/ladder/gen_qualified.py`。
2. **stage2 待跑对数**：94×93/2 = **4371 对**。
3. **服务器空闲**：load 5.14（之前占卡的进程已走），GPU 不用。
4. **stage2 脚本现成**：`~/tankgo/ladder/ladder_full.py --stage2 --qualified <清单>`，内部默认 `--stage2-matches 50`——**本卡要显式传 `--stage2-matches 20`**。
5. **口径**：`mirrored_bo2=False, swap_sides=False`，每场一张不同图（stage1 已验证的修正口径）。

## 步骤

### 1. 核对（ABORT 条件）
- 读 `qualified.tsv`，确认 94 行、每行路径 `is_file()`。
- 确认 `~/tankgo/ladder/out_stage2/` 不存在或为空（避免覆盖旧结果）。
- 任一不符 → ABORT 报告。

### 2. 跑 stage2
```bash
cd ~/tankgo/ladder
mkdir -p out_stage2
CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4 \
  nohup python3 ladder_full.py \
    --stage2 --qualified qualified.tsv \
    --stage2-matches 20 --seed 0 --max-ticks 120 \
    --out out_stage2 > logs_stage2.log 2>&1 < /dev/null &
echo $! > out_stage2.pid
```
- 用 `nohup` + `setsid` 脱离，确保 SSH 断开后继续跑。
- 每 20 对会打印进度到 `logs_stage2.log`。

### 3. 监控
- `tail -f logs_stage2.log` 看进度。
- 预计 4.3 小时，中途至少报一次进度（跑到 50% 时）。
- 若对数为 0 或大量失败（>10%），停下来报告，不要硬跑完。

### 4. 出克制环分析（stage2 完成后）
产出到 `~/tankgo/ladder/out_stage2/`：
- `all.jsonl` 每对 W/D/L + Wilson CI（脚本自动出）
- `克制环分析.md`：
  - 强连通分量（Tarjan 或等价算法），找长度≥3 的环
  - "被所有人克的弱模型" / "克所有人的强模型" 清单
  - 生态位占据度排行（克对手种类数 / 被克种类数）
  - 验证 Ln2 假设「全能模型 = 占据克制环所有生态位」是否成立
  - 与 stage1 锚点排名对照（stage1 的高胜率模型在 stage2 里是否真强）
- **样本量门槛 n≥20**（这里每对正好 20 场），写入判据。
- 若环不存在或假设否证，如实报，给数字证据。

### 5. 最终交付卡
写 `~/tankgo/server-agent/outbox/2026-12-22-V10Ln2-stage2-done.md`：
- 完成对数 / 失败对数 / 总耗时
- 克制环结构（强/弱/环/占据度）
- 假设检验结论
- 产物路径 + sha256
- 异常/局限

## 硬约束

1. **纯 CPU**：`CUDA_VISIBLE_DEVICES=""`，不碰 GPU（虽然当前空闲，但纪律不变）。
2. **不改源码**：复用 `ladder_full.py`，不修改。
3. **不碰线上账号 / 714/714a/714b / 封存号**：本卡纯本地。
4. **凭据不涉及**：本卡不登录任何平台。
5. **不覆盖 stage1 结果**：只写 `out_stage2/`。
6. **判据写死**：过线 ≥0.5、每对 n≥20、环判据（长度≥3 强连通分量），不许事后调。
7. **负结果也算结论**：环不存在也如实报。
8. **数字带出处**：每结论指向对打记录 + n + Wilson CI。

## 交接摘要（最后打印）

```
1. stage2 完成: __ / 4371 对，失败 __ 对，耗时 __ 小时
2. 环结构: 强模型 __ / 弱模型 __ / 强连通分量 __（最大环长 __）
3. 假设检验: 全能模型假设 __（成立/否证/证据不足）+ 依据
4. stage1 高胜率模型在 stage2 里是否真强: __
5. 产物路径 + sha256
6. 异常/局限
```
