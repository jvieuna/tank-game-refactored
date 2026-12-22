<!-- 格式：PMS 文档集格式 v1.0 -->
# tank_game 时间线

- 2026-12-07: 课程下发放 train.zip（TankGo V2.0 离线训练套件，train/ 49 个文件）。
- 2026-12-11: 解压、装依赖（uv 装 19 个包）、pytest 45 passed、ppo_smoke 冒烟训练跑通（runs/ppo_smoke/）。
- 2026-12-11: 摸清线上赛场 http://<SERVER>:20150（Glicko-2 天梯、replay API、34 队）；连上算力服务器 ssh -p 20002（Clash 代理，2×RTX 2080 Ti）。
- 2026-12-17: 完成调研并落盘 RESEARCH.md；tank-game 立项 PMS（只有这一级立项）。
- 2026-12-17: 线上队伍「714」注册并登录 API；baseline ONNX 上传 + 练习赛 m_47fa1d7527e9 跑通（链路端到端打通）。
- 2026-12-17: 选定模仿教师小队；拉 28 场 replay（1980 样本）→ data/bc/teacher_bc.npz；核实动作标签语义（shoot_*按目标兵种）；写 bc_train.py 并 1 epoch 冒烟通过（acc 0.253，ONNX 合规）。待正式开训。
- 2026-12-17: 服务器 pip3 --user 装依赖（venv 方案因缺 python3-venv 失败）；BC 训练 30 epoch 完成，val_acc 0.65 但 train_loss 0.29 vs val_loss 1.30 过拟合，best=ep20 附近。
- 2026-12-17: BC 模型上传赛场实战 m_1da6ae8165f9 vs 教师小队 → 3:69 base_capture 惨败；guard_rate 1.00/0 枪/震荡 0 → 过拟合导致「全程开盾死锁」，BC 模型不可用。转为改进训练（数据增强/正则/早停）或 PPO 路线。
- 2026-12-17: 修 CUDA——驱动 12.2 但 pip 装了 cu13 torch（cuda False），改装 cu121 版（进行中）。
- 2026-12-17: CUDA 修好（torch 2.5.1+cu121）；服务器 GPU0 跑 PPO grid_baseline 100 updates，win 0.06→0.51（对陪练）。
- 2026-12-17: PPO 模型上线打练习赛，连打 5 场全负（8:48/0:49/8:48/9:49/2:67）；replay 诊断出「蹲坑」——两车钉死不进攻，教师横穿占基地。根因：纯奖励最大化锁进少输局部最优。建 DEVLOG.md 记录。
- 2026-12-17: 建本地 Web dashboard（monitor/），SSH 轮询服务器进程、手动登记任务、进度条。
- 2026-12-17: 奖励塑形（draw=-2/step=-0.02/margin=0.25）线 A ppo_v2_grid_shape 开训（200 updates, GPU0）。诊断：蹲坑真因是 draw=0 让平局不吃亏，非缺进攻奖励。
- 2026-12-17: 写 CONVENTIONS.md（项目规范：PMS 三件套/版本控制/多线并行/接手清单）；开线 B ppo_v2_split_shape（同奖励+双兵种分槽，GPU1），双线并行对比「共享 vs 分槽」。
- 2026-12-17: 线A 跑完（best_update=110, eval 峰值 0.484、末轮 0.047），best.onnx 上传实战 **0/5 全负**（avg 7:51，全 base_capture，guard 69-84%），塑形没治住蹲坑。
- 2026-12-17: 线B 跑完，末轮 eval=0.344（明显好于线A 0.047）。
- 2026-12-17: **根因定位**——训练走 vec_env.py 非 arena.py；base_capture/koth 只有 tick 计数、无每步奖励，reward = combat + step_penalty + pbrs(仅敌人距离/视线) + focus_bonus。实测旧奖励下「站基地」vs「站原地」只差 0.43，加过程激励后差 0.58-0.60 且由负转正。改代码新增 base_pressure_scale/koth_hold_scale/advance_scale（默认 0，45 tests passed），开线 C ppo_v2_grid_objective（GPU0）验证。
- 2026-12-17: 写 GAME-RULES.md（源码核对常量）；本机装 cu128 torch 到 `.venv-gpu`（RTX 5060 Ti，1.88 s/update，比服务器 5.33 快 2.8 倍），训练默认改本机。
- 2026-12-17: V1 验收失败——714a 打满 10 场 ranked 全负（16:92 等），rating 1186→800；诊断出线D/线B guard 94%、base_capture 恒 0（也是蹲坑）。教训：本地标尺与线上真实能力脱节。
- 2026-12-17: V1a 三轮全败（ppo_v1a_baserush / baserush2 / pure_rusher，vs base_rusher 7%→13%→13%，基线线D 13%）。修 `advance_scale` 势函数符号 bug（起点负值→非负，47 passed）。排除两个假 bug（evaluate 的 obs_mode 与 180° 旋转均已由 policy 内部处理）。真根因：模型只学会打人（17 分全击杀）不会抢点；base_rusher 互相打 40:40 平局说明「同时抢就挡得住」。
- 2026-12-17: 新增 `base_defense_scale`（对手占我方基地时惩罚我方每 tick），镜像 `base_pressure_scale`；建 `ppo_v1a_defense.yaml`（scale=0.30）。
- 2026-12-17: 调度事故纠正——Kanban 卡建在主线 home 导致 `skipped_nonspawnable` 卡死；改用 crew home（`export HERMES_HOME=D:/fs/workspace/hermes-bot-crew`）+ `--body-file` 派活两张卡（V1a-4 验证开训 / collector 数据采集）。
- 2026-12-17: 查证线上 API 无历史接口——`/api/matches?limit=100` 只给最近 100 条，`offset/page/before` 全无效；比赛 ~9 场/分钟 → 必须常驻轮询采集（挂教学服务器），为行为克隆准备数据。
- 2026-12-17: 阿哲定账号纪律——714 封存（课程成绩），714a 不是刷分场：少量 ranked 定级 + 练习赛跑 20-50 场大规模验证，一次迭代 ranked ≤10 场。写入 RESOURCES.md §五。
