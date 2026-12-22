# V13-清单C · shared/server 迁移与 public 脱敏审计（只读）

- **任务号**：V13-清单C
- **执行者**：dev-coder-x
- **性质**：只读盘点（未移动/删除/重命名任何文件；本文件是唯一新增物）
- **盘点根**：三个同级目录（本机 workspace 下的 `tank-game-shared` / `tank-game-server` / `tank-game`）
- **扫描工具**：脚本化正则扫描，输出只含「文件路径 + 命中类型 + 计数」，**不打印任何匹配内容**

> **本文件自身脱敏声明**：全文不出现 team_id 明文、密码明文、服务器地址明文、用户名明文、
> 内部绝对路径的具体盘符路径。出现的位置一律用**类型名**代替（如「服务器主机名」「账号 team_id 明文」）。
> 例外：文件名本身带账号别名的 4 个文件（见 §3.5），在 §3.5 单独标注为「文件名级命中」。
>
> **占位符约定**（全文统一）：
> - `<acct-A>` / `<acct-B>` / `<acct-<ID>>` = 原文件/正文中出现的**共享账号别名**（本仓实际为三个不同的账号代号）。
> - `<acct-N>` = 「任意账号别名」的通配写法。
> - `<本机盘符>` = 本机盘符（原文为具体盘符路径）。
> - `<server-host>` / `<port>` / `<server-user>` = 服务器连接三元组的占位。
> - 定位方法：上述含账号别名的**文件名**，在原目录用通配 `<acct-*>`（如 `*<acct-B>*`）即可定位到对应文件，
>   本文刻意不写出其真实别名，以免清单本身成为泄露面。

---

## 0. 结论速览

| 维度 | 数字 |
|---|---|
| shared 候选文件 | 50 |
| server 候选文件 | 9 |
| tank-game 候选文件（按清单A/B 口径：顶层 md/yml + facts/ reports/ issues/ atoms/ docs/ PLANS/ + V11/V12 work 产物） | 9479（其中 work/ 9270，非 work 209） |
| **A 档·禁入原样**（含真实敏感值） | **127**（shared 31 / server 5 / tank-game 91） |
| **B 档·需改写后带**（无凭据，但含内部工作区路径 / 账号别名 / 学号字段） | **102**（shared 12 / server 3 / tank-game 87） |
| **C 档·干净可带** | **9309**（shared 7 / server 1 / tank-game 9301） |
| `.gitignore` 建议条目 | 26（见 §4） |

判定口径：
- **A 档** = 文件内**实际含有**敏感值（凭据字面量 / 账号 team_id 明文 / 服务器主机名 / 公网 IP / 绝对用户路径 / 凭据文件名引用 / SSH 连接参数硬编码）。
- **B 档** = 无敏感值，但含**对外不宜保留**的内部标识（内部工作区绝对路径、账号别名 acct-N、实体别名「教师集群」、学号字段）。技术上可原样上传，但 public 仓库里应改写或去标识。
- **C 档** = 无命中，可直接进 public。

---

## 1. shared 带什么（`tank-game-shared/`）

### 1.1 `research/` —— 全部带（6 个文件）

| 路径 | 大小 | sha12 | 判定 | 说明 |
|---|---|---|---|---|
| `research/00-SYNTHESIS.md` | 4524 | `b35690eccbe4` | B | 三轨调研收口。仅账号别名命中 1 处；去标识后可带 |
| `research/01-academic-methods.md` | 47800 | `ca51e119f8f0` | **C** | 干净，直接带 |
| `research/02-oss-practices.md` | 24930 | `84a84dbf6f72` | **C** | 干净，直接带 |
| `research/03-diagnosis-frameworks.md` | 22277 | `91e01f28634a` | **C** | 干净，直接带 |
| `research/04-paradigm-bottlenecks.md` | 23631 | `1eb70a1c95ff` | B | 内部工作区路径 1 处，改写后可带 |
| `research/05-克制环综合与下一步方向.md` | 17716 | `97a79378323f` | **C** | 干净，直接带 |

**结论**：6/6 全部带入新项目。其中 4 个零改写，2 个仅需去标识（别名/路径），无凭据类问题。

### 1.2 `REGISTRY.md` —— 带，但**必须重写指针**

- 现文件 27886 B，sha12 `9d9cda1db65e`，判定 **A**：含服务器主机名 + 账号 team_id 明文；另有内部工作区路径、实体别名、账号别名命中。
- 现文件是**跨 5 项目的绝对路径登记表**（形如 `<本机盘符>:/fs/workspace/projects/ml_homework/...`）。新项目单仓后这些指针全部失效。

**重写建议（结构）**：

| 段 | 处理 |
|---|---|
| `## 快速索引` 表 | 保留（是纯指针索引，无值） |
| `## fact` 表 | 保留条目 **名 + 类型 + sha12 + 产出 + 时间 + 用途**；**真相源列** 改为「历史资产在原目录 `<原项目相对路径>`」或「已并入本仓 `<新路径>`」 |
| `## data` 表 | 目录级条目改为「历史资产在原目录」；不写本机绝对路径 |
| `## model` 表 | 同上，保留 sha12 与规范名 |
| `## 已知缺口` / 各项目登记段 | 合并为「历史资产分布」一段，按项目分组，只留指针+用途 |
| 任何指向服务器的条目 | 主机名一律替换为占位符 `<server-host>` |

**要点**：REGISTRY 的价值是「资产在哪、sha 是多少」，不是「绝对路径」。重写后 sha12 必须保留，否则失去可核对性。

### 1.3 `COLLABORATION-CONVENTIONS.md` —— 带，但**只保留仍适用条款**

- 现文件 14707 B，sha12 `d04f36346ad2`，判定 **B**：仅账号别名命中 6 处（acct-N），无凭据/服务器地址/路径。**技术上可原样带**，但去标识后更干净。

