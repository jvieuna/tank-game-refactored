# batch queue 执行器：建赛+记录+断点续跑+护栏（零刷量）— 工程报告

生成：2026-12-18。任务卡 `t_5501bbed`（纯工程卡：建批量对局执行器，本卡不刷数据）。
交付物：**服务器 `~/tankgo/batch_queue/`**（执行器 + README + 队列/归档目录）+ 本报告。
代码副本：`kanban_t_5501bbed_scratch/batch_executor.py`、护栏单测 `test_guard_local.py`（16 项全 PASS）。

## 0. 架构选型（写明）：按批启动，非常驻

- **按批启动**：每批 = 一个 `nohup python3 batch_executor.py --batch <id>` 进程，跑完即退出；队列 = `batches/*.json` 磁盘目录（status 字段承担队列语义）。
- 理由：① 与 collector（常驻只读采集 + crontab watchdog）职责正交，不引入第二个常驻进程互相纠缠；② 崩溃隔离好——一批异常不影响其它批；③ **kill/重启就是断点续跑的天然测试形态**（判据②直接受益）；④ 批间无共享内存状态，磁盘 JSON 原子写（tmp+fsync+rename）即状态机。
- 长批跑法：`nohup python3 batch_executor.py --batch <id> > logs/<id>.log 2>&1 &`，中断后重启同命令即续跑。

## 1. batch 定义格式（本地 JSON → 放 `batches/`）

```json
{
  "batch_id": "xxx",                  // 字母数字-_ 
  "account": "714a",                  // 白名单: 714a | 714b（默认 714a）
  "our_model": "<64位sha | 模型名 | {\"file\": 路径, \"sha\": 可选} | \"current\">",
  "opponents": [{"team_id": "team-...", "weight": 2}, "..."],  // 按 team_id 锁定，weight 按比例分配
  "n_matches": 100,
  "status": "pending", "done_matches": 0
}
```

- `our_model` 四种形态：sha 串（仅校验两槽，不匹配无文件自愈 → abort）；模型名（在 `models/` 找文件）；`{file, sha}`（sha 不符自动上传两槽，前后 sha 记 `upload_log.jsonl`）；**`"current"`**（用登录时两槽现有模型，要求两槽 sha 一致——应对并发槽位被其它卡改动的现实）。
- 对手分配：最大余数法按 weight 分摊 n_matches + 轮转交错（不同对手不相邻），**分配序列由 (opponents, n_matches, done_matches) 唯一确定，重启不变**。
- 记录归档：`replays/<batch_id>/<match_id>.json(.gz)` + `batch_index.jsonl`（每场一行：seq/match_id/account/对手 team_id+队名/W-D-L/比分/我方 sha/ticks/win_reason/ranked/mode/series_format/review 标志/replay 相对路径/ts）。

## 2. 复用验真卡的现成逻辑（L6/L7 实现 → 执行器化）

| 验真卡逻辑 | 执行器实现 |
|---|---|
| 登录守卫（username/team_name/team_code） | 每批登录后 team_id 硬校验 + 每场 rating 复查时再次校验身份 team_id |
| ranked:false 硬校验 | RANKED=False 硬编码；创建响应 ranked≠False 立即整批 abort；终局复核 ranked=false + mode=practice + series=bo1 + 参与方 team_id + 我方 sha |
| 每场终局复核 | 同上（record_match 内四重复核） |
| rating/games 每场后复查（811.8/12 基线） | 批起点取基线，每场后复查（容差 0.05），变动 → 立即 abort 全批 |
| 429 退避重试 | **10s 快速退避**（平台已放开），连续 90 次（≈15 分钟）才 abort，429 不计异常 |
| 连续 3 场异常全批 abort | consec_err 计数，clean 场清零；建赛异常/超时/sha 不符/复核失败均计 |

## 3. 护栏（不可绕过，硬编码于 batch_executor.py 顶部）

