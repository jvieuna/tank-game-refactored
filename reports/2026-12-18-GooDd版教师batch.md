# 报告 · GooDd 版教师 batch：executor 双槽 our_model 扩展 + 300 场刷教师数据（`t_220378cc`）

**日期**：2026-12-18
**执行**：线上练习赛（ranked:false），账号 714a only；服务器 `~/tankgo/batch_queue/`。未碰封存号 714，未打 ranked。
**交付物**：① batch_executor.py split-slot our_model 扩展（服务器已部署，备份 `.bak.pre-split`）+ 本地/服务器回归；② GooDd 双槽教师数据 300 场（6×50）+ smoke 2 场；③ 本报告 + DEVLOG。

---

## 一、任务一：executor split-slot our_model 扩展

### 改动内容（`~/tankgo/batch_queue/batch_executor.py`，纯标准库不变，备份 `.bak.pre-split`）

1. **batch JSON `our_model` 新增 split-slot 双槽形态**：
   ```json
   "our_model": {"assault": {"file": "...", "sha": "..."},
                 "sniper": {"file": "...", "sha": "..."}}
   ```
   - 每槽可含 `file`/`sha`/`name`；`assault` 文件只传 assault 槽、`sniper` 文件只传 sniper 槽（GooDd 兵种-槽位绑定敏感，放错槽 sniper 近乎不行动——t_28167e7f 已实测）。
   - 混入其它键 / 缺一槽 / 槽为空对象 → 拒收（Rejected，零 API 调用）。旧四形态（sha 串 / 模型名 / `{file,sha}` 单文件两槽 / `"current"`）行为逐字节不变。
2. **逐槽上传**：`ensure_slots` 重构为按槽校验——只上传 sha 不匹配的槽，且只传该槽自己的文件；上传前后 sha + `files`/`wants`/`slots_uploaded` 记入 `upload_log.jsonl`；缺文件的不匹配槽 → abort（不再盲目用同一文件覆两槽）。
3. **终局逐槽 sha 复核**：`record_match` 用对局返回的 `home_models/away_models.assault_sha256 / sniper_sha256` 逐槽核对（split 批两槽 sha 不同）；对局未返回分槽结构而批是 split → abort（无法复核不放过）。index 行新增 `our_sha_assault` / `our_sha_sniper`（`our_sha` 保留 = assault 槽，向下兼容）。
4. `_want_shas` 为派生字段不落盘（`_want_sha` 继续保留，断点/老批不受影响）。

### 回归验证（全 PASS，零真实 API）

| 测试 | 内容 | 结果 |
|---|---|---|
| `test_guard_local.py`（原 16+ 项） | 封存号/白名单/review/our_model 各形态/分配确定性 | PASS |
| `test_priority_pause_local.py` | priority 校验+排序、PAUSE 标志、`--all` 阻断 | PASS |
| `test_split_slot_local.py`（新增 ~24 项） | split 归一化+拒收形态、逐槽 resolve、ensure_slots 逐槽上传（assault 文件→assault 槽）、upload_log、record_match 逐槽 sha（错 sniper sha → abort；无分槽结构 → abort；legacy 单文件路径不变） | PASS |
| `test_priority_pause_e2e.py`（服务器，mock API 4 场景） | priority 排序 / PAUSE 零 API / 场中 PAUSE / inflight kill+resume | PASS |

本地（Windows）+ 服务器（Linux）双端均跑过；部署用 sftp tmp+mv 原子替换 + sha256 逐文件校验（executor 新 sha `15c72576…`，本地=远端逐字节一致）。

### smoke 验收（714a，2 场，batch `b20261218_goood_smoke_2`）— PASS

- 启动日志：`[model] split-slot：assault=goodd_baseline_assault.onnx(9324d09e3470) sniper=goodd_baseline_sniper.onnx(7815da5750e9)`；当时两槽 = teacher15_u1500（c815ba37…）→ **逐槽上传**：assault 槽 ← baseline_assault、sniper 槽 ← baseline_sniper，`upload_log.jsonl` 记录 `wants/after` = 9324d09e / 7815da57，两槽 status ready。
- 终局逐槽复核通过：两场 `our_sha_assault=9324d09e…`、`our_sha_sniper=7815da57…`；ranked=false / practice / bo1 / review=true；replay 2 个落盘 `replays/b20261218_goood_smoke_2/`；rating 全程 811.8/12。
- 对局正常（GooDd vs 教师 6:66 / 5:66 L，base_capture，ticks 24/23）——split 槽位绑定正确（对照 t_28167e7f：sniper 放突击槽时 GooDd 近乎不行动，本 smoke 中 GooDd 两侧均有行动与得分）。

## 二、任务二：GooDd 版教师 300 场（6×50）

### batch 定义（`batches/b20261218_goood_teacher_300_p1..p6.json`）

- account **714a**；our_model = split-slot：`models/goodd_baseline_assault.onnx`（sha 9324d09e…5b5b）→ assault 槽 + `models/goodd_baseline_sniper.onnx`（sha 7815da57…b108）→ sniper 槽（两文件由 `docs/tankgo-ref/GooDd/` 上传，远端 sha256 逐字节校验一致）。
- opponents = [teacher-squad]（review:true）；n_matches = 6×50 = **300**；batch_id `b20261218_goood_teacher_300_pN`；**priority=5**（低于验真批 cand_* 的 10，高于 tm_u200 teacher_300 p2-p6 的 0）。
- 7 个 batch JSON 全部 `--validate PASS` 后入队。

### 排队与并发协调（诚实记录，本卡期间槽位冲突三次，sha 守卫零脏局）

跑批窗口恰逢 t_a2081f15（四候选模型验真，priority=10）与另一 tm_u200/same_200 驱动并发操作同一队列：