单项目化后条款存废判断：

| 条款 | 存废 | 理由 |
|---|---|---|
| §1 核心分层（事实共享/判断隔离/结果层） | **保留** | 判断层隔离是本项目内部纪律，仍是防污染的核心机制 |
| §2 push/pull 通道、§2b issues、§2c 异步会议、§2e 视觉分析提报 | **删** | 单项目无对端，inbox/outbox/issues 广播无对象 |
| §2f 账号使用纪律（五条硬规矩） | **保留（脱敏改写）** | 「先登记后使用 / 必带场次与结束时间 / 用完销账 / 只打 ranked:false / 用完恢复 SOTA + 凭据不复制」是**通用操作纪律**，与多项目无关；仅账号别名需去标识 |
| §2d 派活方式 kanban vs subagent | **保留（简写）** | 本项目仍用 kanban 派 dev-coder-x，纪律条目（建卡后验证 started_at、任务书自包含、worker summary 是自述须核对产物）仍适用 |
| §3 复用流程（查登记处→补登记→自己跑→留真相源→登记指针） | **保留（降级）** | 跨项目「别重跑」仍有意义（对历史资产），但第 ④⑤ 步的跨项目语境改为「留本仓真相源 + 登记指针」 |
| §4 顶层目录规范（REFERENCE/facts/data/model/outbox/inbox/work） | **保留（裁剪）** | 保留 `facts/` `data/` `model/` `work/` 四个对外/内部目录；`inbox/outbox` 无对端可删 |
| §5 登记处维护 | **保留（简写）** | 「谁产出谁登记、不删历史条目、过时标已弃用」仍适用 |
| §6 翻盘判据（M7） | **保留** | §6 三条判据中「登记处空转」「判断层边界要重划」仍成立；「目录规范别扭」一条仍适用 |
| §7 与已有约定的关系 | 保留 | 说明不覆盖项目内规范 |
| Getting Started「五个项目通用」「yolo3 试验品」等叙述 | **删/改写** | 已不适用 |
| 全文 M7 提示、事实/判断层理由 | **保留** | 属判据纪律本体 |

**建议**：新文件命名 `CONVENTIONS-collab.md` 或直接并入新项目 `CONVENTIONS.md` 的「跨会话协作与纪律」段。**不带**账号别名字面量（「acct-A/acct-B」改成 `<共享账号A>` `<共享账号B>`）。

### 1.4 `intelligence/` —— 带 4 个，禁 3 个

| 路径 | 大小 | sha12 | 判定 | 带否 | 说明 |
|---|---|---|---|---|---|
| `intelligence/README.md` | 4251 | `bcdb64ba3250` | B | **带**（改写） | 抓取脚本说明与硬边界；仅内部路径 + 实体别名命中。**脱敏价值最高**：它写清了「只读公开 API / 不碰登录 / 不上传 / 不打 ranked / 按 sha 聚合不按 team_id 聚合」——这是可公开的方法论 |
| `intelligence/HOWTO-fetch-replays.md` | 5874 | `5374c4a1673e` | A | 带（重写） | 含服务器主机名 + 实体别名 + 账号别名；把主机名替成占位符、别名去标识后可带 |
| `intelligence/teacher_match_scraper.py` | 16534 | `21b970dbf9bf` | A | 带（重写） | 脚本本身只有服务器主机名 2 处硬编码；把主机名改成**从环境变量读**（`os.environ["TANKGO_API_BASE"]`）即可带——这样脚本反而成为 public 仓里最有价值的可运行示例 |
| `intelligence/teacher_matches.jsonl` | 1634767 | `b99af91b283b` | A | **禁带** | 1.6 MB 历史库，账号 team_id 明文 181 处 + 实体别名 1882 处。**体积大 + 身份密集**，public 仓不值得为此做脱敏 |
| `intelligence/teacher_model_winrate.md` | 118242 | `21dfb0663107` | A | **禁带** | 统计报告含主机名 + team_id 明文 + 账号别名；且与 jsonl 强耦合 |
| `intelligence/scraper.log` | 172803 | `3452d3746770` | A | **禁带** | 运行日志，含 team_id 明文 72 处；日志类无信息价值增量 |
| `intelligence/collector-full-capture-plan.md` | 46974 | `7d87a37232b0` | A | **禁带** | 含凭据文件名引用 + 主机名 + team_id 明文 + 别名 + 密码关键词；是**采集方案设计文档**，与本项目主线训练无关，且是凭据事故高发区 |
| `intelligence/collector_ab3f71d94118_availability.md` | 10520 | `b64af3dd5fc8` | A | **禁带** | 含公网 IP + 凭据文件名 + 主机名 |
| `intelligence/__pycache__/` | — | — | — | **禁带** | 编译缓存 |

**结论**：intelligence 带 **4 个**（README / HOWTO / scraper.py / —），禁 **5 个**（jsonl / winrate.md / scraper.log / collector-full-capture-plan / collector_ab3f71d94118_availability / __pycache__）。即 8 个真文件里带 3、禁 5。

### 1.5 `ACCOUNT-<acct-<ID>>.md` —— **只带脱敏规则，不带账号 id / 凭据**

- 现文件 9170 B，sha12 `8d0d1a0ff0d4`，判定 **A**：含账号 team_id 明文（该文件正文表格里逐行列出两个账号的 team_id 与 team_code）+ 账号别名 17+21 处 + 密码关键词。
- 原文件本身**声明「登记处，不含任何凭据」**——但它含的是**账号身份标识**（team_id / team_code / 账号别名），public 仓里同样属于不可公开项。

**脱敏版结构建议**（新文件 `ACCOUNT-USAGE-RULES.md`）：

