# V13-清单A · tank-game 本体迁移清单（只读）

- **任务号**：V13-清单A
- **执行者**：dev-coder-x
- **性质**：只读盘点，**不移动/不删除/不重命名任何文件**
- **目标**：为 `tank-game-refactored`（以 V11 为起点）列出 tank-game 本体该带走的产物清单

## 背景

阿哲决定只开 `tank-game/` 一个项目，建新项目 `tank-game-refactored`，以 V11 为起点，能用到的资料整合进去，用不到的留原地当历史。本卡只做**清单**，不执行搬移。

## 盘点范围

``

## 任务

产出 `tank-game/migration/manifest-A-tank-game.md`，含四张表：

### 1. 必带（新项目核心）
- `STATUS.md`（将重写为 V11 起点，列出里面的 V11 段）
- `CONVENTIONS.md`（含 §3c 命名规范、§3b cap 豁免、§2.1 编号规范）
- `facts/` 全部文件（列出每个 + 大小 + sha12）
- V11 三卡产物：
  - `work/v11_eval_panel/`（frozen_set.json、scripts/、baseline_run/all.jsonl、reports/）
  - `work/v11_three_tiers/` + `facts/三层强度-*.md` + `reports/2026-12-22-V11L8-2-三层强度.md`
  - `work/v11_seed_robust/` + `facts/跨seed环稳健性.md` + `reports/2026-12-22-V11Ln8-3-跨seed环稳健性.md`
- V12Ln1-1 产物：`work/v12_opponent_distill/models/opponent_*.onnx`（7 份）+ `registry.json` + `reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md`
- 我方自有 ONNX 模型（`outputs/*.onnx`、`work/distill_ab3f/outputs/ab3f_distill_bc.onnx`、`work/v10ln1/models/mixed_bc.onnx` 等）——列出每个 + sha12 + 规范名对照（CONVENTIONS §3c）
- 克制图离线 HTML：`reports/克制图/` 三份

### 2. 可选带（结论类，需脱敏审查）
- `MEETING-NOTES.md`、`DEVLOG.md`、`HYPOTHESES.md`、`SCOREBOARD.md`、`MODELS.md`、`RESEARCH.md`
- 标注：DEVLOG 已很大（>160KB），建议只带 V10/V11/V12 段摘要还是全文，给建议
- `reports/` 下其它报告——按"事实/结论"vs"过程日志"分类列出

### 3. 不带（留原地当历史）
- 所有 `kanban_*_scratch/`（总计 >6G，尤其 `kanban_t_6f3c172b_scratch` 5G）
- `data/`（952M 回放）、`train/`（251M）、`.venv*`、`.git`、`__pycache__`、`.cache`
- 大型中间产物（`work/` 下非 V11/V12 的部分）——给出总大小

### 4. 脱敏黑名单（**绝对不进 public 仓库**）
- 扫描并列出所有含凭据/team_id/密码/服务器地址的文件（如 `.pms.yml`、`{{PASSWORD_*}}`、`monitor/.secret.json`、`.env`、任何含 `team-` 或密码字段的文件）
- **只列文件名和命中关键词，不打印凭据内容**

## 硬约束

1. **只读**：不移动、不删除、不重命名、不改任何文件（除产出这一份清单）。
2. 每个条目带路径 + 大小 + sha12（文件级）或统计（目录级）。
3. 脱敏黑名单只列路径与命中类型，绝不输出凭据值。
4. 不读兄弟项目的判断层（`work/`、`DEVLOG`、`HYPOTHESES`）。

## 交接摘要

```
1. 必带: __ 个文件 / __ MB
2. 可选带: __ 个文件 / __ MB（含脱敏审查结论）
3. 不带(历史): __ 个目录 / __ GB
4. 脱敏黑名单: __ 个文件（只列类型）
5. 清单路径
```
