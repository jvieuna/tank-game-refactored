<!-- 格式：PMS 文档集格式 v1.0 -->
# TankGo V2.0 作业（tank_game）计划

> 状态来源：本文件是**计划**的唯一真相源；`.pms.yml` 的 `context.next` 只有一行指针。
> 调研细节见 `RESEARCH.md`。

## 分期

### P1 调研与链路打通  🚧 进行中

**为什么**：先确认规则、接口契约、天梯算法、参考实现，再把「本地训练 → 上线」链路走通。

- [x] 读 spec/README + 规则速览 + 接口契约（12-17 已完成，见 `RESEARCH.md`）
- [x] 线上赛场摸清（`<SERVER>:20150`：天梯榜、Glicko-2、replay API）
- [x] 算力服务器连通（`ssh -p 20002` 走 Clash 代理，看到 2×RTX 2080 Ti）
- [x] 本地环境装好 + pytest 45 passed + ppo_smoke 冒烟训练跑通（`runs/ppo_smoke/`）
- [x] 线上注册队伍 + 上传 baseline ONNX + 跑通一局（队伍 714；练习赛 m_47fa1d7527e9 完成）
- [ ] 服务器上建 venv + 装依赖（本地够用，留到正式大规模训练时再做）
- [x] BC 数据准备：教师小队 28 场 replay → 1980 样本 → teacher_bc.npz + bc_train.py（1 epoch 冒烟通过）
- [ ] **下达开训命令**：正式跑 `bc_train.py --epochs 30`（等待阿哲指令）

**验收判据**

```
cd train && ../../.venv/Scripts/python.exe -m pytest
→ 45 passed（已实测）
```

### P2 训练基线与迭代  ⬜

- [ ] `tankgo-train --config configs/ppo_v2_grid_baseline.yaml` 本地跑通
- [ ] `tankgo-eval --swap-sides` 对 heuristic 评测，记胜率基线
- [ ] 上传天梯，记录初始天梯分
- [ ] 按「观察→定位→只改一处→A/B」迭代（奖励塑形 / 网络结构 / 对手池）

### P3 冲刺  ⬜

- [ ] 冲分 + 写报告

## 待议（未排期 / Backlog）

> 每条写「为什么推迟」+「什么条件恢复」，不打勾也不删。

- [x] 试 transformer / conformer 骨架（老师 2026-12-18 口述推荐，头部两强基于 CNN）——**已进 V4-1 在跑，冒烟已过（合规 5/5 PASS）**
  - **为什么推迟（已完成，留档）**：融合模型刚过线上 50% 判据时先做样本外确认 + 查酱味大鸡短板；换架构是从零重训的大投入。
  - **恢复情况**：样本外已收档（48%，阿哲定不测了）；最小 transformer 冒烟已过（`t_30923fa7`，合规 5/5）；训练卡 `t_aaa58193` 在跑。详见 STATUS.md V4。
- [ ] 「用公开 replay 做行为克隆」是否合规 —— 问老师（✅ 已解除：12-17 阿哲转达老师允许）
- [ ] 隐藏获胜条件具体是什么 —— 线上观察 / 问老师
- [ ] 换用线上 `joint_hadt` 4 输入形态值不值得尝试（等 P2 有基线再定）
- [ ] 服务器上跑正式训练（目前只在本地）