| 段 | 原内容 | 脱敏后 |
|---|---|---|
| 抬头 | 「登记处，不含任何凭据」 | 「共享账号使用登记处（脱敏版）：只含**使用纪律**，不含任何账号标识或凭据」 |
| §账号清单表 | 账号名 / username / **team_id** / **team_code** / 归属 / 用途 / SOTA 恢复源 | **整表删除**。只留一行说明：「本项目使用若干个共享线上账号，其标识与凭据由私有登记表管理，不随公开仓库分发」 |
| §使用登记表 | 逐次登记行（含账号别名、SOTA sha、rating 数值、时间戳、执行者） | **模板化**：保留表头与列定义 + 1 行示例（值全用占位符 `<账号A>` / `<sha12>` / `<N>` / `<日期>`）。历史登记行**不带** |
| §实测记录块 | 具体账号的 rating/games 数值与 sha 序列 | 删除（是账号指纹） |
| §规则（五条） | 五条硬规矩 | **全部保留**——这是本文件真正的可公开资产 |
| §归属方优先权 | 「acct-A 归 yolo 线，acct-B 归 yolo2 线」 | 改写为「每个共享账号有指定归属方；其它使用方须先取得归属方同意并登记」 |
| §待澄清（A/B 两种说法） | 含账号别名的两套冲突说法 | 删除整段（是账号级问题，不是通用规则） |
| §变更记录 | 逐条含账号别名的销账流水 | **整段删除**或只留「规则变更历史」 |
| 新增 §（建议） | — | 「凭据不复制 / 不打印 / 不进文档正文 / 不进 git」四条，与 §4 `.gitignore` 呼应 |

**结论**：ACCOUNT-<acct-<ID>>.md **不带原文件**；只以**脱敏规则版**（约 40–60 行）进入新项目。

### 1.6 shared 其余文件（任务书未点名，需给结论）

| 路径 | 大小 | sha12 | 判定 | 带否 | 理由 |
|---|---|---|---|---|---|
| `README.md` | 2383 | `e69d21ba3a7a` | B | 带（改写） | shared 区说明；内部路径 + 账号别名命中；改写后作为新仓「资料来源说明」 |
| `MEETING-2026-12-21.md` | 3412 | `ad010f4918a9` | **C** | **带** | 干净 |
| `SKILL-RESEARCH.md` | 6548 | `3fb4e0335037` | A | **禁带** | 含本机用户目录绝对路径 + 用户主目录绝对路径（Hermes home 占位路径）。本机路径在 public 仓无意义且是信息泄露面 |
| `COMPUTE-RESOURCES.md` | 3261 | `b4a7d8c544d1` | A | **禁带** | 文件名本身含密码占位标记；正文含服务器主机名 + 学号字段 + 内部路径 + 账号别名。是**计算资源/服务器凭据说明**，public 仓绝不能带（也解释了它为何被叫「COMPUTE-密码」类命名） |
| `issues/`（29 个文件） | — | — | A×17 / B×9 / C×2 | **大部分不带** | shared 的 issues 是**跨项目协作议题**（I-00x 采集/融合/蒸馏系列、账号收敛系列、BL-07）。单项目后：① 涉及凭据/主机名/账号 id 的 17 个禁带；② 纯议题讨论的 9 个可留作历史但价值低、且都带别名/路径，建议**不带**；③ 干净的仅 `issues/README.md`、`issues/BL-07-research-task.md` 可带 |

**shared 小结**：带 **~14 个**（research 6 + COLLAB 1 + REGISTRY 1 + intelligence 3 + ACCOUNT 脱敏版 1 + README 1 + MEETING 1 + issues 2 - 重叠计 1），禁 **~36 个**（31 个 A 档 + 5 个纯历史 issues + __pycache__）。

---

## 2. server 带什么（`tank-game-server/`，9 个文件）

| # | 路径 | 大小 | sha12 | 用途 | 判定 | 是否带 | 处理建议 |
|---|---|---|---|---|---|---|---|
| 1 | `PROTOCOL.md` | 4498 | `ed7ea556f006` | 服务器 agent 派活协议：inbox/outbox 通道语义、任务卡与交付卡格式、硬约束七条 | **A** | **带（重写）** | 服务器主机名 2 处 + 账号别名 3 处 + 密码关键词 1 处。主机名替 `<server-host>`、端口替 `<port>`、账号别名去标识、删「同步方式」段里的主机名/账号写法。**协议本体（卡格式、判据不许事后改、数字带出处、凭据不打印不进文档不进 git）是可公开的高价值资产** |
| 2 | `server_dispatch.py` | 5979 | `e2c90413c930` | 派活一键脚本：同步任务卡+依赖 → 触发 → 取回交付卡 | **A** | **带（重写，禁止原样）** | 见 §2.1 专节 |
| 3 | `ladder_full.py` | 8352 | `8ca6582d4394` | 本地天梯全量对打脚本（V10Ln2 用） | **A** | **带（重写）** | 命中「用户主目录绝对路径」——脚本内写死了服务器 home 下的路径前缀。改成读环境变量/相对路径即可带。**注意：与 `work/v11_eval_panel/scripts/ladder_full.py` 同 sha12，是同一份文件的两个副本** |
| 4 | `run_inbox.sh` | 1610 | `cd6ebb8a2199` | 服务器端触发器：扫 inbox 有新卡就交给 agent 跑 | **C** | **带** | 干净（无命中）。含一个服务器端 Hermes profile 路径（`$HOME/...`，是变量不是明文，不构成泄露） |
| 5 | `manifest_local.tsv` | 27171 | `650d4eb64ac2` | 360 行本地模型清单：模型名 → 本机路径 | **B** | **带（重写）** | 无凭据，但 360 行全是 `<本机盘符>:/fs/tmp/...` 类本机绝对路径。建议：新仓放 `manifest.tsv` 只留 **模型名 + sha12** 两列，去掉路径列；路径列属本地运行态信息 |
| 6 | `inbox/2026-12-22-V10Ln2-001-天梯试跑.md` | 4782 | `375d387d1e3a` | 天梯试跑任务卡 | **A** | **带（重写）** | 主机名 + 内部路径 + 账号别名。主机名/路径去标识后，作为**任务卡格式范例**带（与 PROTOCOL 的模板呼应） |
| 7 | `inbox/2026-12-22-V10Ln2-002-修正口径重跑.md` | 5386 | `74839e19d1b2` | 修正口径重跑任务卡 | **B** | 带（去标识） | 仅账号别名；**这份是「判据口径修正」的好范例**（口径改了什么、为什么），公开价值在「方法论」不在账号 |
| 8 | `inbox/2026-12-22-V10Ln2-003-全量天梯.md` | 6950 | `3f823a3e43d1` | 全量天梯任务卡 | **B** | 带（去标识） | 仅账号别名；作为完整任务卡范例 |
| 9 | `issues/V10Ln2-003-full-ladder-task.md` | 7150 | `8171cc30eace` | 全量天梯 issue 定义 | **A** | 带（重写） | 主机名 + 内部路径 + 账号别名；同 6 处置 |

