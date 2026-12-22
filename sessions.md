<!-- 格式：PMS 文档集格式 v1.0 -->
# tank_game — session 台账

> 维护规则：接手即登记、收工即更新、按时间倒序

## local-6fbc251d394732384459150a5fc61d190968f9802ea5fdd46ff53849b80e9369

- **时间**：2026-12-18 02:29 → 进行中
- **模型 / 来源**：group/economy-ctxl / desktop

### 做了什么

**1. 接手读 HANDOVER + 全部状态文档** — 按 PMS 规范读 `HANDOVER.md`（V3 全部卡收档、目标达成 56.0%），核 `.pms.yml`/`STATUS.md`/`DEVLOG.md`/`RESOURCES.md`/`REPORT-TEMPLATE.md`，实测 `date`=12-18 02:29、HEAD=`101f651`、kanban crew home 六张旧卡全 done。

**2. 阿哲下达「都做」** — 执行 HANDOVER §0 三候选，拆成 4 条 Kanban 卡派给 `dev-coder`（crew home，dispatcher 已 spawned）：`t_9dfa7f26` 样本外 50 场、`t_ab7aa98b` 酱味大鸡诊断、`t_d8c05d09` 融合 PPO 400u、`t_03997a9b` shield 退化根因。任务书在 scratch（task1/2/3a/3b）。GPU 串行纪律已分别写进 3a（占 GPU）与 3b（只 CPU）。

**2b. 派活 home 用错（12-18 纠错）** — 照抄 `RESOURCES.md` §四旧段，在 **crew home + dev-coder** 建卡；而 `CONVENTIONS.md` §4.4「建卡在自己 home（晚改）」才是现行规范（主线 home + dev-coder-x）。后果：`kanban_notify_subs` 里四张卡**零订阅行**，完成事件无投递目标，无一注入本 session。已修正 `RESOURCES.md` §四：旧段标「已被取代」+ 现行做法 + 通知订阅验收条。阿哲定：**不重派，下次注意**。

### 留下的

- 四卡报告已验收（样本外 48% 收档 / 镜像死锁定位 / 400u 掉分 / shield 根因），已写进 DEVLOG
- L5 开线 + 两张新卡（`t_a8ce53e0` 破镜像 / `t_30923fa7` transformer 冒烟），订阅行已验证落库
- 派活规范已改：CONVENTIONS §4.4 + RESOURCES §四 = kanban_create 工具，CLI 废弃
- 待跟进：两张新卡回来后验收 → 更新 DEVLOG

### 状态

进行中

---

## local-cd16ae9408c07c5393d1042691218d1f56ab41603b549ea7018fcf23f4ef23ea

- **时间**：2026-12-11 10:14 → 2026-12-17 13:00
- **模型 / 来源**：group/economy-ctxl / tui

### 做了什么

**1. 了解项目文件** — 看了 `tank-game/` 下 `train.zip` + `一些说明.md`，解压后读 README/pyproject/Makefile/environment。

**2. 打通服务器与线上赛场** — 定位 `<SERVER>` DNS 被引到路由器（GL.iNet 证书 / dropbear 22 端口）的问题；SSH 是 `-p 20002`、必须走 Clash 代理（`s2025213066@<SERVER>`）。线上赛场 `http://<SERVER>:20150` 直连可达：Glicko-2 天梯、`/api/overview`、`/api/matches`、`/api/matches/<id>/replay`。

**3. 环境与冒烟** — `.venv`（Python 3.13）用 `uv pip install -e ".[dev]"` 装了 19 个包；`pytest` 45 passed；`tankgo-train --config configs/ppo_smoke.yaml` 跑通产出 `runs/ppo_smoke/`。

**4. 调研** — 规则/接口契约（7 动作 `ACTIONS_V2` 与线上一致）/天梯战略/蒸馏可行性（公开 replay 含逐帧 last_action）/迭代方法/开源参考（共同结论 BC 拴绳）/已验证事实，写入 `tank-game/RESEARCH.md`。

**5. PMS 初始化** — 只在 `tank-game/` 这一级立项（阿哲选定）：`.pms.yml` + `PLAN.md` + `timeline.md` + `sessions.md`，`git init` 首 commit。

**6. 打通线上 API 全流程** — 队伍「714」登录（token 本机留存）；baseline ONNX 生成（grid_v3/1.1MB）、上传 assault+sniper 槽达 ready；发起练习赛 `m_47fa1d7527e9` vs 教师小队，19 回合 base_capture 负（未训练模型 0 命中，属正常）。摸清 API：登录/上传/发起对局/replay 全可用，`?team=` 过滤无效、`?mode=ranked` 与 `limit≤100` 有效。

**7. BC 数据准备（停在开训前）** — 阿哲选「模仿教师小队」（最稳老牌：456 场/77%胜/RD 74 最低）。定目标后分析：`?mode=ranked` 100 场里教师 19 场 + practice 若干 → 拉 28 场 replay 落盘 `data/replay/`；用 `shots` 事件核实 `last_action`（shoot_* 按目标兵种非射手兵种）；`build_bc_dataset.py` 用 `encode_grid_obs_v3` 转出 1980 条 `(22,15,15)` 样本 → `data/bc/teacher_bc.npz`；写 `train/bc_train.py`（交叉熵 BC + ONNX 导出），1 epoch 冒烟通过（acc 0.253、ONNX 合规 1.1MB）。**未正式训练——等阿哲下达开训命令。**

**8. BC 训练与实战失败** — 服务器 pip3 --user 装依赖（venv 缺 python3-venv 失败）；BC 30 epoch val_acc 0.65 但过拟合。上传实战 3:69、guard_rate 1.00 全程开盾死锁 → BC 弃用。转 PPO。

**9. CUDA 修复 → PPO 基线** — 驱动 12.2 装了 cu13 torch 不匹配，改装 cu121（torch 2.5.1）后 cuda True。服务器 GPU0 跑 ppo_v2_grid_baseline 100 updates，win 0.06→0.51（对陪练）。best.onnx 拉回上传。

**10. PPO 实战 + 蹲坑诊断 + DEVLOG + dashboard** — PPO 模型上线，先单场 6:48，连打 5 场全负（8:48/0:49/8:48/9:49/2:67）。replay 逐帧诊断：两车 tick4→20 钉死原地不动、教师横穿占基地，guard_rate 0.78 → 根因是纯奖励最大化锁进「少赢局部最优」的蹲坑。建 `DEVLOG.md` 记录阶段进展；建本地 `monitor/dashboard.py`（http://127.0.0.1:8899，SSH 轮询、手动登记、进度条）。

### 留下的

- 新增：`tank-game/RESEARCH.md`、`.pms.yml`、`PLAN.md`、`timeline.md`、`sessions.md`
- 新增：`tank-game/train/`（解压产物）
- 待定：是否合规用 replay 做行为克隆（问老师）；隐藏获胜条件（线上观察）；服务器建 venv 尚未做

### 状态

进行中
