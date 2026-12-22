# 模型资产在 HuggingFace（不在 git 里）

## 为什么要挪

`models/` 里的 140 个 ONNX 共 **86.9 MB**。单个文件最大 4.8 MB（远低于 GitHub 100 MB 硬限），所以推 git 不会封号——但仓库会变成"绝大部分体积是二进制模型"，clone 慢、diff 无意义、审阅看不见改动。

**结论**：模型是**二进制产物**（发布物），代码和文档才是**源码**（版本管理对象）。分开管。

## 模型在哪

**HuggingFace Hub**：`https://huggingface.co/<owner>/tank-game-models`

> ⚠️ 上传需要 HF token（write 权限）。仓库名与上传命令见 `migration/models_manifest.json` 的 `repo` 字段。

## 目录结构

```
onnx/                       ← 全部 ONNX，文件名 <原名>__<sha12>.onnx
models_manifest.json        ← 每个模型的 sha256 / sha12 / 字节数 / 分类
README.md                   ← 分类说明与用途
```

**文件名规范**：`<原名>__<sha12>.onnx` —— sha12 必须进名（项目规范 §3c）。
源目录里 `t_L7_ctrl/u040.onnx` 与 `t_L7_teacher/u040.onnx` 是**不同模型**，扁平化会撞名 —— 加 sha 后缀是必须的。

## 怎么取模型

```python
from huggingface_hub import hf_hub_download
p = hf_hub_download(
    repo_id="<owner>/tank-game-models",
    filename="onnx/opponent_e8c466b27e36_bc__5d04103168ec.onnx",
    repo_type="model",
)
```

或 CLI：
```bash
hf download <owner>/tank-game-models --include 'onnx/*.onnx' --local-dir ./models
```

## 完整性校验

`models_manifest.json` 里有每个文件的 sha256。校验：

```python
import json, hashlib
m = json.load(open('models_manifest.json', encoding='utf-8'))
for x in m['models']:
    h = hashlib.sha256(open(f"onnx/{x['filename']}", 'rb').read()).hexdigest()
    assert h == x['sha256'], x['filename']
```

## 分类

| category | 数量 | 含义 |
|---|---|---|
| `opponent-sparring` | 7 | **V12 蒸馏陪练对手**（当前最有用的资产） |
| `bc-distill` | 21 | 行为克隆蒸馏模型 |
| `rule-anchor` | 16 | 规则族锚点（讲义作对照基线，**不参选天梯**） |
| `t_l7-series` | 21 | L7 课程学习系列 |
| `v-series-legacy` | 26 | V5/V8/V9 历史模型 |
| `residual-fusion` | 10 | 残差融合（历史上唯一过同分段涨分线） |
| `architecture-probe` | 6 | 架构探针（conformer/cnn/gmlp） |
| `l3-scaling` | 5 | L3 scaling |
| `ab3f-distill` | 3 | ab3f 蒸馏线 |
| `baseline` / `baseline-alt` | 5 | 基线 |
| `search-distill` | 2 | 搜索蒸馏（PUCT） |
| `candidate` | — | 候选模型 |
| `other` | 18 | 未归类（历史遗留） |

## 别名的存在

14 组模型是**同一 sha 的不同叫法**（如 `bc_best__5d04103168ec` 与 `opponent_e8c466b27e36_bc__5d04103168ec` 是同一个文件）。
这是有意的 —— 项目规范允许别名（"sha12 进名，别名记台账不再另起名"）。**别去重**，别名本身携带"这个模型扮演什么角色"的信息。

## 上传脚本

```bash
python migration/scripts/upload_models_to_hf.py --repo <owner>/tank-game-models
```

脚本会：建仓库 → 生成清单（sha256/sha12/分类）→ 上传 README + 清单 → 逐个上传 ONNX（失败重试 3 次）→ 打印成功/失败计数。

**它同时是可重建工具**：把 `models/` 重新生成后再跑一次即可，无需人工搬运。