### 2.1 `server_dispatch.py` —— 绝不能原样进 public

**实测命中类型（不打印内容）**：

| 命中类型 | 位置说明 |
|---|---|
| 凭据字面量赋值 | 2 处（形如 `pass` / `password` 键后直接跟**硬编码字面量**，非环境变量、非占位符） |
| 凭据文件名引用 | 1 处（指向凭据源文件的路径构造） |
| 服务器主机名 | 1 处（模块级常量 `HOST`） |
| SSH 连接参数硬编码 | 命中（模块级 `HOST` / `PORT` / `USER` / `PASS` 一组常量） |
| 用户主目录绝对路径 | 1 处（服务器侧 root 常量） |
| 内部工作区绝对路径 | 多处（`PATH_MAP` 里 5 条本机→服务器路径映射常量） |

**处理建议（按优先级）**：

1. **首选：不做代码脱敏，直接不进 public**。该脚本的用途是**连内网教学服务器**，公开它的连接方式本身就把攻击面公开了。建议：
   - 新仓保留 `PROTOCOL.md`（协议格式，无凭据可公开化）；
   - 新仓保留 `run_inbox.sh`（服务器侧触发器，干净）；
   - 派活脚本留**在私有仓**，public 仓只放一份 `docs/SERVER-DISPATCH.md` 说明**协议与流程**（怎么写卡、怎么取回、判据纪律），不贴实现。
2. **若坚持要带代码**：必须同时满足
   - `HOST` / `PORT` / `USER` / `PASS` 全部改为 `os.environ[...]` 读取，**且仓库里提供 `.env.example`（只有键名、无值）**；
   - 硬编码口令整段删除，改为从私有凭据源读（该源本身不入库）；
   - `PATH_MAP` 里的本机绝对路径改为**相对项目根**的相对路径或环境变量；
   - 改完后**必须重跑本卡的扫描器**确认该文件降到 C 档或 B 档（只含「内部工作区路径」也算 B）。
3. **绝不可做的事**：把真实字面量替换成「看起来像占位符但仍是真实值」的字符串（形如 `PASS` 赋一个**原值**改成赋一个**打码值**），因为长度/形态仍可被交叉比对还原；必须真的换成环境变量读取。
4. **连带影响**：`work/v11_eval_panel/scripts/pull_models.py` 与 `work/v11_eval_panel/scripts/ssh_run.py` 是**同类问题的另两份副本**（均命中凭据字面量 + 主机名 / 凭据字面量），必须**一起排除或一起重写**，不能只处理 `server_dispatch.py` 而漏掉这两份。

**server 小结**：带 **8 个**（PROTOCOL、ladder_full、run_inbox.sh、manifest_local、3 张 inbox 卡、1 张 issue），其中 5 个需重写、2 个需去标识、1 个零改写；`server_dispatch.py` **建议不带**（协议有、脚本不留）。若按「带实现」的方案则为 9 个。

---

## 3. public 脱敏审计（最重要）

### 3.1 扫描口径

- **扫描面**：shared 50 + server 9 + tank-game 9479（候选集按清单A/B 口径）= 9538 个文件。
- **判定器**（两档 + 关键词）：
  - A 档（值级）11 类：凭据字面量 / PEM 私钥块 / 凭据文件名 / 私钥文件名 / 账号 team_id 明文 / 服务器主机名 / 公网 IP 字面量 / 用户主目录绝对路径 / 本机用户目录路径 / URL 内嵌账号密码 / SSH 连接参数硬编码。
  - B 档（标识级）4 类：内部工作区绝对路径 / 账号别名 acct-N / 实体别名「教师集群」 / 学号字段。
- **输出纪律**：命中只报「文件路径 + 命中类型名」，**不打印匹配行内容、不打印匹配值长度以外的信息**。
- **已实测纠正的两处口径偏差**（记录在案，避免后续卡复用错口径）：
  1. 任务书给的 `team-[0-9a-f]{12}` 模式**在本仓不存在**——真实 team_id 是 **10 位 hex**（`team-` + 10 hex）。已放宽为 `team-[0-9a-f]{6,16}`。
  2. 首轮扫描把「关键词出现」误算成「值存在」，导致 3 处假阳（`config.py` 的 `token` 是空值/函数调用、`monitor/dashboard.py` 的命中是配置行）。已改为**值级正则**（赋值后必须有 ≥3 字符非空白值）才判 A 档。

### 3.2 禁入清单（A 档，127 个）—— 只列路径 + 命中类型

#### 3.2.1 tank-game（91 个）

**顶层文档（12 个）**

