# batch queue 执行器改造：priority 插队 + 暂停/续跑 — 工程报告

生成：2026-12-18。任务卡 `t_d88e7bbc`（纯工程卡：只改 executor，零刷量、不碰账号、不打线上对局）。
交付物：服务器 `~/tankgo/batch_queue/batch_executor.py`（原地生效，备份 `batch_executor.py.bak.pre-priority`）
+ `README.md` 同步更新（备份 `README.md.bak.pre-priority`）+ 本报告。
本地副本：`kanban_t_d88e7bbc_scratch/batch_executor.py`（sha `27f39a0d…6e94`，与服务器逐字节一致）、
`test_guard_local.py`（原 16 项护栏单测）、`test_priority_pause_local.py`（新增 20 项单测）、
`test_priority_pause_e2e.py`（mock API 端到端，36 项断言，输出 `e2e_out.txt`）。

## 1. 改了什么（仅 batch_executor.py，护栏零改动）

| 项 | 实现 |
|---|---|
| `priority` 字段 | batch JSON 可选 `priority`（int，默认 0，越大越先）。`validate_batch` 归一化：缺省→0；非 int（含 bool/字符串/float/None）→ `Rejected`（与其它字段同一拒收路径，零 API 调用）。`priority` 随 `save_batch_state` 落盘。 |
| 队列排序 | 新增 `pending_batches()`：`status == "pending"` 的批按 `(priority desc, 文件名)` 排序（同 priority 内仍是旧的文件名序 → 老批语义不变）。`--all` / `--resume` 用它选批，并打印选中顺序日志 `[queue] 待跑 pending 批（priority desc, 文件名序）: [...]`。 |
| 暂停标志 | `ROOT/PAUSE`（即 `~/tankgo/batch_queue/PAUSE`）。`--pause` 写标志（含时间戳），`--resume` 删标志；也可手工 `touch PAUSE`。 |
| 暂停检查点 | **只在「场边界」检查**，绝不打断 inflight 场：① `run_batch` 批起点：PAUSE 且无 inflight → 直接退出码 3（不登录、零 API 调用）；PAUSE 且有 inflight → 仅收尾该场（`finish_inflight`，轮询到终局归档、不重打），再在循环顶部停下；② 主循环每场开打前：PAUSE → 日志 + 退出码 3，status 保持 `pending`，`done_matches`/归档/replay 全部保留。 |
| `--all` 暂停期间 | 在 `load_creds()` 之前就返回 3（不登录、零 API 调用、不开新批）。队列循环中任一批返回 3 → 立即停止，后续批不开跑。 |
| `--resume` | 删 PAUSE 标志 + 按 `(priority desc, 文件名)` 续跑 pending 批；断点完全复用现有 `done_matches` + `_inflight` 机制（不重打、不重复归档、归档行数守卫照旧）。 |
| 退出码 | 新增 `3 = 被 PAUSE 标志暂停`（未开新场，可续跑）。0=done，2=rejected/aborted 不变。 |
| 护栏 | 封存号排除 / 账号白名单 / 对手白名单+review / ranked:false / rating 守卫 / 429 退避 / 连续 3 异常 abort / flock 进程锁 / 归档行数守卫 —— **一行未动**。collector 未动，已完成批归档结构未动。 |

### 命令用法（服务器 `~/tankgo/batch_queue/`）

```
python3 batch_executor.py --all              # 按 (priority desc, 文件名) 跑 pending 批
python3 batch_executor.py --batch <id>       # 只跑/续跑指定批（断点续跑）
python3 batch_executor.py --pause            # 写 PAUSE 标志（运行中执行器在「当前场完成后」退出 3）
python3 batch_executor.py --resume           # 删 PAUSE 标志 + 按 priority 序续跑 pending 批
python3 batch_executor.py --validate <file>  # 只校验（日志新增 priority= 字段）
```

### 插队用法
写一个 `priority: 10` 的新 batch JSON 放 `batches/`，再 `--all`：它排到所有 `priority: 0` 的 pending 批之前。
**不改已有批文件**（缺省即 0）。正在跑的 `--batch` 进程不受影响，插队只在批边界生效。

## 2. 验收判据结果（四条全 PASS；测试全程 mock API，零真实对局）

