# 2026-12-18 L5 架构冒烟：最小 transformer 导出合规 ONNX

> **范围纪律**：本卡只做合规冒烟（M 层，可跳过训练直接查证）。未训练、未占 GPU（全程 CPU 导出）、未改 `train/` 原版源码、未上传、未碰线上账号。新 ONNX 只放 scratch，未覆盖 `outputs/` 定版。
> **判据（实验前写死）**：最小 transformer 导出 ONNX 满足 ①shape `[B,22,15,15]→[B,7]` ②opset 17 ③<10 MB ④无 Loop/Scan ⑤onnxruntime 可跑且输出有限 → 成立；任一条不满足 → 如实报失败点，不绕过。本卡**不判 transformer 比 CNN 强不强**（那是训练+线上验真的事）。

**日期**：2026-12-18
**实验线**：scratch `kanban_t30923fa7_scratch/`（无 config，未训练，随机初始化权重）
**依赖**：现有 `train/src/tankgo_rl/models/onnx_io.py` 导出链、`networks.py` 的 `OnnxPolicyExportWrapper`

---

## 1. 层级与假设

- **层级**：M（方法论）—— 不动训练，直接查证「transformer 在本契约下能否导出合规 ONNX」。
- **假设**：在 grid_v3 `[B,22,15,15]` 上做固定 225 长度的空间自注意力（不依赖历史帧），可导出满足五条契约的标准 ONNX。
- **否证判据（事先写死）**：五条契约任一不满足。
- **判据来源**：`onnx_io.py` 的 `DISALLOWED_ONNX_OPS={Loop,Scan}` / `DEFAULT_OPSET=17` / `MAX_MODEL_BYTES=10MB` + 任务书硬约束；op 直方图直接查 Loop/Scan 节点。
- **依赖标签**：无。

## 2. 冒烟模型与导出配置

| 项 | 值 |
|---|---|
| backbone | 1×1 stem conv（22→64）→ `[B,225,64]` token 序列 + learned pos embed → 2× pre-LN 空间自注意力块（4 头 × head_dim 16）→ mean-pool → trunk → policy/value 头 |
| 注意力 | **显式手写 MHA**（qkv Linear → scaled dot-product → softmax → merge heads），q=k=v，无 mask，序列长固定 225 |
| 参数量 | **87,624**（PyTorch requires_grad）/ ONNX initializer 87,047 —— 均 **< 2M** |
| 输出头 | 现有 7 动作 policy head（经 `OnnxPolicyExportWrapper.forward_logits` 只出 `[B,7]`） |
| 导出 | 复用 `export_policy_to_onnx(model, ..., mode="grid_v3", opset=17)`，`dynamo=False`，dynamic batch axis |
| 权重 | 随机初始化（未训练，仅验证导出与推理合规性，不代表任何性能） |

产物（全在 scratch，未进 `outputs/`）：
- `kanban_t30923fa7_scratch/transformer_smoke.onnx` — sha256 `14c61b9e075d816dfad47bb7dee14b1e2c89fb77dc3cf93995cc3f6ab2f47009`
- `kanban_t30923fa7_scratch/transformer_smoke.py` — 模型定义
- `kanban_t30923fa7_scratch/run_export_check.py` — 导出+校验脚本（可复现）
- `kanban_t30923fa7_scratch/transformer_smoke_metrics.json` — 机器可读校验数据

## 3. 导出校验数据（可复现，见 §复现命令）

| # | 契约判据 | 实测 | pass/fail |
|---|---|---|---|
| ① | 输入 `[B,22,15,15]`、输出 `[B,7]` | ORT: `obs ['batch',22,15,15]` → `logits ['batch',7]`（dynamic batch） | **PASS** |
| ② | opset 17 | `[(domain="", version=17)]` | **PASS** |
| ③ | <10 MB | 364,096 bytes = **0.347 MB**（远低于 10 MB） | **PASS** |
| ④ | 无 Loop/Scan | op 直方图 `Loop=0, Scan=0`；全图 121 节点均为静态算子（MatMul/Softmax/Gemm/Conv/LayerNormalization/…） | **PASS** |
| ⑤ | onnxruntime 加载试跑、输出有限 | batch1 / batch2 / batch4 均跑通，输出 `(B,7)` 全 finite；`onnx_io.validate_onnx_file` valid=True, latency 0.914 ms | **PASS** |

