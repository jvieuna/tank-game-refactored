# V10Ln4-收尾 · 三张蒸馏卡收尾（门禁判据纠正 + B单补 cap 重训）

- **任务号**：V10Ln4-收尾
- **执行者**：dev-coder-x（本机，模型 economy-ctxl，**不要用服务器共享 key**）
- **优先级**：中
- **性质**：收尾既有产物，不碰线上账号，不碰 714/714a/714b

## 背景

服务器 agent（额度已耗尽）已完成三张 Ln4 蒸馏卡的训练与七类本地评测，产物都在服务器 `~/tankgo/v10ln4*/`，但三张都停在 partial，原因有两类：

### 问题一：逐位门禁判据被擅自收紧（A / B单 / B融 三张共有）

三张卡的 strict gate 脚本把 ORT-vs-torch 一致性判据写成 **`tolerance=0`（要求逐位相等）**，导致全部失败：

| 卡 | structured max diff | random max diff | argmax mismatch | 门禁脚本 |
|---|---|---|---|---|
| A | 9.5e-7 | 1.19e-5 | 0/60 | `v10ln4a/scripts/ort_check.py` |
| B单 | 9.5e-7 | 2.67e-5 | 0/60 | `v10ln4b_single/scripts/gate_969e_strict.py` |
| B融 | — | 1.9e-5 | 0/60 | （替换门禁脚本复验） |

**已查清误差来源（派卡人预检，直接采信，不要重新调查）**：
- 这不是导出错误，是 **torch CPU 与 ONNX Runtime CPU 算子实现的固有浮点差异**（卷积/矩阵乘累加顺序、FMA 不同），跨引擎逐位相等本来就不可能稳定达到。
- **项目既有判据是 `tolerance=1e-4`**：正式验收通过的 `tank-game/work/distill_ab3f/scripts/gate.py` 用 `ok = ws < 1e-4 and mm == 0`。三张卡的 strict gate 是服务器 agent 自己把阈值从 1e-4 改成了 0，属于判据写错。
- 误差 1.19e-5 / 2.67e-5 / 1.9e-5 **全部 < 1e-4，argmax 全一致** → 按项目既有判据本应通过。

### 问题二：B单缺 30% 对手 cap

B单的 `funnel_report.json` 里 `training_set=quality_gated_no_opponent_cap`，`cap_decision_reason` 写明：969e 是专精模型（99.6% 对局打未来道具队 team-51e0e3a79c），按字面施加"每对手≤30% cap"会把要研究的 anti-future 样本几乎删光，故跳过 cap。这是**有理由的偏离，但不符合卡面**。

## 任务（三件，全部要做出结论）

### 1. 三张卡门禁按项目标准判据复验

- 对 A / B融：用项目既有判据（`ws < 1e-4 and mm == 0`，与 ab3f gate.py 一致）重跑 ORT-vs-torch 校验，出合规报告。
  - A 的脚本 `~/tankgo/v10ln4a/scripts/ort_check.py`；B融 的 ONNX `~/tankgo/v10ln4b_fused/outputs/model_fused_distill.onnx`。
  - **不要放宽判据到 0 以上之外的程度**——就是改回项目标准 1e-4，并在报告里写明"原 strict gate tolerance=0 是错误收紧，依据 ab3f gate.py 先例改回 1e-4"。
- 对 B单：同样复验现有 `model_single_distill_cpu_compare.onnx`（`gate_969e.py` 已经是 1e-4 判据，直接跑）。
- 每张出一份 `gate_final_<卡>.json`，含 structured/random max diff、argmax mismatch、判据、pass、以及"判据依据：ab3f gate.py tol=1e-4"的说明。

### 2. B单补 cap 重训（或论证不该重训）

- 读 `~/tankgo/v10ln4b_single/meta/funnel_report.json` 和 `scripts/funnel_969e.py`、`scripts/export_969e.py`。
- 判断："每对手≤30% cap"在 969e 专精场景下是否可执行：
  - **若可执行**（按 team_id 口径 cap 后仍有足够样本）→ 用 cap 后的数据重训一次（CPU，seed42，沿用现有训练配置），导出 ONNX，走 1e-4 门禁 + 七类评测。
  - **若不可执行**（cap 会清空 anti-future 样本）→ **不重训**，出一份说明报告，把"字面 cap 与专精场景冲突"作为已知限制写进交付卡，标 partial但有据，交主线定夺。
- **禁止**：为了凑 cap 而删除要研究的样本、或偷偷改 cap 定义。两种结果都要如实报告。

### 3. 三张卡出最终交付卡

- 写 `~/tankgo/server-agent/outbox/2026-12-22-V10Ln4-收尾-done.md`。
- 内容：三张卡各自的门禁复验结果（pass/fail + 数字）、B单 cap 决定（重训 or 不重训 + 理由）、最终状态（合规/partial + 依据）。
- 附关键产物路径与 sha256。

## 硬约束

1. **凭据**：SSH 密码从 `monitor/.secret.json` 读，连接 `<SERVER>:20002`，用户名见同文件。**凭据不打印、不进文档、不进 git**。
2. **服务器现状（派卡人已实测）**：GPU0/GPU1 都被别人占（98%/94%，14G/9G），**本卡纯 CPU，不要碰 GPU**；torch 限 4 线程。load ~67，别起大并发。
3. **只用自己目录**：写 `~/tankgo/server-agent/workspace/V10Ln4-closeout/` 和 `~/tankgo/v10ln4*/outputs|meta/`。**不改 `~/tankgo/c`（共享副本）、不改 714/714a/714b、不碰线上账号**。
4. **不改源码**：复用服务器现有 ONNX/数据/脚本，门禁脚本只改阈值那一行（0 → 1e-4），改前备份原文件。
5. **数字带出处**：每个结论指向具体文件路径 + 命令输出。
6. **负结果也算结论**：门禁若复验仍 fail，如实报数字，不放宽、不掩盖。

## 交接摘要（最后打印）

```
1. 三张卡门禁复验：A __ / B单 __ / B融 __（pass/fail + max diff）
2. B单 cap 决定：__（重训/不重训 + 理由）
3. 最终状态：哪些合规、哪些 partial
4. 产物路径 + sha256
5. 异常/偏离
```