> 测试方式：在服务器**独立测试目录** `~/tankgo/batch_queue_t_d88e7bbc_e2e/` 运行，
> 每个用例自带临时工作目录，executor 副本的 `BASE` 常量改写为 `http://127.0.0.1:<port>`，
> 由进程内 mock（login/me/teams/matches/replay）应答 → **零真实 API 请求、零线上对局、不碰任何账号**。
> 生产目录 `~/tankgo/batch_queue/` 未写 PAUSE、未跑 --all/--resume/--batch，只做了备份+覆盖+`--validate`（只读）。

### ① priority 排序 — PASS（8/8 断言）

3 个 pending 测试批（对手 = 同分段 AAA `team-e66594205d`，`our_model: current`）：`t_aaa_p0`(0) / `t_mmm_p10`(10) / `t_zzz_p0`(0)，各 2 场。

```
[queue] 待跑 pending 批（priority desc, 文件名序）: ['t_mmm_p10', 't_aaa_p0', 't_zzz_p0']
===== batch t_mmm_p10 ===== → m_mock000001, m_mock000002   ← 第一轮选中 priority=10
===== batch t_aaa_p0  ===== → m_mock000003, m_mock000004   ← 同 priority=0 按文件名序
===== batch t_zzz_p0  ===== → m_mock000005, m_mock000006
```
- 执行顺序 `['t_mmm_p10','t_aaa_p0','t_zzz_p0']`；p10 批拿到最早两场 match_id；三批 status=done、各 2 行 index、ranked=false/practice；落盘 priority = 10/0/0。
- 单测另覆盖：缺省 priority→0、负值合法、非 int（`"10"`/`1.5`/`True`/`False`/`None`/`[1]`）→ Rejected；队列文件里非法 priority 不崩溃（按 0 排序并 WARN，执行时拒收）；done/aborted/rejected 批不入选。

### ② 暂停 — PASS（startup 暂停 9/9 + 场中暂停 9/9 + inflight 杀进程恢复 10/10）

**(a) 启动前已有 PAUSE 标志**：`--pause` 写标志 → `--all` 返回 **rc=3**，日志 `[pause] PAUSE 标志存在 → 不开新批（--resume 解除并续跑）`，**mock 收到 0 个请求**、无 index、两批仍 pending；`--batch t_a` 同样 rc=3、0 请求。→ `--resume` 删标志并跑完两批（3 场，done）。

**(b) 场中暂停（当前场跑完即退）**：批 `t_pz`(n=4) 跑起来，第 1 场 inflight 时执行 `--pause`：
```
[match 1] created m_mock000001 ...
[match 1/4] m_mock000001 vs ... 10:5 W ... ✓ rating 复查通过
[pause] PAUSE 标志存在 → 当前场已完成（done_matches=1/4），不再开新场 → 退出（status 保持 pending；去掉标志后 --resume/--batch 从断点续跑）
[pause] batch t_pz 已暂停退出（rc=3）→ 队列停止，后续批不开跑
```
- rc=3；**仅创建 1 场**（n=1，无新场）；done_matches=1、status=pending、`_inflight=None`、index 1 行、replay 1 个文件落盘。
- 去掉标志 → `--resume`：rc=0，从第 2 场续跑到 4 场，index 4 行 match_id 全唯一、seq=[1,2,3,4]，无重打。

**(c) 附加：场中 kill（inflight 已落盘）+ PAUSE → 重启只收尾 inflight 场再停**：
kill -9 后 batch JSON `_inflight=m_mock000001`；`--pause` 后 `--batch t_inf`：
```
[pause] PAUSE 标志存在 → 先收尾 inflight 场 m_mock000001，之后不再开新场
[resume] 发现 inflight 场 m_mock000001 → 轮询至终局并归档（不重打）
[match 1/3] ... ✓
[pause] PAUSE 标志存在 → 当前场已完成（done_matches=1/3），不再开新场 → 退出
```
rc=3、**无新场创建**（仍只有 1 场）、done_matches=1、index 1 行（seq 1）；`--resume` 后补完 3 场、status=done、3 行唯一。→ 证明「不动 inflight、不丢已完成场」。

### ③ 回归：16 项护栏单测 — PASS（16/16）