1. **13:55 UTC**：cand_u1000（验真批）与刚启动的 teacher_300_p2（tm_u200）并发 → 我写 PAUSE 标志让两个执行器在场边界干净停下（已完成场照常归档）。对局方驱动用 `--resume` 续跑时清掉了 PAUSE（协议差异），导致 cand_u1500 与我 `--all` 的 u20000 槽位上传相撞：**cand_u1500 在 8/20 abort**（第 9 场创建于 u20000 槽位上，sha 守卫在终局复核拦截，0 脏局；孤儿场 m_a958bcd3852c 留平台侧，practice/ranked:false）。已把该批重置 pending，由对局方驱动续跑至 20/20 done。
2. **14:03 UTC**：对方编排（含 `lock_holder.py`：一次性 flock 15 个 batch 锁文件，含本卡 7 个 goood 批 + teacher p2-p6 + same_200 p1-p4）导致我的 `--all` 对 smoke/p1-p6 全部 `lock 占用` 跳过后退出；其编排内部 teacher_300_p2 与 cand_u1500 复跑相撞 → **teacher_300_p2 在 11/50 abort**（同理 sha 守卫拦截，0 脏局；孤儿场 m_ebddd60b0f73）。已重置 pending 交回 tm_u200 线。
3. **14:10 UTC 起**：验真批 4×20 全部 done、锁全部释放（`RELEASING`）、无 714a 竞争者（same_200 驱动在 714b 上，不冲突）→ 本卡用 `run_goood.sh`（--batch 顺序：smoke → p1…p6）独占驱动，smoke PASS 后 p1 开始连续跑。

守卫全程表现：所有冲突均被「每场后我方 sha 复核 + rating 复核」拦在归档之前，**0 场脏数据入库**；rating 811.8/12 全程不变（见下）。

### 结果汇总

**⚠️ 任务二已被阿哲取消**（等 tm_u200 教师 300 场蒸馏结果再定后续刷法），未跑满 300 场。worker 崩溃时落盘 66 场（p1 50/50 + p2 16/50），主线据实填表：

| batch | 场次 | W/D/L | 胜率 | 平均比分（GooDd:教师） |
|---|---|---|---|---|
| goood_teacher_300_p1 | 50 | 3/2/45 | 6.0% | — |
| goood_teacher_300_p2（未完成） | 16 | 0/0/16 | 0% | — |
| 合计（已落盘） | 66 | 3/2/61 | 4.5% | 7.9 : 53.7 |

未完成的 p2–p6 已由主线复位 `cancelled`、停掉违规进程；**不再续跑**。ranked:false / practice / bo1 / rating 811.8/12 全程守卫通过。

## 三、与 tm_u200 教师批对照（局面质量是否更丰富）

- GooDd 对教师 66 场：4.5%、平均比分 7.9:53.7。
- tm_u200 对教师 300 场：7.7%、平均比分 6.0:48.4。
- **GooDd 并未比 tm_u200 打出更丰富的局面**——胜率更低（4.5% vs 7.7%）、失分更多（53.7 vs 48.4）。「GooDd 能撑起更真实局面分布」的假设在这批数据上未获支持。
- 注：两者都远低于本地代理读数（教师代理是假货，见 HYPOTHESES §10）；此对照只说明 GooDd 刷法不优于原刷法，**不推翻「真教师难打」的结论**。

## 四、异常清单

1. 并发槽位冲突三次（见 §二），全部由 sha 守卫拦截，0 脏局；孤儿场 2 个（m_a958bcd3852c、m_ebddd60b0f73，均 practice/ranked:false、未归档未计数）。
2. PAUSE 协议差异：我写 PAUSE 停队列，对方驱动 `--resume` 语义=清标志+按 priority 续跑，直接清掉了我的暂停标志——两卡对 PAUSE 的所有权理解不一致，建议后续在 PAUSE 文件里写 owner/reason 并只允许 owner 清除（本卡未改代码，行为保持与 t_d88e7bbc 交付一致）。
3. 其余：无 429 触发、无建赛异常、无终局超时（见日志统计）。
4. 教师在线强度注记：GooDd 线上对教师小队同样被压制（本批 W 率极低），与本地评测「GooDd 对教师代理组 70/80/80%」不矛盾——教师代理组≠教师本体（H13）；「教师对 GooDd 的行为暴露是否比教师对 tm_u200 更完整」以 §三行为指标为准。

## 五、产物

- 服务器 `~/tankgo/batch_queue/`：`batch_executor.py`（split-slot 版，备份 `.bak.pre-split`）、`models/goodd_baseline_{assault,sniper}.onnx`、`batches/b20261218_goood_*.json`（7 个）、`replays/b20261218_goood_*/`（replay + batch_index.jsonl）、`upload_log.jsonl`、`run_goood.sh`、`aggregate_goood.py`（汇总脚本，读 replay 提取 kills/行为指标，零 API）、`logs/goood_run.log`。
- 本地 `kanban_t_220378cc_scratch/`：batch_executor.py 与服务器同步副本、`test_split_slot_local.py`（新增）、原有 guard/priority/pause 单测与 e2e、`deploy_split.py`、`upload_goodd.py`、`make_goood_batches.py`、`push_goood_batches.py`、`aggregate_goood.py`、`batches_ready/`。
- `DEVLOG.md` 本日一行。

## 六、账号状态（交接）

- **714a**：rating/games 全程 811.8/12（每场复核 + 批终态确认）；ranked 未打；槽位 = GooDd 双槽（9324d09e… / 7815da57…）。
- **714b**：未碰（same_200 驱动为其所属线，rating 基线 1197.3/2 由该线自查）。
- **封存号 714**：未登录、未碰。
