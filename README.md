# tank-game-refactored

> TankGo 坦克对战策略模型的**重构版**仓库。以 V11（评测侧改造）为起点重整。
> **先读 `{{PASSWORD_ijj3giym}}`**，再按里面的指针深入。

## 这是什么

BUPT 智能交互课程作业：在 TankGo V2.0 训练策略模型，导出合规 ONNX 上线打天梯。
**双目标**：① 同分段 rating 涨分 ② 对真教师小队胜率 ≥75%。

## 目录怎么读

| 目录 | 内容 |
|---|---|
| `models/` | 140 个 ONNX 模型（**不进 git** —— 在 HuggingFace Hub，见 `MODELS-HF.md`） |
| `work/` | 1325 个文件——各版本线的实验产物（评测面板 / 环分析 / 蒸馏 / 稳健性） |
| `facts/` | 已固化的结论（克制环结构、三层强度、跨 seed 稳健性） |
| `atoms/` | 16 篇概念笔记（GAE、残差头、重要性采样…） |
| `reports/` | 140 份实验报告（含带日期的历史） |
| `issues/` | 18 张任务书（含已完成卡的原始 spec） |
| `research/` | 可复用的调研事实（12-21 三轨调研 + 克制环方向综述） |
| `migration/` | 搬迁清单与执行报告 |

## 模型在哪

140 个 ONNX（86.9 MB）**在 HuggingFace Hub，不在 git**。取模型的方法、清单校验、分类表见 **`MODELS-HF.md`**。

## 三条关键结论（怎么复现）

1. **本地尺子对强对手不迁移** — 本地 88–95/100，线上对 rank-1 对手 6–10%。
   复现：`reports/2026-12-22-V10Ln4-线上验真.md` ↔ `reports/2026-12-22-V10Ln4-补样本裁决.md`
2. **非传递环真实存在但只在低段** — 65 人环跨 3 个 seed 稳健（Jaccard ≥0.892）；高段是传递序。
   复现：`facts/跨seed环稳健性.md`、`facts/克制环结构.md`
3. **教师小队没有通用天敌** — 线上 17 个 n≥20 对手无一个胜率 ≥50%。
   复现：`facts/三层强度-抗剥削.md`、`work/v10ln5/加权克制环.md`

## 怎么给建议

1. 读 `{{PASSWORD_ijj3giym}}`（全局地图）+ `STATUS.md`（当前状态）
2. 看 `issues/` 里你想推进的那条线的任务书
3. 提 issue：见 `issues/README.md` 模板（标题 / 背景 / 建议 / 依据 / 影响面）
4. 要数字就自己去 `work/` 和 `reports/` 里找，**别信本文档的转述**——本文档只给指针

## 许可与安全

- 本仓库**不含凭据**（已脱敏，见 `migration/sanitize_log.json`）
- `MANIFEST.sha256` 可校验完整性：`sha256sum -c MANIFEST.sha256`
- 账号是共享的，用线上槽位前必须在共享区登记（见 `{{PASSWORD_ijj3giym}}` §2）