| 路径 | 命中类型 |
|---|---|
| `CONVENTIONS.md` | 服务器主机名 / 公网 IP / 凭据文件名 / 账号 team_id 明文 / 用户主目录绝对路径 / 本机用户目录路径 |
| `DEVLOG.md` | 服务器主机名 / 公网 IP / 账号 team_id 明文 / 用户主目录绝对路径 / 本机用户目录路径 |
| `HYPOTHESES.md` | 账号 team_id 明文 |
| `PLAN.md` | 服务器主机名 |
| `RESEARCH.md` | 服务器主机名 / 公网 IP |
| `SCOREBOARD.md` | 凭据文件名 / 服务器主机名 / 账号 team_id 明文 |
| `STATUS.md` | 账号 team_id 明文 |
| `TASK-collector.md` | 服务器主机名 |
| `TASK-collector-filter.md` | 服务器主机名 / 账号 team_id 明文 |
| `sessions.md` | 服务器主机名 / 公网 IP |
| `timeline.md` | 服务器主机名 |
| `一些说明.md` | 服务器主机名 |

**配置（1 个）**：`.pms.yml` —— 服务器主机名 / 公网 IP

**facts/（2 个）**：`facts/克制环结构.md`、`facts/与Ln4对账.md` —— 账号 team_id 明文

**issues/（5 个）**：`issues/V10Ln4-closeout-task.md`、`issues/V10Ln4-online-verify-task.md`、`issues/V10Ln4-topup-task.md` —— 凭据文件名 / 服务器主机名 / 账号 team_id 明文；`issues/V13-manifest-A-task.md` —— 凭据文件名；`issues/V13-manifest-C-task.md` —— 凭据文件名 / 服务器主机名 / 公网 IP / 本机用户目录路径

**reports/（62 个）** —— 命中类型分布：
- 仅「账号 team_id 明文」（18 个）：`2026-12-17-H7H8-模型间对打.md`、`2026-12-17-M2-基模饱和.md`、`2026-12-17-πBC线上验真-raw.jsonl`、`2026-12-18-acct-B-sniper陪练接近局BC.md`、`2026-12-18-acct-B主动刷数据蒸馏对手BC.md`、`2026-12-18-L1-数据增密BC重训.md`、`2026-12-18-L6-练习赛验真-raw.jsonl`、`2026-12-18-L7-tm_u200-同分段验真-raw.jsonl`、`2026-12-18-L7-tm_u200-教师L0验真-raw.jsonl`、`2026-12-18-batch-queue执行器.md`、`2026-12-18-πBC-v3线上验真-raw.jsonl`、`2026-12-18-同分段L0基线-raw.jsonl`、`2026-12-18-四候选模型教师L0验真-raw.jsonl`、`2026-12-18-教师集群L0基线-raw.jsonl`、`2026-12-18-样本外确认-raw.jsonl`、`2026-12-19-V9Ln1-3-lv0真教师验真-raw.jsonl`、`2026-12-20-V9Ln1-4-lv0真教师验真-raw.jsonl`、`2026-12-21-ab3f蒸馏L0验真-raw.jsonl`
- 仅「服务器主机名」（6 个）：`2026-12-17-实战持续变强调研.md`、`2026-12-18-L3三点收口.md`、`2026-12-18-换底子B-只去KL锚.md`、`2026-12-18-换底子C-只解冻.md`、`2026-12-18-顶尖架构与融合训练调研.md`、`2026-12-19-V8L1-1-组合卡.md`
- 主机名 + 账号 team_id 明文（26 个）：`2026-12-17-BC拴绳方案.md`、`2026-12-17-πBC线上验真.md`、`2026-12-18-L4规则策略线上验真.md`、`2026-12-18-L7-tm_u200-教师L0验真.md`、`2026-12-18-L7加预算重训.md`、`2026-12-18-πBC-v3线上验真.md`、`2026-12-18-同分段L0基线.md`、`2026-12-18-四候选模型教师L0验真.md`、`2026-12-18-四胜机制前瞻验证.md`、`2026-12-18-酱味大鸡10场验真.md`、`2026-12-18-酱味大鸡短板诊断.md`、`2026-12-18-教师集群L0基线.md`、`2026-12-18-教师集群对局复盘诊断.md`、`2026-12-18-样本外确认50场.md`、`2026-12-18-融合模型PPO阶段线上验真.md`、`2026-12-21-V10Ln2-试跑.md`、`2026-12-22-V12Ln1-1-顶层陪练蒸馏.md`、`reports/V10Ln5-线上克制环.md`、`2026-12-19-V8L2-4-KOTH目标优先级.md`、`2026-12-19-V8L3-3-蒸馏加KOTH.md`、`2026-12-19-V8L3-4-战术碎片不加蒸馏.md`、`2026-12-19-V9Ln1-2-混合源蒸馏.md`
- 凭据文件名（4 个）：`2026-12-18-换底子D-纯PPO从头.md`、`2026-12-19-V8L1-3-L0验真.md`、`2026-12-19-V9Ln1-3-lv0真教师验真.md`、`2026-12-20-V9Ln1-4-lv0真教师验真.md`
- 凭据文件名 + 账号 team_id 明文（7 个）：`2026-12-19-V8L1-3-数据蒸馏合流卡.md`、`2026-12-21-ab3f新教师50场.md`、`2026-12-21-ab3f蒸馏L0验真.md`、`2026-12-21-ab3f蒸馏L0验真100场.md`、`2026-12-22-V10Ln4-线上验真.md`、`2026-12-22-V10Ln4-补样本裁决.md`
- 账号 team_id 明文 + 公网 IP（1 个）：`2026-12-18-batch-queue暂停与插队.md`
- 用户主目录绝对路径（1 个）：`2026-12-21-V10Ln2-raw/run_logs_main.log`
- 用户主目录绝对路径 + 本机用户目录路径（1 个）：`2026-12-22-V11Ln8-3-跨seed环稳健性.md`

