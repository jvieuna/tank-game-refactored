# 2026-12-18 L5 训练：transformer 残差头 vs CNN 同配置（200u）

> **范围纪律**：本卡只做本地训练+离线评测。未上线验真、未上传、未碰线上账号、未打 ranked。未改 `train/` 原版源码（新代码/配置/产物均在 scratch 或 `outputs/` 新文件名）。定版 `outputs/residual_fusion_ppo.onnx` 与 `outputs/residual_fusion.onnx` 未覆盖（sha256 前后一致，见 §8）。
> **判据（实验前写死）**：本地 50 场 vs base_rusher，`--practice --mirrored-bo2 --seed 0`，胜率 **≥96%** 且无塌缩/NaN → 成立；<96% 如实报掉分。判据只问「持平或更高」，不是「必须涨分」。

**日期**：2026-12-18
**产物 ONNX**：`outputs/residual_transformer_ppo.onnx`（sha256 `f29d0a81fdfe3f4e854c9cb1164f77a6f10aeaaf16f83874580fd6bb035a6a8f`）
**scratch**：`kanban_t_aaa58193_scratch/`（代码/配置/checkpoint/log/metrics/报告数据）

---

## 1. 配置与改动（只改任务书允许的四处）

配置：`kanban_t_aaa58193_scratch/residual_transformer.yaml`，复制自 `train/configs/residual_fusion.yaml`，仅改：

| 项 | CNN 基线 | 本卡 transformer |
|---|---|---|
| `residual_fusion.residual` | `hidden_channels:16, num_res_blocks:2, proj_channels:8, hidden_dim:48` | `arch: transformer, d_model 64, nhead 4, ffn_dim 128, num_layers 2, hidden_dim 64`（L5 冒烟 backbone，87,624 参数） |
| `stage_ppo.export_path` | `../outputs/residual_fusion_ppo.onnx` | `../outputs/residual_transformer_ppo.onnx`（**新文件名，不覆盖定版**） |
| `stage_shield.updates` | 100 | **0（跳过，shield 已证退化 96%→60%）** |
| `stage_shield.export_path` / `export.init_path` | `residual_fusion.onnx` | `residual_transformer.onnx` / `residual_transformer_init.onnx`（新文件名） |

其余全部不变：`seed=42`、`BC episodes=48 → 2394 样本`、PPO `lr=0.0003 / kl 0.05→0.005 / clip 0.2 / epochs 4 / minibatch 256`、`eval` 段、pool、opponent 集合、`opset 17`。

实现（全在 scratch，`train/` 原版未改）：
- `transformer_residual_head.py`——L5 冒烟 backbone（显式手写 MHA、固定 225 token）封装成残差头；末层 `policy_head` weight+bias 零初始化（`f_theta(s)==0`），规则部分 `ResidualFusionPolicy` 冻结。`TransformerFusionPolicy`/`build_transformer_fusion_policy` 与 CNN 头同接口。
- `transformer_train.py`——`train/residual_train.py` 的逐行拷贝，仅把 `build_fusion_policy`/`ResidualFusionPolicy` 的 import 换成 transformer 版；其余 727 行逐字相同。
- `residual_transformer.yaml`——复制 `residual_fusion.yaml`，仅改上表四项。

## 2. 起点校验（init，CPU-only）
| 项 | 实测 |
|---|---|
| 残差可训练参数 | **87,624**（L5 冒烟一致）|
| 末层零初始化 | **true**（weight/bias 全零） |
| 规则部分可训练参数 | **0**（冻结） |
| 与 rule_based.onnx 逐批比对（500 批） | **0 mismatch，bit_exact=true** |

即融合起点严格等于纯规则策略，符合 RPL「零起点」不变量。产物 `outputs/residual_transformer_init.onnx`（sha256 `e2e83f7c2ae3d35d6dd821b33d08f1b84aca4da5cf328a38189a71082bb30b66`）。