**合规五条：5/5 PASS**（附加：参数 87,624 < 2M，PASS）。

op 直方图（121 节点）：
```
Add 13, Concat 5, Constant 29, Conv 1, Gather 11, Gemm 2, Identity 8,
LayerNormalization 5, MatMul 12, Mul 2, ReduceMean 1, Relu 4,
Reshape 5, Shape 5, Softmax 2, Transpose 7, Unsqueeze 9
```
无控制流算子（Loop/Scan/If 均未出现）。

**结论：合规冒烟成立**（五条事先写死的判据全部满足）。这是导出/推理可行性结论，**不是**架构强弱结论。

## 4. conformer 可行性（一行结论 + 依据）

**结论：可行。** conformer = CNN 局部 + attention 全局；本契约下 CNN 分支（3×3 残差卷积，保留 15×15，`networks.py:ResidualConvBlock`）与上面已验证的自注意力分支都由固定形状张量算子（Conv/MatMul/Softmax/…）构成，序列长固定 225、不依赖历史帧，二者可串/并联融合成**单个静态 ONNX 图**（无 Loop/Scan），输入仍 `[B,22,15,15]`、输出 `[B,7]`、参数可控在 2M 内 —— 因此「不改输入 + 无 Loop」两条硬约束下 conformer 在导出层可行（性能是否更优不在本卡判定范围）。

## 5. 对手历史输入的架构含义（不实现）

**门槛结论：当前 grid_v3 契约不支持对手历史，引入 last_action 必须改输入契约。** grid_v3 的 22 通道全是**当前帧瞬时快照**（`encode_grid_obs_v3`），无对手历史/意图/身份位；要喂入 last_action 历史，必须二选一：①**扩展通道数**（如 22→22+K，K=历史帧数或 last_action one-hot 通道）——但 `onnx_io.py:_GRID_CHANNEL_TO_MODE` 只认 22 通道为 grid_v3，通道数一变线上即拒收，属**硬契约变更**；②**新增 input_mode**（如 `grid_v3_seq`，额外输入张量 `[B,T,7]` 历史动作）——同样需线上平台同步支持多输入/新 shape，当前导出链 `_inspect_io` 强制「exactly 1 input tensor」，必须改校验与平台契约。两条路都不是「只换 backbone」能解决的，需先经平台侧输入契约评审；本卡只记录门槛，不实现。

## 6. 异常与备注

- **导出技术坑（已绕过，非判据失败）**：直接用 PyTorch `nn.MultiheadAttention`（fast path）会 lower 到 `aten::_native_multi_head_attention`，该算子在 **opset 17 的 TorchScript 导出器不支持**（首次导出即报 `UnsupportedOperatorError`）。改用显式手写 MHA（标准 MatMul/Softmax/Linear）后导出通过且无 Loop/Scan。**含义**：本契约下要用 transformer/conformer，注意力必须用可静态展开的显式算子实现，不能依赖 `nn.MultiheadAttention` 的融合算子；序列长必须固定（本冒烟固定 225），一旦改成动态序列长就会触发 Loop/Scan 展开风险（本卡未采用）。
- **数值说明**：权重随机初始化、未经训练，输出有限值仅证明推理链健康，不代表策略质量。
- **环境**：CPU 导出（`.venv-gpu` 的 torch 2.9.1+cu128，未使用 GPU）；onnx 1.23.2 / onnxruntime 1.32.0。`outputs/` 定版未改动。

## 7. 复现命令

```bash
cd tank-game
PY=".venv-gpu/Scripts/python.exe"
PYTHONPATH="kanban_t30923fa7_scratch:train/src" \
  "$PY" kanban_t30923fa7_scratch/run_export_check.py
# 期望末行: [result] all_pass=True
```

数据文件：`kanban_t30923fa7_scratch/transformer_smoke_metrics.json`。