**work/（8 个）**

| 路径 | 命中类型 |
|---|---|
| `work/v11_eval_panel/frozen_set.json` | 服务器主机名 / 用户主目录绝对路径 / 账号 team_id 明文 |
| `work/v11_eval_panel/pulled_models.json` | 用户主目录绝对路径 |
| `work/v11_eval_panel/scripts/ladder_full.py` | 用户主目录绝对路径 |
| `work/v11_eval_panel/scripts/pull_models.py` | **凭据字面量** / 凭据文件名 / 服务器主机名 |
| `work/v11_eval_panel/scripts/ssh_run.py` | **凭据字面量** |
| `work/v12_opponent_distill/funnel_report.json` | 账号 team_id 明文 |
| `work/v12_opponent_distill/registry.json` | 账号 team_id 明文 |
| `work/v12_opponent_distill/scripts/generate_registry.py` | 账号 team_id 明文 |

#### 3.2.2 shared（31 个）

| 路径 | 命中类型 |
|---|---|
| `ACCOUNT-<acct-<ID>>.md` | 账号 team_id 明文 |
| `COMPUTE-RESOURCES.md` | 服务器主机名 |
| `REGISTRY.md` | 服务器主机名 / 账号 team_id 明文 |
| `SKILL-RESEARCH.md` | 本机用户目录路径 / 用户主目录绝对路径 |
| `intelligence/HOWTO-fetch-replays.md` | 服务器主机名 |
| `intelligence/collector-full-capture-plan.md` | 凭据文件名 / 服务器主机名 / 账号 team_id 明文 |
| `intelligence/collector_ab3f71d94118_availability.md` | 公网 IP / 凭据文件名 / 服务器主机名 |
| `intelligence/scraper.log` | 账号 team_id 明文 |
| `intelligence/teacher_match_scraper.py` | 服务器主机名 |
| `intelligence/teacher_matches.jsonl` | 账号 team_id 明文 |
| `intelligence/teacher_model_winrate.md` | 服务器主机名 / 账号 team_id 明文 |
| `issues/I-004-round2-target-feasibility.md` | 服务器主机名 / 账号 team_id 明文 |
| `issues/I-005-ab3f-L0-100-task.md` | 凭据文件名 |
| `issues/I-005-ab3f-L0-task.md` | 凭据文件名 |
| `issues/I-005-distill-ab3f-task.md` | 公网 IP / 凭据文件名 / 服务器主机名 |
| `issues/I-005-fusion-contradiction-task.md` | 本机用户目录路径 / 用户主目录绝对路径 |
| `issues/I-005-round3-fusion-and-distillation.md` | 服务器主机名 |
| `issues/I-005-scraper-task.md` | 服务器主机名 |
| `issues/I-007-acct-B-role-clarification.md` | 账号 team_id 明文 |
| `issues/V10Ln1-scope-expansion-task.md` | 凭据文件名 / 服务器主机名 |
| `issues/V10Ln2-ladder-trial-task.md` | 凭据文件名 / 服务器主机名 |
| `issues/V10Ln3-bimodality-mechanism-task.md` | 服务器主机名 |
| `issues/V10Ln4A-win-games-distill-task.md` | 服务器主机名 |
| `issues/V10Ln4B-model-distill-task.md` | 服务器主机名 |
| `issues/ab3f-vs-new-teacher-50task.md` | 凭据文件名 / 服务器主机名 |
| `issues/account-acct-A-convergence-task.md` | 凭据文件名 / 服务器主机名 |
| `issues/account-acct-<ID>-convergence-task.md` | 凭据文件名 / 服务器主机名 |
| `issues/check-collector-ab3f-task.md` | 公网 IP |
| `issues/collector-full-capture-research.md` | 凭据文件名 / 服务器主机名 |
| `issues/full-collector-mirror-task.md` | 凭据文件名 / 服务器主机名 |
| `issues/map-bimodality-analysis-task.md` | 服务器主机名 |

#### 3.2.3 server（5 个）

| 路径 | 命中类型 |
|---|---|
| `PROTOCOL.md` | 服务器主机名 |
| `inbox/2026-12-22-V10Ln2-001-天梯试跑.md` | 服务器主机名 |
| `issues/V10Ln2-003-full-ladder-task.md` | 服务器主机名 |
| `ladder_full.py` | 用户主目录绝对路径 |
| `server_dispatch.py` | **凭据字面量** / 凭据文件名 / 服务器主机名 / 用户主目录绝对路径 |

### 3.3 干净清单（C 档，9309 个）—— 可直接进 public

#### 3.3.1 tank-game 非 work 目录（58 个，全部列出）

**顶层（4 个）**：`GAME-RULES.md`、`HYPOTHESIS-TREE-USAGE.md`、`战时情报.md`、`TASK-bc-tether-plan.md`
**atoms/（17 个）**：`BC拴绳.md`、`Bellman方程与自举.md`、`GAE与搜索的区别.md`、`P与gamma-序贯决策的两个特殊分量.md`、`TankGo-V2游戏规则.md`、`交叉熵损失-logp.md`、`动作坍缩.md`、`对手驱动的弱点暴露.md`、`主动探索-改写概率分布.md`、`残差头.md`、`残差连接.md`、`约束起点与约束轨迹.md`、`折扣因子与远期奖励.md`、`重要性采样比率-从旧数据估新期望.md`、`训练对手池与标尺对手池.md`
**docs/（3 个）**：`discount_factor.svg`、`neg_log_p_plot.svg`、`tankgo-ref/tankgo.md`
**facts/（3 个）**：`三层强度-抗剥削.md`、`三层强度-长期存活.md`、`跨seed环稳健性.md`
**issues/（1 个）**：`V10Ln2-stage2c-weighted-graph-task.md`
**reports/（17 个）**：`2026-12-17-L2-4阶段课程学习实测.md`、`2026-12-17-L4-rule-based-implementation.md`、`2026-12-17-M2c-本地对照.md`、`2026-12-17-V1a-三轮失败.md`、`2026-12-17-三线决策报告.md`、`2026-12-17-行为诊断更正.md`、`2026-12-18-L2-课程单变量重测.md`、`2026-12-18-L5-新架构探针.md`、`2026-12-18-L7-老师训练方法复现.md`、`2026-12-18-完整对手池标准训练.md`、`2026-12-18-忠实教师代理.md`、`2026-12-18-换底子去冻结.md`、`2026-12-19-V8L1-4-借墙断视线.md`、`2026-12-21-V10Ln2-raw/*`（12 个 jsonl/json/log：cost_model.json、distinct_maps/ 7 个、ladder_estimate.json、mirrored_bo2/ 7 个、protocol_comparison.json、resource_sampler.log）、`2026-12-22-V11L8-2-三层强度.md`、`克制图/Ln2_克制图_离线.html`、`克制图/Ln5_克制图_离线.html`、`克制图/README.md`

