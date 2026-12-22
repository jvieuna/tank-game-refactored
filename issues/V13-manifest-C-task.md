# V13-清单C · shared/server 迁移与 public 脱敏审计（只读）

- **任务号**：V13-清单C
- **执行者**：dev-coder-x
- **性质**：只读盘点，**不移动/不删除/不重命名任何文件**
- **目标**：① 列出 `tank-game-shared` / `tank-game-server` 需带进新项目的内容；② 对拟 public 的全集做脱敏审计

## 背景

新仓库要 **public**，让非本地 agent 能读去分析，通过 GitHub issues 回建议。因此**任何凭据、team_id、密码、服务器地址、内部路径都必须排除**。本卡只审计列清单，不执行搬移。

## 盘点范围

- `tank-game-shared/`
- `tank-game-server/`
- 以及清单 A/B 标出的"可选带"文件（脱敏审查）

## 任务

产出 `tank-game/migration/manifest-C-shared-and-privacy.md`：

### 1. shared 带什么
- `research/`（00-SYNTHESIS、01/02/03/04、05-克制环综合）——全部带，列路径+sha12
- `REGISTRY.md`——带，但需重写指针（旧路径→新路径或标注"历史资产在原目录"）
- `COLLABORATION-CONVENTIONS.md`——单项目后**大部分空转**；列出哪些条款仍适用（判据纪律/账号纪律/M7）哪些可删（五项目协作/issue 广播）
- `intelligence/`（教师对局情报、采集方案）——列哪些带哪些不带
- `ACCOUNT-714AB.md`——**只带脱敏规则，不带账号 id/team_id/凭据**；给出脱敏版结构建议

### 2. server 带什么
- `tank-game-server/` 9 个文件逐一列：路径/用途/是否带进新项目
- 注意 `server_dispatch.py` 里含硬编码凭据（已知），**绝不能原样进 public**，给出处理建议

### 3. public 脱敏审计（最重要）
对拟进新项目的**全部候选文件**扫描以下模式，**只列文件路径 + 命中类型，绝不输出匹配内容**：
- 密码/凭据：`password`、`passwd`、`secret`、`token`、`api_key`、`pem`、`.secret.json`
- 账号/team_id：`team-[0-9a-f]{12}`、`714a`、`714b`、`teacher-squad`、`{{SECRET_*}}`、`{{PASSWORD_*}}`
- 服务器/内网地址：`<SERVER>`、`<SERVER_IP>`、`<SERVER>`、IP 地址、学号
- 本机路径：`<HOME>/fs/home/`（含 80_Room_Jiya 等占位符）

输出两张表：
- **禁入清单**：命中上述模式的文件（必须排除或脱敏后重写）
- **干净清单**：可直接进 public 的文件

### 4. 新项目根 `.gitignore` 建议
列出必须忽略的 glob 模式（凭据类、.env、*.pem、scratch、data、.venv 等）。

## 硬约束

1. **只读**：不移动、不删除、不重命名任何文件。
2. **绝对不输出凭据值**——命中只报"文件 + 命中类型"，不打印匹配行内容。
3. 不打印 team_id 明文、密码明文、服务器地址明文（用类型名代替）。
4. 清单文件本身也必须干净（不因写清单而泄密）。

## 交接摘要

```
1. shared 带入: __ 个文件
2. server 带入: __ 个文件（含凭据处理建议）
3. 脱敏审计: 禁入 __ 个 / 干净 __ 个
4. .gitignore 建议条目数: __
5. 清单路径
6. 异常/偏离
```
