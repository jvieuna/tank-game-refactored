# V13-搬移 · 建 tank-game-refactored 骨架 + 搬移 + 脱敏（本地，不推送）

- **任务号**：V13-搬移
- **执行者**：dev-coder-x
- **优先级**：高
- **计算资源**：本机 CPU
- **目标目录**：`tank-game-refactored/`
- **远端**（已建好，**本卡不推**）：`https://github.com/jvieuna/tank-game-refactored`（public + issues）

## 背景

阿哲决定只开一个项目，新仓库 `tank-game-refactored` 以 **V11 为起点**，能用到的资料整合进去，用不到的留原地当历史。

**三张清单已出**（必读，是本卡的执行依据）：
- `tank-game/migration/manifest-A-tank-game.md`（1143 行 + 9496 行附录，tank-game 本体）
- `tank-game/migration/manifest-B-siblings.md`（40 KB，四个兄弟项目）
- `tank-game/migration/manifest-C-shared-and-privacy.md`（443 行，shared/server + **public 脱敏审计**）

**仓库已建**：`jvieuna/tank-game-refactored`（public、issues 开）。**本卡只做本地搬移 + 自检，推送由主线做**（推送需 App token，主线掌握）。

## 任务

### 1. 建骨架
`tank-game-refactored/`，目录结构：
```
README.md              ← 项目入口（重写）
STATUS.md              ← 以 V11 为起点的当前状态（重写）
CONVENTIONS.md         ← 从 tank-game 搬，保留 §2.1编号/§3b cap/§3c命名
MOBILE-BRIEF.md        ← 给手机/外部agent看的简报（新建）
facts/                 ← 全部事实卡
research/              ← shared/research 6 份（去标识后）
reports/               ← 结论报告 + 克制图离线HTML
models/                ← ONNX 资产（扁平化，按 §3c 规范名）
work/                  ← V11/V12 产物（脚本+JSON+报告，不含逐对大文件）
docs/                  ← 规则/契约类文档
issues/                ← 收件说明（新建）
.gitignore             ← 按清单C §4
```
**不要** `data/`、`train/`、`kanban_*_scratch/`、`.venv`。

### 2. 搬移（严格按清单）
- **必带 9,392 文件 / 83.61 MB**（清单A）——逐项按清单路径取
- **兄弟项目 43 个全新 ONNX + 17 份事实文件 + 107.32 MB 数据**（清单B）——按清单给的建议规范名放进 `models/`
- **shared 6 份 research + 脱敏规则版 REGISTRY/账号规范**（清单C）
- **ring65 逐对明细保留**（清单A 建议降级，主线决定保留——V11Ln8-3 结论依赖它复算）
- **同一权重的别名合并**：清单A §6.2 指出 `ab3f_distill_bc` 有两个 sha 两个别名 → 合并登记，保留一份权重
- **克制图 HTML 按 sha 去重**，只留 `reports/克制图/` 下那一份

### 3. 脱敏（public 仓库强制）
按清单C 的 A/B/C 三档：
- **A 档 127 个文件**：一律不带
- **B 档 102 个文件**：**必须改写**——把绝对路径 `D:/fs/workspace/projects/...` 换成相对路径、账号别名 `acct-N`/`教师集群` 去标识、学号字段清除
- **C 档 9309 个**：直接带
- **两个已知必须改的凭据字面量文件**（清单A §5）：`ssh_run.py`、`pull_models.py` → 改成从环境变量读
- **`.gitignore`**：按清单C §4 的 26 条（可增补）
- **写一份 `PRIVACY-AUDIT.md`**：列出最终带进仓的每个文件的命中情况（禁入/改写/干净），说明改写了什么（**不写原值**）

### 4. 重写三份入口文档
- **`STATUS.md`**：以 V11 为起点的当前状态（V11 三卡结论 + V12 Ln1-1 完成 + 下一步），**不写 V1-V10 的过程**
- **`README.md`**：项目是什么、目录怎么读、怎么复现关键结论、外部 agent 怎么用 issues 提建议
- **`MOBILE-BRIEF.md`**：一页纸——当前进展、已知结论、待决策项、怎么回建议
- **`issues/README.md`** + 一个模板 issue：给外部 agent 的投稿格式（建议格式：标题/背景/建议/依据/影响面）

### 5. 自检（必须全过才能交）
写 `work/_selfcheck/` 或临时脚本：
1. **无凭据**：对全仓文件扫 password/secret/token/api_key/pem/team-[0-9a-f]{12}/714a/714b/teacher-squad/主机名/IP/学号/`D:/fs/home`/`C:/Users` —— **0 命中**（文件名本身含 `ACCOUNT` 的除外，且该文件应是脱敏规则版）
2. **无大文件**：所有文件 <100 MB（GitHub 硬限制），报告最大 5 个文件
3. **总大小**报出
4. **sha256 清单**：对每个带进仓的文件算 sha256，写 `MANIFEST.sha256`（可直接 `sha256sum -c` 校验）
5. **清单一致性**：必带/兄弟项目/shared 的条目数与三张清单对账，列出差异

## 硬约束

1. **不删除、不移动原项目任何文件**——只在新目录里创建副本。
2. **凭据值一个字都不写进任何新文件**（含清单、审计报告）。
3. **不推远端**（主线做）。
4. `.gitignore` 必须挡住 `data/`、`train/`、`kanban_*_scratch/`、`secrets/`、`.env`、`*.pem`。
5. 数字带出处（sha256 + 清单行号）。
6. 搬移后 `MANIFEST.sha256` 必须能 `sha256sum -c` 通过。

## 交接摘要

```
1. 新项目文件数: __ / 总大小 __ MB
2. 必带 __ / 兄弟项目 __ / shared __（对账三清单）
3. 脱敏自检: 凭据命中 __（必须0）/ 改写 __ 个文件
4. 最大文件 Top5: __
5. MANIFEST.sha256: __ 行，校验结果 __
6. 三份入口文档已重写: README/STATUS/MOBILE-BRIEF
7. 异常/偏离
```