## 3. 训练（GPU，exit 0）
- 环境：`.venv-gpu`（torch 2.9.1+cu128, cuda True）；训练脚本 `transformer_train.py --mode train --stage all`
- **nvidia-smi**：跑前 `1048 MiB / 16311 MiB`（空闲 15003 MiB，判据 >8GB 过）；跑后 `1049 MiB / 16311 MiB`（已回落，判据 <2GB 过，GPU 0%）
- **BC 预热**：2394 样本，3 epoch，kl_mean=0.162039，argmax 一致率 1.0 → 0.9662（与 CNN 基线一致率同）
- **PPO（只训残差，规则冻结）**：200 updates，elapsed **931.51 s**，内部 composite=**0.6562**（与 CNN 200u 基线同）；末 update rule_kl=0.1732，approx_kl=0.0001，clip_frac=0.00149，shield_hits=0
- **shield 段**：updates=0 跳过（shield 已证退化 96%→60%）
- 可训练参数 87,624；规则部分 0
- 全程 200 行 metrics 无 NaN/Inf；无动作塌缩（评测 assault/sniper 命中 248/216、击杀 26/22 均非零）
- 原始日志：`kanban_t_aaa58193_scratch/train.log`；汇总：`kanban_t_aaa58193_scratch/run/summary.json`、`ppo_metrics.jsonl`

## 4. 导出 ONNX + 合规校验
产物：`outputs/residual_transformer_ppo.onnx` — sha256 `f29d0a81fdfe3f4e854c9cb1164f77a6f10aeaaf16f83874580fd6bb035a6a8f`，385,554 bytes。

| # | 契约判据 | 实测 | pass |
|---|---|---|---|
| ① | shape `[B,22,15,15]→[B,7]` | ORT `['batch',22,15,15] → ['batch',7]` | **PASS** |
| ② | opset 17 | `[(domain="", version=17)]` | **PASS** |
| ③ | <10 MB | 385,554 B = **0.3677 MB** | **PASS** |
| ④ | 无 Loop/Scan | op 直方图 Loop=0、Scan=0；365 节点全静态 | **PASS** |
| ⑤ | ORT 可跑、输出有限 | batch 1/2/4 全 finite；`validate_onnx_file` valid=True, latency 1.034 ms | **PASS** |

**合规五条：5/5 PASS**（附加：ONNX initializer 87,575 参数，远低于 3M 上限）。op 直方图含 `MatMul 12, Softmax 2, LayerNormalization 5, Conv 1, Gemm 2, Where 13, ...`，无控制流节点。校验脚本 `kanban_t_aaa58193_scratch/check_onnx.py`（可复现）。

**定版未覆盖**：训练前后 `outputs/residual_fusion_ppo.onnx`（`347f1023…64025`）与 `outputs/residual_fusion.onnx`（`576ad0f6…df221`）sha256 未变。

## 5. 离线评测（CPU `.venv`，50 场 `--practice --mirrored-bo2 --seed 0`）
| 模型 | W/D/L | win_rate | 判据线 | 结果 |
|---|---|---|---|---|
| transformer `residual_transformer_ppo.onnx` | 48/0/2 | **96.0%** | ≥96% | 持平过线 |
| CNN 基线 `residual_fusion_ppo.onnx`（同命令复测） | 48/0/2 | **96.0%** | 应 96% | 复测一致 |

- 两次独立运行 W/D/L 与全部遥测（avg_score 55.4、avg_ticks 22.08、series 24:1、class_hits 248/216、class_kills 26/22）**逐字段完全相同**——不是 seed 噪声，而是两模型在这套对局上做决策一致。
- 行为诊断（`compare_logits.py`，1000 batch 随机 probe）：`tf_init` 与规则策略 **delta=0**（bit-exact）；`tf_ppo` 与规则 delta 最大 3.32、100% 元素非零 → **残差确实学到了非零修正**；`tf_ppo` 与 `cnn_ppo` 最大 delta 13.84，但 **argmax 相同比例 98.4%** → 解释了 50 场结果完全一致。transformer 残差比 CNN 更贴近规则（3.32 vs 16.09）。

## 6. 判据结论（事先写死）
- **成立**：本地 50 场胜率 **96.0% ≥ 96%**，与 CNN 200u 基线持平；无塌缩、无 NaN → **通过**。
- **但不涨分**：与 CNN 基线逐字段相同（48/0/2），未超过基线。本预算（同 seed / 200u / 同超参）下换 transformer backbone **没有带来可测收益，也没有掉分**。
- 本卡**不上线验真**；线上是下一步。