#### 3.3.2 tank-game work/（9243 个）

- `work/v11_seed_robust/` —— **9083 个干净**（`ring65/` 8312、`top20_faithful/` 382、`seed1/` 188、`seed2/` 189 + 顶层分析脚本/JSON 12 个）。**是全部候选中最大的干净块**。
- `work/v11_eval_panel/` —— 140 个干净（`baseline_run/` 111、`historical_run/` 21、`external_proxy_run/` 5、`scripts/` 3、`reports/2026-12-22-V11Ln8-1-评测面板基线.md` 1）
- `work/v11_three_tiers/` —— 6 个干净（`tiers.json`、`exploitability.json`、`longterm.json`、`compute.py`、`compute_stdout.txt`、`SHA256SUMS.txt`）
- `work/v12_opponent_distill/` —— 14 个干净（`meta/` 9 个 export_audit/gate_report JSON、`scripts/` 5 个：availability_server.py、export_bc_targets.py、gate_targets.py、pull_replays.py、run_availability.py）

#### 3.3.3 shared（7 个）

`research/01-academic-methods.md`、`research/02-oss-practices.md`、`research/03-diagnosis-frameworks.md`、`research/05-克制环综合与下一步方向.md`、`MEETING-2026-12-21.md`、`issues/README.md`、`issues/BL-07-research-task.md`

#### 3.3.4 server（1 个）

`run_inbox.sh`

### 3.4 B 档（102 个）—— 可带但须去标识/改写

不属于「禁入」，但 public 仓不宜原样。命中类型分布：

| 命中类型 | 数量 | 处理建议 |
|---|---|---|
| 内部工作区绝对路径 | 约 45 | 改成相对路径或 `<project-root>` 占位 |
| 账号别名 acct-N | 约 75 | 改成 `<共享账号A>` / `<共享账号B>` 或泛称「共享账号」 |
| 实体别名「教师集群」 | 约 25 | 改成「教师对手集群」等中性表述 |
| 学号字段 | 约 5 | 删字段或改占位 |

B 档完整名单见 §3.2 表格中的「命中类型」列（凡未列 A 档命中的 shared/server/issues/reports 条目均属 B 档）。**B 档要点**：B 档文件数量大（87/102 集中在 tank-game 的 reports/ 与 work/v11_seed_robust 的 18 个 jsonl），其中 `work/v11_seed_robust/ring65/seed1/all.jsonl`（634 KB）、`ring65/seed2/all.jsonl`（634 KB）、`seed1/all.jsonl`（57 KB）、`seed2/all.jsonl`（57 KB）四个聚合文件含账号别名最多——**建议对这 4 个聚合 jsonl 做一次性别名替换后带**，其余零散命中就地改。

### 3.5 文件名级命中（额外 4 个）

扫描发现**文件名本身**带账号别名（内容即使干净，文件名也是泄露面）：

| 路径 | 命中 |
|---|---|
| `shared/issues/I-007-acct-B-role-clarification.md` | 文件名含账号别名 |
| `shared/issues/account-acct-A-convergence-task.md` | 文件名含账号别名 |
| `tank-game/reports/2026-12-18-acct-B-sniper陪练接近局BC.md` | 文件名含账号别名 |
| `tank-game/reports/2026-12-18-acct-B主动刷数据蒸馏对手BC.md` | 文件名含账号别名 |

处理：这 4 个文件**改名**为去标识名（如 `2026-12-18-shared-account-sniper陪练接近局BC.md`）或在 public 仓中**只保留内容、不保留原名**（若原名被正文引用，需同步改引用）。前两个本就在 A 档禁入（连带禁）；后两个也在 A 档。

**另注**：`tank-game/` 根目录下有 1 个**以占位标记形式命名的顶层文件**（sha12 `a927257628a8`，11417 B），命中服务器主机名 / 本机用户目录路径 / 账号 team_id 明文——已在 A 档禁入清单的顶层文档段内。**该文件名本身也含敏感占位标记（原文是一个以密码类占位标记命名的 md 文件），public 仓里文件名即泄露面，必须改名或整文件排除。**

---

## 4. 新项目根 `.gitignore` 建议（26 条）

```gitignore
# ---- 凭据类（最高优先级，任何副本都不进版本库）----
.env
.env.*
!.env.example
*.secret.json
**/.secret.json
*.credential.json
*.credentials.json
*.secret
secrets/
credentials/
*.pem
*.key
*.p12
*.pfx
id_rsa*
*_rsa
*.keystore

# ---- 账号/团队标识登记表（含 team_id 等标识的文件）----
*ACCOUNT*.md
*account-*-convergence*.md
*<acct-N>-role-clarification*.md

# ---- 任务板 scratch（历史上写入过线上账号口令）----
kanban_*_scratch/
work/**/scratch/
scratch/
_scratch/

# ---- 本地运行态与大数据 ----
data/
*.log
logs/
*.jsonl.gz
replays/
*.tar.gz

# ---- Python 环境与缓存 ----
.venv/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.mypy_cache/
*.egg-info/
```

