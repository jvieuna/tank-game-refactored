立即执行以下任务。不要问我要指令，不要说「请下任务书」。你已经有了完整的任务。

项目根目录：`tank-game`

# 任务：写一个线上对局数据采集器，挂到教学服务器长期跑

## 为什么做这个

我们的 RL 模型训练了 3 轮全部失败（见 `reports/2026-12-17-V1a-三轮失败.md`），
根因：**模型只学会打人（击杀 17 分），学不会抢点（对方 18 tick 占基地赢）**。

这是典型的**稀疏奖励问题**——从零学会「走到敌方基地并站住 3 tick」太难。

**解法：蒸馏**。线上天梯的对局里，高 rating 的队伍已经会抢点了。
把这些对局数据采下来，做行为克隆（模仿学习），绕过 RL 的稀疏奖励。

## 已查证的事实（别再查一遍）

- 服务器：`<SERVER>:20002`，用户 `s2025213066`，密码 `<CRED: 见 tank-game 凭据来源文件（不写进仓库）>`
  （ssh 经 20002 端口，不是 22）
- 线上 API：`http://<SERVER>:20150`
- 账号：`2025213066` / `<CRED: 见 tank-game 凭据来源文件（不写进仓库）>`（714 号，只读查数据，不传模型）
- **`/api/overview` 的 `recent_matches` 只有 20 条**，覆盖最近约 1 小时
- **`/api/matches?limit=100`** 返回最近 100 条（`/api/overview` 之外的更全）
- **`offset` / `page` / `before` 分页参数全部无效**——翻不到更早的数据
- 比赛速度约 **9 场/分钟**（11 分钟 100 场）
- `/api/matches/{id}/replay` 返回 `{match, frames}`
- 服务器上已有 `~/tankgo/`（训练代码）

## 设计

### 存放位置
服务器上 `~/tankgo/collector/`，新建目录。

### 采集脚本 `collector.py`

逻辑：
1. 登录 API（POST `/api/auth/login`，body `{"username": "...", "password": "..."}`）
2. 每 **2 分钟** 轮询一次 `/api/matches?limit=100`
3. 用 SQLite（`collector.db`）记录已抓过的 `match_id`，**去重**
4. 新对局写入 SQLite 表 `matches`（保留 match 的元数据 + match_stats）
5. **可选**：对高 rating 对局（双方 rating ≥ 1400）额外抓 `/api/matches/{id}/replay`，
   存到 `replays/{match_id}.json.gz`
6. 记录每轮采集的时间和条数，log 到 `collector.log`

### 表结构建议
```sql
CREATE TABLE IF NOT EXISTS matches (
  match_id TEXT PRIMARY KEY,
  mode TEXT,
  ranked INTEGER,
  status TEXT,
  home_name TEXT, away_name TEXT,
  home_team_id TEXT, away_team_id TEXT,
  home_score INTEGER, away_score INTEGER,
  started_at TEXT,
  match_stats TEXT,      -- JSON 原文
  fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS replays (
  match_id TEXT PRIMARY KEY,
  path TEXT,
  bytes INTEGER,
  fetched_at TEXT
);
```

### 运行方式（服务器不能常驻，所以要能自恢复）
- `nohup python3 collector.py > collector.log 2>&1 &`
- 服务器上如有 cron，加一条每 5 分钟检查进程在不在的重启守卫
- 用 `pidfile` 避免重复启动

### 运行时环境
服务器上 Python 可用（`python3`），标准库足够（`urllib` + `json` + `sqlite3` + `gzip`）。
**不要装新包。**

## 第 1 步：先把脚本写出来
写到本地 `D:/fs/tmp/collector.py` 反复改到能跑，再传到服务器。

**先在本地测一遍**：
```bash
cd /d/fs/tmp && python3 collector.py --once --db D:/fs/tmp/test_collector.db
```
（加 `--once` 参数 = 只跑一轮就退出，方便测试）

确认：能登录、能抓到对局、能写进 SQLite、重复跑不重复插。

**本地测试的 db 和 log 放 `D:/fs/tmp/`，别污染项目目录。**

## 第 2 步：传到服务器并挂上

用 scp/paramiko（可直接用 `scp -P 20002`，或者 python 的 paramiko）。
放 `~/tankgo/collector/`，然后：

```bash
cd ~/tankgo/collector && nohup python3 collector.py --interval 120 > collector.log 2>&1 &
```

**验证它活着**：30 秒后看 `collector.log` 有没有写成功，`collector.db` 有没有行数。

## 第 3 步：汇报

**只汇报这些数字和事实，不要贴长日志**：
1. 本地 --once 测试结果（抓了多少条、DB 有多少行）
2. 服务器上是否启动成功（pid、log 有没有报错）
3. 服务器上 DB 当前行数
4. 如果采集到高 rating 对局，replay 抓了几个

## 注意事项
- 采集脚本里 **不要硬编码密码**（用环境变量或命令行参数）
- **只读**，不要对线上做任何写操作（不传模型、不发对局）
- 服务器是共享的，别开太多并发
