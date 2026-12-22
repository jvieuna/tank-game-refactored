# V13-搬移2 · 批量脚本化搬迁（tank-game → tank-game-refactored）

- **任务号**：V13-搬移2
- **执行者**：dev-coder-x
- **优先级**：高
- **计算资源**：本机 CPU，纯 IO
- **目标目录**：`tank-game-refactored/`
- **性质**：本地整理，**不推远端**（仓库已建但阿哲决定不推）

## 背景与失败教训

**上一张卡 `t_8138cc16` 失败**：它被当成"手工活"来做——逐项读三份清单、逐个核对、逐个复制，跑了几十分钟**新目录 0 文件**。**教训：搬迁是机械活，必须用脚本批量做，不能手工核对。**

**本卡的做法**：**第一步就写脚本**，让脚本解析清单表格 → 生成复制计划 → 批量执行 → 批量校验。人只做判断，不做搬运。

**清单格式已探明（附录是规整表格，可直接解析）**：
```
| `work/v11_eval_panel/baseline_run/xxx.json` | 349 | `f9ee171a41b0` |
| 路径 | 字节 | sha12 |
```
路径在反引号里，是相对 `tank-game/` 的路径。

## 任务

### 阶段 1：写批量脚本（先写脚本，再执行）

在 `tank-game/migration/scripts/` 建三个脚本（**都要能被单独重跑、幂等**）：

**`parse_manifest.py`**
- 解析三份清单的表格 → 输出统一的 **复制计划 JSON**：`{"src_root":..., "dst_root":..., "items":[{"rel_path":..., "bytes":..., "sha12":..., "tier":"必带|可选带|兄弟项目|shared", "action":"copy|skip|rewrite"}], "skipped":[...], "notes":[...]}`
- 必带项 = 清单A 附录全部行（9,392 行左右）
- 可选带项 = 清单A 表 2 + 清单B 建议搬的事实文件 + 清单C 的 shared 带入项
- **黑名单过滤**：清单C 表 4 的 A 档一律 `action=skip`，**不复制**
- 兄弟项目项（清单B）：按其"建议规范名"改写目标路径到 `models/`
- 解析失败的行**记进 `notes` 并计数**，不静默跳过

**`execute_migration.py`**
- 读复制计划 → 批量复制（`shutil.copy2` 保留 mtime；用 `os.scandir` 递归，不用 `rglob` 逐个 stat）
- **扁平化映射规则**（在脚本里显式实现，不靠人记）：
  - `outputs/*.onnx` 与 `work/**/outputs/*.onnx` → `models/<规范名>.onnx`
  - `work/v11_*/`, `work/v12_*/` 的脚本与 JSON → `work/<原目录名>/...`（去掉日期与 run 后缀）
  - `facts/*.md` → `facts/`
  - `reports/**` → `reports/`（同名冲突时按 sha 去重，保留清单A 指定的那份）
  - `shared/research/*.md` → `research/`
  - `docs/**` → `docs/`
  - 其余保持相对路径
- **同名同 sha 去重**、**同名异 sha 保留两份并在 manifest 记 `dup`**
- 每拷完 500 个打印进度；**总耗时与速率要打印**
- 输出 `migration/exec_report.json`：成功/失败/跳过计数、耗时、每个失败项的路径+原因

**`verify_migration.py`**
- 校验：① 复制计划里 `action=copy` 的每项，目标存在且 **sha12 匹配**（不匹配 → fail）
- ② 目标文件**无 >100 MB**（GitHub 限制），报最大 5 个
- ③ **凭据扫描**：对目标目录全量扫 password/secret/token/api_key/pem/`team-[0-9a-f]{12}`/714a/714b/teacher-squad/主机名/IP/学号/`D:/fs/home`/`C:/Users` → **0 命中**
- ④ 生成 `MANIFEST.sha256`（每文件一行，`sha256sum -c` 可过）
- ⑤ 写 `PRIVACY-AUDIT.md`：命中分类统计（禁入/改写/干净）+ 改写清单（**不写原值**）

### 阶段 2：脱敏改写（**脚本化，不用手工改 102 个文件**）

**`rewrite_sanitize.py`**
- 规则化替换（全仓统一、幂等）：
  - 绝对路径 `...` → 相对路径 `...`
  - `...` → 相对
  - `<HOME>/...`、`<HOME>/...` → `<HOME>/...`
  - 账号别名 `acct-N` → `acct-<N>` 泛化；`教师集群` 等实体别名 → 泛化词
  - 主机名/IP → `<HOST>` / `<IP>`
  - 学号字段 → `<STUDENT_ID>`
- **两个已知凭据字面量文件** `ssh_run.py` / `pull_models.py` → **改成从环境变量读**（模板给出）
- 每处替换记进 `PRIVACY-AUDIT.md`（文件+规则+次数，**不写原值**）

### 阶段 3：三份入口文档

**脚本生成还是手写都行，但内容必须到位**：
- `README.md`：项目是什么 / 目录怎么读 / 三条关键结论怎么复现 / 外部 agent 怎么用 issues 提建议
- `STATUS.md`：**以 V11 为起点**的当前状态（V11 三卡结论 + V12 Ln1-1 完成 + 下一步），**不写 V1-V10 过程**
- `MOBILE-BRIEF.md`：一页纸（进展 / 已知结论 / 待决策 / 怎么回建议）
- `issues/README.md` + 一个模板 issue（标题/背景/建议/依据/影响面）

### 阶段 4：`.gitignore`

按清单C §4 的 26 条（可增补），必须挡住：`data/`、`train/`、`kanban_*_scratch/`、`secrets/`、`.env`、`*.pem`、`*.secret.json`、`**/__pycache__/`、`work/**/replays/`、`work/**/*.npz`、`*.log`

## 硬约束

1. **不删除、不移动原项目任何文件**——只在新目录建副本。
2. **凭据值一个字都不写进任何新文件**（含脚本输出、审计报告、manifest）。
3. **不推远端**。
4. 脚本要**幂等可重跑**（重跑不产生重复文件、不报错）。
5. **不要手工逐个复制**——一切经脚本。手工只做三份入口文档的内容判断。
6. 数字带出处（sha12 + 清单行）。

## 验收（必须全过）

```
[ ] exec_report.json: 成功 __ / 失败 __ / 跳过 __，耗时 __
[ ] 复制计划与三清单对账：必带 __ / 兄弟 __ / shared __，解析失败 __ 行
[ ] sha12 校验：全过（不匹配 __）
[ ] 凭据扫描：0 命中
[ ] MANIFEST.sha256 可 sha256sum -c 通过
[ ] 三份入口文档 + issues 模板就位
[ ] .gitignore 就位
```

## 交接摘要

```
1. 脚本: __ 个（路径）
2. 复制计划: __ 项（必带__/兄弟__/shared__），解析失败__行
3. 执行: 成功__/失败__/跳过__，耗时__
4. sha12 校验: __ 通过 / __ 不匹配
5. 凭据扫描: __ 命中（必须0）
6. 总大小 __ MB，最大文件 __
7. MANIFEST.sha256 __ 行，校验 __
8. 三份入口文档: 就位
9. 异常/偏离
```