`test_guard_local.py` 对**改造后**的 `batch_executor.py` 重跑：`RESULT: ALL PASS`（16 PASS / 0 FAIL），
覆盖封存号三形态做 account / 做对手、teacher 无 review 拒收、五队外拒收、我方队做对手、creds 封存号/白名单、our_model 三形态、weight 分配确定性/交错性。
新增单测 `test_priority_pause_local.py`：20 PASS / 0 FAIL；e2e `test_priority_pause_e2e.py`：36 PASS / 0 FAIL。

### ④ 现有 p1 不打断 — PASS

- p1（`b20261218_teacher_300_p1`，pid 1486386，`--batch` 进程）在部署前后**同一 pid 持续运行**，期间 done_matches 27→42→45 正常推进，`_inflight` 状态正常。
- 生产目录**未创建 PAUSE**（`ls PAUSE: No such file or directory`）；未运行任何 `--all/--resume/--batch`；`b20261218_*` 10 个批 JSON 的 status/done_matches 与 priority 字段均未被改动（p1 为 pending 45/50 运行中，其余 pending 0）。
- 部署前后只做了：备份、覆盖 `batch_executor.py`、覆盖 `README.md`、`python3 -m py_compile`、`--validate batches/b20261218_teacher_300_p2.json`（只读校验：`[validate PASS] ... priority=0 review=True` rc=0）。

## 3. 部署与生效

- 服务器 `~/tankgo/batch_queue/`：`batch_executor.py.bak.pre-priority`（sha `5820560f…`，旧版）、`README.md.bak.pre-priority`；新 `batch_executor.py` sha `27f39a0d0c8844d449ff115aea8778fab267318b666ccaf802fa810bed616e94`（与本地副本一致，`py_compile` OK）。README 已补 priority / 暂停 / 续跑 / 退出码 3。
- 已完成批的归档结构（`replays/<batch_id>/` + `batch_index.jsonl`）、collector、护栏逻辑均未改。

## 4. 异常 / 注意事项（诚实清单）

1. **正在跑的 p1 进程加载的是旧代码（内存中），PAUSE 标志对它无效**：它只会在自己跑完（或被杀）时结束。新代码的暂停只在「新启动的进程」的场边界生效（`--pause` 后下一次 `--all`/`--batch` 或已在跑的新代码进程会停）。这是按「不打断 p1」要求的有意结果，操作时须知。
2. **`--resume` 与 `--all` 选批规则相同**（priority desc, 文件名）：若某批暂停在中途而队列里还有其它 pending 批，`--resume` 可能先跑排序靠前的另一批（例如 `b20261218_same_200_p1` 文件名早于 `teacher_300_p1`）。只想续某一批用 `--batch <id>`（PAUSE 标志不存在时即可续跑，断点逻辑相同）。
3. **`--batch <id>` 在 PAUSE 存在时**：有 inflight 场 → 登录并收尾该场后退出 3；无 inflight → 直接退出 3（不登录）。`--all` 在 PAUSE 存在时不登录直接退出 3。
4. 现有批文件未写 `priority` 键；新代码续跑它们时会把归一化的 `priority: 0` 落盘（schema 新增字段，语义不变）。
5. 测试全程 mock API（127.0.0.1），本卡**零真实对局、零 API 调用、未登录任何账号、未碰 creds**；生产目录零改动除部署文件外。
6. 测试目录 `~/tankgo/batch_queue_t_d88e7bbc_e2e/` 留在服务器作为证据（含 `e2e_out.txt` 36 PASS），不影响生产目录。

## 附：文件清单

- 服务器 `~/tankgo/batch_queue/`：`batch_executor.py`（新，sha 27f39a0d…）、`batch_executor.py.bak.pre-priority`、`README.md`（新）、`README.md.bak.pre-priority`。
- 服务器 `~/tankgo/batch_queue_t_d88e7bbc_e2e/`：`batch_executor.py`（BASE 指向 127.0.0.1 的测试副本）、`test_priority_pause_e2e.py`、`e2e_run/`（4 个用例目录）、`e2e_out.txt`。
- 本地 `kanban_t_d88e7bbc_scratch/`：`batch_executor.py`、`README.md`、`test_guard_local.py`、`test_priority_pause_local.py`、`test_priority_pause_e2e.py`、`out_guard16.txt`、`out_prio_unit.txt`、`e2e_out.txt`、`sshrun.py`、`push.py`。