**说明**：
- `*.jsonl` **未列入全局忽略**：本仓有大量**需公开的**结果 jsonl（`work/v11_seed_robust/` 9083 个、`reports/2026-12-21-V10Ln2-raw/` 14 个）。若用 `*.jsonl` 会把干净资产一起误杀。改为只忽略 `*.jsonl.gz`。
- `*.onnx` **未列入全局忽略**：同上——冻结集模型与陪练对手是本仓核心资产，需公开。用 `!` 例外或按目录精确放行更安全。
- `ACCOUNT*.md` 这条会把 §1.5 建议的脱敏版 `ACCOUNT-USAGE-RULES.md` 也忽略掉。**落地时用白名单放行**：`!ACCOUNT-USAGE-RULES.md`；或改名为 `SHARED-ACCOUNT-USAGE-RULES.md` 且不匹配 `*ACCOUNT*.md` 前缀模式。**推荐后者**（避免通配与白名单打架）。
- 建议同时加 `docs/` 下的路径占位说明文件，明确「本仓所有服务器地址/账号标识以 `<...>` 占位」。

---

## 5. 执行摘要（给下一卡）

| 动作 | 结论 |
|---|---|
| **绝对不能进 public 的文件（server）** | `server_dispatch.py`（硬编码凭据 + 主机名 + 用户名 + 端口 + 本机路径映射）；连带 `work/v11_eval_panel/scripts/pull_models.py`、`work/v11_eval_panel/scripts/ssh_run.py` |
| **绝对不能进 public 的文件（shared）** | `COMPUTE-RESOURCES.md`（文件名即含密码占位标记 + 主机名 + 学号）、`SKILL-RESEARCH.md`（本机用户目录路径）、`intelligence/teacher_matches.jsonl`、`intelligence/teacher_model_winrate.md`、`intelligence/scraper.log`、`intelligence/collector-*.md` |
| **只能脱敏后进的（shared）** | `ACCOUNT-<acct-<ID>>.md` → 只留五条使用规则 + 登记表模板；`REGISTRY.md` → 重写指针为相对路径，保留 sha12 |
| **零改写可进的（shared）** | `research/01,02,03,05` + `research/00`（仅别名）+ `MEETING-2026-12-21.md` + `issues/README.md` + `issues/BL-07-research-task.md` |
| **最大的干净资产块** | `work/v11_seed_robust/` 9083 个干净文件；`work/v11_eval_panel/baseline_run`+`historical_run` 132 个；`atoms/` 15 个；`facts/` 3 个 |
| **需要一次性批量去标识的** | `work/v11_seed_robust/` 的 4 个聚合 `all.jsonl`（合计 ~1.38 MB，账号别名最密集） |
| **口径纠错（后续卡复用）** | team_id 真实长度是 10 hex 不是 12；关键词 ≠ 值，必须值级正则判 A 档 |

---

## 6. 异常与偏离

1. **任务书给的 `team-[0-9a-f]{12}` 模式无命中** —— 实测本仓 team_id 为 `team-` + **10 位 hex**。已放宽为 `{6,16}` 并重新扫出 91+ 个 team_id 命中文件。若沿用任务书原模式，会**漏掉全部账号 id**（本卡最严重的一类）。**建议同步修正清单A/B 的扫描口径。**
2. **首轮扫描有 3 类假阳**：`token`/`password` 关键词命中但值实为空值、函数调用、配置项名。已改为「赋值后须有 ≥3 字符非空白字面量」才判 A 档。此口径下 `config.py`（token 为空/调用）不再误判。
3. **`ladder_full.py` 在 server 与 work/ 下各有一份，sha12 完全相同**（`8ca6582d4394`）——是同一文件的两处副本。**两份必须同步处理**（否则改了一份漏一份）。
4. **`server_dispatch.py` / `pull_models.py` / `ssh_run.py` 是三份同类问题的副本**（各自含硬编码凭据 + 主机名）。清单A 若只处理了 `server_dispatch.py` 一份，会留下两处漏网。
5. **shared 下有 3 个嵌套的兄弟项目克隆**（`tank-game/`、`tank-game-yolo/`、`tank-game-yolo2/`，各带 `.git`），共 8 MB。本卡**完全排除**（不在 shared→新项目的迁移面内）。注意 `tank-game-shared/tank-game/README.md` 命中账号别名——若有人误把 shared 当作"一个目录整体拷贝"，会把这三坨克隆一起搬走。
6. **shared 下的 `intelligence/__pycache__/`** 是编译缓存，已排除。
7. **本卡的扫描面依赖清单A/B 的候选口径**（顶层 md + facts/reports/issues/atoms/docs/PLANS + V11/V12 work 产物）。清单A/B 若最终候选集更宽（如纳入 `outputs/`、`monitor/`、`train/`、`data/`、`PLANS/`），**需重跑本卡的扫描器**——本卡已实测：`monitor/dashboard.py`、`.pms.yml`、`monitor/tasks.json`、`monitor/dashboard.log` 均含服务器主机名/公网 IP，属 A 档。
8. **`work/` 下 9243 个干净文件中 9083 个是单场对局 jsonl**（`ring65/` 8312 个）。若 public 仓体积敏感，可只带聚合产物（`report_numbers.json`、`cross_seed_analysis.json`、`ring_membership.json`、`side_analysis.json`）+ 报告 md，**不必带全量单场 jsonl**——但这属于清单A 的取舍，不在本卡范围。
9. **本卡未执行任何搬移/删除/重命名**，唯一新增文件即本清单。