## 7. pytest（CPU `.venv`）
- 训练前存档基线：**47 passed**（exit 0，无 failed/error）；新代码全在 scratch，未改 `train/` 源文件。

## 8. 异常与备注
- 无训练失败、无 NaN/Inf、无塌缩。BC kl_mean 0.1620 略高于 CNN 0.1203，但 argmax 一致率与最终外部胜率均一致。
- 内部 rollout win_rate 末段 ~0.12（self-play 池含 8 个快照对手，非 vs base_rusher），与 external 96% 不矛盾，沿用 CNN 基线同样现象。
- 唯一产物为新文件名 `residual_transformer_ppo.onnx` / `residual_transformer_init.onnx`，两份定版 sha 未变；未上传、未碰线上账号、未打 ranked。

## 9. 复现命令
```bash
cd train
GP=".venv-gpu/Scripts/python.exe"
PY=".venv/Scripts/python.exe"
SC="kanban_t_aaa58193_scratch"
# 1) init 校验（零起点 / bit-exact）
PYTHONPATH="$SC;src" "$GP" "$SC/transformer_train.py" --mode init --config "$SC/residual_transformer.yaml"
# 2) GPU 三段式训练（BC -> PPO 200u，shield 跳过）
PYTHONPATH="$SC;src" "$GP" "$SC/transformer_train.py" --mode train --stage all --config "$SC/residual_transformer.yaml"
# 3) 合规校验
"$GP" "$SC/check_onnx.py"
# 4) 离线评测（transformer vs base_rusher）
PYTHONPATH=src "$PY" -m tankgo_rl.cli.evaluate --model-a ../outputs/residual_transformer_ppo.onnx \
  --model-b base_rusher --matches 50 --practice --mirrored-bo2 --seed 0 --json
# 5) 同命令复测 CNN 基线
PYTHONPATH=src "$PY" -m tankgo_rl.cli.evaluate --model-a ../outputs/residual_fusion_ppo.onnx \
  --model-b base_rusher --matches 50 --practice --mirrored-bo2 --seed 0 --json
```

---

Let me write this report.</think:6124c78e>No NaN/Inf, no collapse. Now I'll write the final report with all evidence<tool_call:6124c78e>write_file<arg_key:6124c78e>content</arg_key:6124c78e><arg_value:6124c78e># 2026-12-18 L5 训练：transformer 残差头 vs CNN 同配置比胜率

> **范围纪律**：本卡只做本地训练+导出+离线评测。训练只用 `.venv-gpu`、评测/pytest 只用 CPU `.venv`；未改 `train/` 原版源码（新代码/配置全在 scratch）；新 ONNX 只用新文件名，**未覆盖** `outputs/residual_fusion_ppo.onnx` 与 `outputs/residual_fusion.onnx`；未上传、未碰线上账号、未打 ranked。
> **判据（实验前写死）**：本地 50 场胜率 ≥96%（与 CNN 200u 基线持平或更高）且无塌缩/NaN → 成立；<96% 如实报。本卡**不上线验真**。

**日期**：2026-12-18
**实验线**：scratch `kanban_t_aaa58193_scratch/`（配置 `residual_transformer.yaml`，训练脚本 `transformer_train.py`，头定义 `transformer_residual_head.py`）
**依赖**：L5 冒烟 backbone `kanban_t30923fa7_scratch/transformer_smoke.py`（本报告内自包含副本）、`train/residual_train.py`（逐字节复制后仅换头 import）、`onnx_io.py` 导出链

---

## 1. 配置差异（相对 `train/configs/residual_fusion.yaml`）

只改任务书允许的四项，其余超参原样：

| 项 | CNN 基线 | transformer（本卡） |
|---|---|---|
| 残差头 | CNN（`hidden_channels=16`, `num_res_blocks=2`, `proj_channels=8`, `hidden_dim=48`） | transformer（`d_model=64`, `nhead=4`, `ffn_dim=128`, `num_layers=2`, `hidden_dim=64`），显式手写 MHA、固定 225 token |
| 输出路径 | `residual_fusion_ppo.onnx` / `residual_fusion.onnx` | `residual_transformer_ppo.onnx` / `residual_transformer_init.onnx`（新名） |
| PPO updates | 200 | 200 |
| shield 段 | 100 updates | **0（跳过，已证退化 96%→60%）** |