1. **账号白名单**：只许 `714a`（team-78e46d6037）/ `714b`（team-5b0efc98b5）；**封存号 714 三重硬编码排除**（username、team-b96a259a5a、TG-FE2D、队名"714"）——出现在 batch 的 account/opponents 或 creds 文件里 → 拒收，绝不登录。
2. **对手白名单**：同分段五队内置（AAA/RRR/酱味大鸡/歪比巴卜/提现 的 team_id）；teacher-squad 或五队之外 → batch 必须显式 `"review": true`，index 行标 `review: true`；我方三队做对手直接拒。
3. **只打练习赛**：ranked 硬编码 False，创建即校验 + 终局四重复核。
4. **rating/games 每场复查**，变动即 abort（练习赛不许污染 rating）。
5. **连续 3 场异常 → 全批 abort**（status=aborted，不自动重跑，需人工改回 pending）。
6. **进程锁**（flock）：同批并发执行直接退出。
7. **归档一致性**：batch_index.jsonl 行数 ≠ done_matches → 拒跑（防人工重置计数导致归档重复）。
8. creds 文件白名单外账号/封存号 username → 拒绝启动。

## 4. 验收判据结果（三判据全过）

### ① 空跑验证 — PASS

- batch `tq_test001_dryrun`：n_matches=3，对手=同分段 AAA（team-e66594205d），我方=当槽模型（当时 sha 7787142e…，verify-only）。
- 结果：**3 场建赛+终局+replay 落盘**（`replays/tq_test001_dryrun/` 3 个 replay 文件 + batch_index.jsonl **3 行**，含 match_id/对手/W-D-L/比分/我方 sha/ticks）；逐场 `rating 复查通过`，**rating/games 全程 811.8/12 不变**；逐场 ranked=false / practice / bo1 / 我方 sha 一致。

### ② 断点续跑 — PASS（两种 kill 位置都测了）

- **场间 kill**：batch `tq_test002b`，执行器跑到 done_matches=2 时 pkill（磁盘状态 dm=2，2 个 replay+2 行 index）；重启后**从第 3 场继续**：index 共 3 行、match_id 全唯一（不重复不漏），rating 811.8/12。
- **场中 kill**（最常见的真实中断点）：batch `tq_test002f`，第 2 场创建后（inflight=m_f2816bfeae81 已落盘）kill -9；重启后日志：`[resume] 发现 inflight 场 m_f2816bfeae81 → 轮询至终局并归档（不重打）`→ 该场归档为第 2 场，再建第 3 场；index 3 行全唯一，rating 811.8/12。
- 断点机制：每场完成（index 行 fsync）→ done_matches 原子推进；创建后立即把 inflight match_id 落盘 → 场中 kill 也不丢场、不重打。

### ③ 护栏测试 — PASS（拒收零 API 调用）

- batch `tq_test003_guard_sealed`（对手=封存号 team-b96a259a5a）：`--validate` 路径 `[validate REJECT] 拒绝：对手 team-b96a259a5a 是封存号 714——硬编码排除，不可绕过`（exit 2）；`--batch` 路径同样拒收并把 batch 标 `status: rejected` + reject_reason，**全程零 API 调用**。
- 本地单测 16 项（`test_guard_local.py`）全 PASS：封存号做 account（封存 username / 队名"714" / team_id 三形态）、做对手、teacher-squad 无 review 拒收、五队外无 review 拒收、我方队做对手拒收、creds 含封存 username 拒启动、creds 白名单外账号拒启动、our_model 三形态、weight 比例分配确定性/交错性。
- 正向：`tq_test004_teacher_review`（teacher-squad + `"review": true`）validate PASS——teacher 可打但必须显式声明且数据带 review 标志。

### 附加验证：模型上传集成 — PASS（零语义变更方式）

- 在 **714b** 上用执行器自带的 multipart 上传实现（纯 urllib 手工 multipart）把与两槽**内容完全相同**的 `rule_sniper_suppress.onnx`（fe2a2a39…）重传两槽：上传前后 sha 一致、status ready、rating/games 1197.3/2 不变 → 上传代码路径真实打通且零语义变更。
- `ensure_slots` 逻辑每批都在跑：各测试批日志均有 `[slots] 两槽 sha 已匹配 …无需上传`；sha 不匹配 + 有文件 → 自动上传（本卡未在 714a 上触发以免干扰并发卡正在用的槽位，逻辑与上传路径均已单点验证）。

## 5. 与 collector 的关系：独立，不集成

