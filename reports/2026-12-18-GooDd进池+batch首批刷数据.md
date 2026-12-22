# GooDd 进池 + batch 首批刷数据（教师 300）— 收尾报告

> 任务卡 `t_a39c27d8`（原 `t_a39c27d8`）。worker 于全部对局跑完后崩溃（owner admission settled interrupted），数据已完整落盘，本报告由主线据实收尾补写。**dispatcher 不需重试**——任务一和任务二 T1 均已完成，T2 天梯批与 GooDd 教师批已按阿哲指令取消。

## 1. 任务一：GooDd 进训练池 — ✅ 完成

- 分槽绑定进 `pool.opponent_onnx`：assault=`baseline_assault.onnx`（sha 9324d09e…）、sniper=`baseline_sniper.onnx`（sha 7815da57…），pinned=True，SplitClassPolicy 组队。
- 配置：`v5_pool_goodd.yaml` + `v5_conformer_goodd.yaml`（scratch，不改现有 configs/）。
- 冒烟 PASS：20000 次采样命中 933 次（4.67%），rollout 实际出场 2 场，官方 CLI dry-run exit 0。

> 注：GooDd 双 ONNX 已从跨目录引用收编进本项目 `outputs/goodd/`，配置/报告路径已同步（另 commit）。

## 2. 任务二 T1：教师 300 场（tm_u200 vs teacher-squad）— ✅ 完成

**300/300 场全部落盘**（p1 50 场在 714a，p2–p6 250 场在 714b；模型 sha 均 tm_u200 `7ecdd884…`，对手 teacher-squad，全部 practice/bo1/ranked:false，rating 守卫全过）。

| 口径 | 场次 | W/D/L | 胜率 | 平均比分 |
|---|---|---|---|---|
| T1 教师 300 场 | 300 | 23/0/277 | **7.7%** | 6.0 : 48.4 |
| 对照：tm_u200 前 20 场 L0 | 20 | 4/0/16 | 20.0%（已证随机波动） | 9.80 : 44.05 |
| 对照：tm_u200 60 场合并（20+40 前瞻） | 60 | 5/0/55 | 8.3% | — |

**结论**：300 场大批把胜率稳定在 7.7%——与 60 场合并 8.3% 一致，**tm_u200 对真教师的诚实水平约 8%，不是最初 20 场读出的 20%**。数据作为教师行为蒸馏原料可用（300 场回放 + 双方 last_action 已落盘）。

## 3. 取消的批（不再刷）

- **T2 天梯 200 场**（`same_200_p1–p4`）：阿哲 12-18 定取消——已停进程、status 复位 cancelled。
- **GooDd 教师 300 场**（`goood_teacher_300_p1–p6`）：阿哲定等 tm_u200 教师 300 场蒸馏结果再决定——已停进程、status 复位 cancelled。
- 两者中途产生的局（`same_200` 93 场、`goood_teacher_300` 66 场）已落盘但不进任何正式口径，留档。

## 4. 异常（如实登记）

- worker 反复把已 cancelled 的批恢复 pending 并启动（与阿哲指令冲突），主线已两次停进程并复位；本次崩溃后 dispatcher 若重试会重复此行为——**故主线手动收尾并标记完成，不需重试**。
- 训练数据账号混用（p1 在 714a、p2–p6 在 714b），sha/对手/协议一致，rating 双号守卫全过；报告如实记录。