未变：seed=42、BC 2394 样本（48 episodes×3 epoch）、lr/KL、pool/eval 全部、`rule_profile=rush`、规则冻结（`final_logits = rule_logits + residual_logits`）。

## 2. 初始化校验（零起点 / bit-exact）

 `--mode init`（CPU 导出链，无 GPU）：

| 项 | 值 |
|---|---|
| 残差可训练参数 | **87,624**（= L5 冒烟 transformer） |
| 末层零初始化 | **true**（weight + bias 全零） |
| 规则部分可训练参数 | **0**（冻结） |
| vs `rule_based.onnx` 500 batch | **mismatched=0，bit_exact=true** |

即融合起点严格等于纯规则策略，符合 RPL「f_θ(s)≡0」不变量。产物 `outputs/residual_transformer_init.onnx`（sha256 `e2e83f7c2ae3d35d6dd821b33d08f1b84aca4da5cf328a38189a71082bb30b66`，383,936 B）。

## 3. 训练（GPU，exit 0）

- 环境：`.venv-gpu`（torch 2.9.1+cu128, cuda True）；`transformer_train.py --mode train --stage all`
- **nvidia-smi**：跑前 `1048 MiB / 16311 MiB`（空闲 15003 MiB，判据 >8GB 过）；跑后 `1049 MiB / 16311 MiB`（已回落，判据 <2GB 过，GPU 0%）。记录见 `gpu_before.txt` / `gpu_after.txt`
- **BC 预热**：2394 样本，3 epoch，kl_mean=**0.162039**，argmax 一致率 1.0 → **0.9662**（与 CNN 基线一致率相同）
- **PPO（只训残差，规则冻结）**：200 updates，elapsed **931.51 s**，内部 composite=**0.6562**（与 CNN 200u 基线相同）；末 update `rule_kl=0.1732`、`approx_kl=0.0001`、`clip_frac=0.00149`、`shield_hits=0`、`early_stopped=0`
- **shield 段**：`updates=0` → skipped（shield 已证退化）
- 规则部分可训练参数 0；全程 200 行 `ppo_metrics.jsonl` **无 NaN/Inf**；无动作塌缩（评测 assault/sniper 命中 248/216、击杀 26/22 均非零）
- 原始日志：`kanban_t_aaa58193_scratch/train.log`；汇总：`run/summary.json`、`run/ppo_metrics.jsonl`、`run/ppo_model.pt`、`run/bc_model.pt`

## 4. 导出 ONNX + 合规校验

产物：`outputs/residual_transformer_ppo.onnx` — sha256 `f29d0a81fdfe3f4e854c9cb1164f77a6f10aeaaf16f83874580fd6bb035a6a8f`，385,554 bytes。

| # | 契约判据 | 实测 | pass |
|---|---|---|---|
| ① | shape `[B,22,15,15]→[B,7]` | ORT `['batch',22,15,15] → ['batch',7]` | **PASS** |
| ② | opset 17 | `[(domain="", version=17)]` | **PASS** |
| ③ | <10 MB | 385,554 B = **0.3677 MB** | **PASS** |
| ④ | 无 Loop/Scan | 直方图 Loop=0、Scan=0；365 节点全静态 | **PASS** |
| ⑤ | ORT 可跑、输出有限 | batch 1/2/4 全 finite；`validate_onnx_file` valid=True、latency 1.034 ms | **PASS** |

**合规五条：5/5 PASS**（附加：ONNX initializer 87,575 参数，远低于 3M）。op 直方图含 `MatMul 12 / Softmax 2 / LayerNormalization 5 / Conv 1 / Gemm 2 / Where 13 / Unsqueeze 26 / ...`，无控制流节点。校验脚本：`kanban_t_aaa58193_scratch/check_onnx.py`（可复现，机器数据 `onnx_compliance.json`）。

**定版未覆盖**：训练前后 `outputs/residual_fusion_ppo.onnx`（`347f10230af32229e99953de0d5ebc5dd37ecc6c471ebead895924fbeba64025`）与 `outputs/residual_fusion.onnx`（`576ad0f61557bb7ff95088a178d90b1a88e794c30bb099379983afb45b5df221`）sha256 逐字节未变。

