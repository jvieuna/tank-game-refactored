# V13-清单B · 兄弟项目可复用产物清单（只读）

- **任务号**：V13-清单B
- **执行者**：dev-coder-x
- **性质**：只读盘点，**不移动/不删除/不重命名任何文件**
- **目标**：列出 `tank-game-codex` / `tank-game-yolo` / `tank-game-yolo2` / `tank-game-yolo3` 里值得整合进 `tank-game-refactored` 的产物

## 背景

阿哲决定只开 `tank-game/` 一个项目，新项目以 V11 为起点。四个兄弟项目的产出不要整搬，只挑**事实层可复用资产**（模型 ONNX、已验证结论、共享数据）整合进去；判断层（DEVLOG/HYPOTHESES/work）留原地当历史档案。

## 盘点范围

`` 下：`tank-game-codex/`、`tank-game-yolo/`、`tank-game-yolo2/`、`tank-game-yolo3/`

## 任务

产出 `tank-game/migration/manifest-B-siblings.md`，按项目分别列：

### 每个项目三张表
1. **可复用模型 ONNX**：路径 / 大小 / sha256 前12 / 是否与 tank-game 已有模型重复（按完整 sha256 比对，不只看文件名或前缀！）/ 建议的规范名（`<role>_<src_sha12>[_<variant>]`，CONVENTIONS §3c）
2. **可复用事实/结论**：`facts/`、`REFERENCE.md` 里的硬事实、已验证结论（规则契约、模型基线、失败边界）——列路径与一句话摘要；**不搬它们的判断层**（DEVLOG/HYPOTHESES/CONVENTIONS/PLAN/work）
3. **可复用数据**：`data/` 里的回放/数据集——列路径、大小、与 tank-game 已有 data 是否重复

### 汇总表
- 四个项目合计：可复用 ONNX 数（去重后）、可复用事实文件数、可复用数据大小
- **去重清单**：与 tank-game 已有资产 sha256 完全相同的（标注"已在 tank-game，不需搬"）
- **遗留历史**：每个项目留在原地的内容总大小

## 硬约束

1. **只读**：不移动、不删除、不重命名任何文件。
2. **按完整 sha256 去重**，不按文件名/前缀（此前踩过 `mixed_bc` vs `tg__bc_best__68af96` 同权重不同名的坑）。
3. **不读兄弟项目判断层内容**（DEVLOG/HYPOTHESES/work 只统计大小，不搬不入清单细节）。
4. 不输出任何凭据或账号信息。

## 交接摘要

```
1. 四项目可复用 ONNX: __ 个（去重后 __ 个）
2. 可复用事实文件: __ 个
3. 可复用数据: __ MB
4. 与 tank-game 重复(免搬): __ 个
5. 遗留历史总大小: __ GB
6. 清单路径
```