- **职责正交**：collector 是「常驻、只读、采集全场（强方≥1400）+ 自有队 replay 额外留存」，面向数据积累；batch_queue 是「按批、写路径、主动建赛」，面向实验/刷数据。写路径与读路径分开，互不阻塞。
- **不共享代码/DB**：batch_queue 有自己的归档（replays/ + batch_index.jsonl），不写 collector.db——批量对局是实验产物（带 batch_id/review 语义），混进采集库会污染其质量筛语义。
- collector 侧的 OUR_TEAM_IDS 排除/留存逻辑不受影响（本卡只新建目录 `~/tankgo/batch_queue/`，collector 进程与 DB 全程未动：DB 现为 5053 场、进程仍在跑）。
- 未来若要批量入库，可在批次 done 后由单独脚本把 batch_index.jsonl 灌入 collector（读路径单向），不反向集成。

## 6. 异常记录（诚实清单）

1. **建赛 API 返回 HTTP 202（异步 Accepted），不是 200**：首版把 202 当错误 → 连续 3 异常守卫正确 abort，但 **3 场已被创建**（孤儿场 m_d5c6dd66a317 / m_f7b35cd5f1fa / m_601c7f2b774f，全部 completed、ranked:false、practice、vs AAA，rating 无污染——已逐场核实）。已修复（202/201/200 均视为成功）。守卫本身 behaved correctly，3 场孤儿属可接受代价。
2. **并发槽位冲突实战触发**：测试期间 714a 两槽被其它卡从 exploit_A6（7787142e…）换回 tm_u200（7ecdd884…），verify-only batch 立即 abort（`两槽 sha 不匹配 … 无法自动上传`），0 场误打——**sha 防污染护栏在真实并发下自证有效**。已加 `our_model: "current"` 形态应对。
3. **inflight 未持久化 bug**：首版 save_batch_state 把 `_inflight` 当内部字段剥掉 → 场中 kill 会丢 inflight match_id。测试抓出后修复（断点字段 `_inflight/_inflight_opp` 落盘，派生字段不落盘），并以 tq_test002f 场中 kill 实测通过。
4. **tq_test002e 归档 6 行**：测试 harness 手动重置 batch 导致同一目录两次跑批各追加 3 行（harness 伪影，非执行器行为）；已加「index 行数 ≠ done_matches 拒跑」护栏防真实场景复发。
5. **本卡消耗**：全为 practice/ranked:false、全对同分段 AAA：**27 场受控测试场 + 3 场孤儿场 = 30 场**（多轮 kill 测试因对局仅 ~10s 一场，部分轮次 kill 未命中窗口而整批跑完）。714a rating/games 全程 811.8/12，ranked 0 场，封存号 714 未碰。
6. 429 未触发（服务器空闲时段），10s 退避路径未实测但沿用 L6 验证过的退避结构（60s→改 10s）。

## 7. 账号状态（交接）

- **714a**：rating 811.8 / games 12（开卡前后一致）；ranked 未打；两槽现为 tm_u200（7ecdd884…，其它卡所置）。
- **714b**：rating 1197.3 / games 2；两槽 rule_sniper_suppress（fe2a2a39…，本卡以同内容重传验证上传路径，sha 未变）；登录 username=`714b` 可用。
- **封存号 714**：未登录、未碰。
- 凭据：服务器 `~/tankgo/batch_queue/creds.json`（chmod 600，白名单校验），未进报告/日志/git。

## 附：文件清单

- 服务器 `~/tankgo/batch_queue/`：`batch_executor.py`（34.6K，纯标准库）、`README.md`（用法+护栏）、`creds.json`、`batches/`（8 个测试批 JSON：7 done + 1 rejected，留档）、`replays/`（7 批归档 + index）、`logs/`、`models/`（空）、`upload_log.jsonl`（空——本卡无 sha 变更上传）。
- 本地 `kanban_t_5501bbed_scratch/`：`batch_executor.py`（与服务器同步）、`test_guard_local.py`（16 项护栏单测）。
- 交接摘要：架构=按批启动；三判据全 PASS（①空跑 3 场+归档+rating 不变 ②场间/场中 kill 均从断点续跑不重复不漏 ③封存号拒收零 API 调用）；与 collector 独立（读写路径分离，理由见 §5）；异常见 §6（202 语义、并发槽位冲突、inflight 持久化 bug 均已修复并实测）。