## 5. 离线评测（CPU `.venv`，50 场 `--practice --mirrored-bo2 --seed 0`）

| 模型 | W/D/L | win_rate | 判据线 | 结果 |
|---|---|---|---|---|
| transformer `residual_transformer_ppo.onnx` | **48/0/2** | **96.0%** | ≥96% | 持平过线 |
| CNN 基线 `residual_fusion_ppo.onnx`（同命令复测） | **48/0/2** | **96.0%** | 应 96% | 复测一致 |

- 两次独立运行的 W/D/L 与全部遥测（`avg_score_a=55.4`、`avg_ticks=22.08`、`series 24:1`、`green/orange=25/25`、`class_hits 248/216`、`class_kills 26/22`）**逐字段完全相同**——不是 seed 噪声，而是两模型在这套对局上决策一致。
- 行为诊断 `compare_logits.py`（1000 组随机 probe，机器数据 `logit_compare.json`）：
  - `tf_init` vs 规则：**delta=0，nonzero_frac=0**（零起点 bit-exact，复核 §2）
  - `tf_ppo` vs 规则：max delta **3.3219**、nonzero_frac **1.0** → 残差确实学到非零修正，**未塌缩成 0**
  - `cnn_ppo` vs 规则：max delta 16.0927
  - `tf_ppo` vs `cnn_ppo`：max delta **13.8381**，但 **argmax 一致率 98.4%** → 解释了 50 场结果逐字段相同；transformer 残差比 CNN 更贴近规则（3.32 vs 16.09）

## 6. 判据结论（事先写死）

- **成立**：本地 50 场 **96.0% ≥ 96%**，与 CNN 200u 基线持平；无塌缩、无 NaN → **通过**。
- **但不涨分**：与 CNN 基线逐字段相同（48/0/2），未超过基线。本预算（同 seed / 200u / 同超参）下，把融合残差头从 CNN 换成 transformer **没有带来可测收益，也没有掉分**。
- 本卡**不上线验真**；线上是下一步。

## 7. pytest（CPU `.venv`）

- 训练前存档基线：**47 passed**（exit 0，无 failed/error）。新代码全在 scratch，`train/` 源文件未改。

## 8. 异常与备注

- 无训练失败、无 NaN/Inf、无塌缩。BC `kl_mean=0.1620` 略高于 CNN 的 0.1203，但 argmax 一致率与最终外部胜率均一致。
- 内部 rollout win_rate 末段约 0.12（self-play 池含多个快照对手，非 vs base_rusher），与外部 96% 不矛盾，CNN 基线同样现象。
- 唯一新增产物为 `residual_transformer_ppo.onnx` / `residual_transformer_init.onnx`；两份定版 sha 未变。未上传、未碰线上账号、未打 ranked。

## 9. 复现命令

```bash
cd train
GP=".venv-gpu/Scripts/python.exe"
PY=".venv/Scripts/python.exe"
SC="kanban_t_aaa58193_scratch"
# 1) init 校验（零起点 / bit-exact）
PYTHONPATH="$SC;src" "$GP" "$SC/transformer_train.py" --mode init --config "$SC/residual_transformer.yaml"
# 2) GPU 三段式训练（BC -> PPO 200u，shield 跳过）
PYTHONPATH="$SC;src" "$GP" "$SC/transformer_train.py" --mode train --stage all --config "$SC/residual_transformer.yaml"
# 3) 合规校验
"$GP" "$SC/check_onnx.py"
# 4) 离线评测：transformer vs base_rusher
PYTHONPATH=src "$PY" -m tankgo_rl.cli.evaluate --model-a ../outputs/residual_transformer_ppo.onnx \
  --model-b base_rusher --matches 50 --practice --mirrored-bo2 --seed 0 --json
# 5) 同命令复测 CNN 基线
PYTHONPATH=src "$PY" -m tankgo_rl.cli.evaluate --model-a ../outputs/residual_fusion_ppo.onnx \
  --model-b base_rusher --matches 50 --practice --mirrored-bo2 --seed 0 --json
```

**机器可读数据**：`kanban_t_aaa58193_scratch/{onnx_compliance.json, logit_compare.json, eval_transformer.json, eval_cnn_baseline.json, run/summary.json, run/ppo_metrics.jsonl}`
