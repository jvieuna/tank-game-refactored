# 开源实战范式调研：训练信号与评测选模型循环

> 调研日期：2026-12-21。任务：为 TankGo「离线训练 PPO → 导出纯前向 ONNX → 线上验真」找开源社区里**训练信号设计**和**评测/选模型循环**上没用过的范式。
> 筛选口径：按 research-workflow 的四指标（能否直接跑 / star / 最后推送 / license）逐个查 GitHub API；star 与推送时间为 2026-12-21 的 API 读数。依赖停在 TF1.x、gym 0.23、ray 0.8 这类已停维护栈的，标注「思路可借，代码不可用」。
> 证据级别：每个候选都读了 README 或训练/评测文档正文（原始 URL 就地贴在对应条目），不是凭项目名推断。

## 0. 结论先行

**直接回答两个重点问题：**

**问题一，有没有框架用胜率之外的训练信号？** 有，但分两类，且都不是「把胜率换成另一个标量」这么简单：

- **门控/选模型信号用多维而非胜率**：同域的 `Ricochet-Tanks-RL` 用「held-out 泛化 + 自伤率 + 对敌方增益的脆弱性 + maximin 下限 + 固定脚本不退步」五条一起卡 checkpoint，纯胜率只是其中一条。它的 trainer 仍用胜负奖励，但**决定哪个模型出场的不是胜率**。
- **从胜负反推奖励权重**：`Harkerbest/RMUC-OfflineRL` 用逻辑回归从 613 场真实比赛的胜负反演奖励权重（AUC 0.976），拿数据校验人工设定的奖励，发现 13 个权重里 12 个符号一致、唯一例外「自身掉血」与胜负几乎无关，据此把权重从 1.5 调到 0.2。这是把胜负当**校验奖励的信号**，不是直接当训练目标。
- **population 层的元策略**：`VGC-Bench` 的 PSRO 与 `OpenSpiel` 的 PSRO/Alpha-Rank 把训练目标从「一个策略的胜率」换成「对群体混合策略的最优响应 / 群体里的排名」，评测用 exploitability（可利用度）和 Alpha-Rank，而不是单对手胜率。
- 偏好学习/reward model 路线（learning-from-human-preferences、Motif）确实存在，但要么停在 TF1 时代、要么已归档，且都是 LLM/通用 RL 语境，没有可直接搬到坦克对战的可跑实现。隐式推理蒸馏仓库（da03、CODI、SIM-CoT）全是 LLM 的 chain-of-thought 压缩，与本项目的控制策略不是同一层，不适合。

**问题二，评测怎么保证代理分数预测真实对手表现？** 查到的所有可信项目给出的诚实答案是：**固定单一面板上的胜率保证不了，任何项目都没做到「保证」，只能把误差来源显式化**。可复用的做法有四条：

1. **换面板就换排名，所以报多张榜并解释差异**。`Ricochet-Tanks-RL` 的 Elo 排位赛把「全场 11 人」和「5 个 laika 脚本家族」两张榜并排给，同一个冠军 v3champ 在 laika 面板是模型第一、全场第三，在全场双座位榜只排第六；并点明 v15 当面打爆 v3champ 85%，只是对 laika 家族得分低。一张榜回答一个问题，不合并成一个数。
2. **座位均衡 + 全循环 Bradley–Terry，不用固定 K 的在线 Elo**。每一对选手用相同随机种子各打蓝方 60 局、红方 60 局，抵消先手优势；评分用 Bradley–Terry 极大似然不动点（129 步收敛、6600 局），而不是在线 Elo（实测 2000 趟后仍在 ±40 震荡、不收敛）。
3. **把「见过的对手」和「没见过的对手」分开报**。`VGC-Bench` 同时给 performance test（对训练见过的队伍）和 generalization test（对 72 支从未见过的队伍），两张表排名不同；`Ricochet-Tanks-RL` 的门控硬性要求 held-out 泛化提升，并把 laika-aggressive 从随机出生点评测池里明确排除掉（因为它是训练目标之外的墙）。
4. **离线指标只当线索，判胜负必须闭环**。`RMUC-OfflineRL` 明确写出：FQE 的 Q 函数拟合在评估域的状态-动作分布上，任何行为不同的策略都被判为分布外并受惩罚，而「行为不同」正是引入新老师的目的；加一个「状态无关常数策略」作对照后，某通道 lift 0.0265 里有 0.0260 来自对照、策略自身只贡献 0.0006。结论是在 420 步时域上离线手段无法评估行为差异较大的策略，严格重要性采样在该长度方差发散，判定必须靠闭环。它同时给出可复用的修正：以同域 BC 为零点对消估计器偏置（原始 Δ 约 −8.9/−10.6 几乎全是偏置，对消后全部方法落在 ±0.6 内）。

**对本项目最直接的提示**：代理 93% 对真对手 0–20% 不是「代理分数算错了」，而是代理面板和真对手面板根本不是同一个问题。上面四个项目的共同做法是**把评估面板、座位、对手是否见过、以及估计器偏置分别拆开记账**，而不是继续改代理分数的算法。

## 1. 候选总表（四指标 + 三档）

| 候选 | URL | star | 最后推送 | license | 依赖是否现代可跑 | 档位 |
|---|---|---:|---|---|---|---|
| meow-ai-arena（赛事与评分脚本） | https://github.com/chen-006/meow-ai-arena | 923 | 2026-12-17 | MIT | 是（Python 3.9+ 标准库即可重算榜单） | **可直接搬**（评分脚本）；赛事设计只能抄 |
| Ricochet-Tanks-RL | https://github.com/BotKnqP/Ricochet-Tanks-RL | 2 | 2026-07-02 | MIT | 是（numpy 1.26 / gymnasium 0.29 / SB3 2.3 / torch 2.3 / tensorboard 2.16） | **可直接搬**（评测门控脚本），但 2 star 维护弱 |
| VGC-Bench | https://github.com/cameronangliss/vgc-bench | 58 | 2026-07-25 | MIT | 是（Python 3.10–3.14，需本地起 pokemon-showdown） | **可直接搬**（评测方法）；训练代码只能抄设计 |
| OpenSpiel | https://github.com/google-deepmind/open_spiel | 5676 | 2026-12-17 | Apache-2.0 | 是（活跃维护，另附 JAX scale 框架） | **可直接搬**（Alpha-Rank / exploitability）；PSRO 训练只能抄设计 |
| RMUC-OfflineRL | https://github.com/Harkerbest/RMUC-OfflineRL | 86 | 2026-11-10 | README 写 MIT，API 显示 NOASSERTION（需看 LICENSE 文件确认） | 是（Python 3.10+ / PyTorch 2.1+） | **可直接搬**（奖励反演与偏置对消脚本）；数据不在仓内 |
| Jaxpot | https://github.com/bards-ai/Jaxpot | 37 | 2026-05-26 | MIT | 是（Python 3.12 / JAX 0.8 / Flax 0.12 / pgx 2.6） | **只能抄设计**（league + archive + BayesElo 评测结构），技术栈是 JAX 不是 PyTorch |
| AlphaStar（google-deepmind/alphastar） | https://github.com/google-deepmind/alphastar | 606 | 2022-09-08 | Apache-2.0 | 旧（Python 3.9 / Linux / Bazel + PySC2 C++）；且**只有离线 BC 与网络架构，没有 league 训练代码** | **思路可借，代码不可用**（league 部分） |
| TLeague | https://github.com/tencent-ailab/tleague | 8 | 2024-12-09 | MIT | 依赖无版本锁（gym / pyzmq / libtmux 等），文档极薄，大规模要 k8s | **只能抄设计**（league 角色划分） |
| Pipeline PSRO | https://github.com/JBLanier/pipeline-psro | 58 | 2024-08-30 | MIT | 否（Python 3.6.12 + tensorflow-gpu 1.13.1 + ray 0.8） | **思路可借，代码不可用** |
| MALib | https://github.com/sjtu-marl/malib | 557 | 2023-12-14 | MIT | 否（ray==1.13.0 / gym==0.23.0 / nashpy==0.0.21 / mujoco_py） | **思路可借，代码不可用** |
| learning-from-human-preferences | https://github.com/HumanCompatibleAI/learning-from-human-preferences | 31 | 2021-07-27 | MIT | 否（TF1 时代偏好学习） | **不适合**（依赖旧且领域不对口） |
| Motif | https://github.com/facebookresearch/motif | 137 | 2023-11-07 | NOASSERTION | 否（已 archived，NetHack + LLM 偏好奖励） | **不适合** |
| da03/implicit_chain_of_thought、zhenyi4/codi、InternLM/SIM-CoT | https://github.com/da03/implicit_chain_of_thought 等 | 152 / 114 / 219 | 2026-10-20 / 2025-12-15 / 2026-10-28 | 无 / 无 / Apache-2.0 | 是（LLM 语境） | **不适合**（LLM 思维链压缩，不是控制策略；且搜索蒸馏已列为失败路线） |

star 数只作弱信号：Ricochet-Tanks-RL 只有 2 star，但它是唯一在**同一个坦克决斗场景**里把「代理分数与真实强度不一致」完整走了一遍并留下可跑脚本的项目，因此仍列「可直接搬」；反过来 MALib 557 star 因依赖锁死在旧栈，归「代码不可用」。

## 2. 逐候选机制：怎么运作、靠什么生效、今天还成不成立

### 2.1 meow-ai-arena：把「一次评测」拆成可复现的全循环评分

来源：https://github.com/chen-006/meow-ai-arena （README：https://github.com/chen-006/meow-ai-arena/blob/main/README.md ；评分：https://github.com/chen-006/meow-ai-arena/blob/main/docs/scoring.md ；_version-evolution_：https://github.com/chen-006/meow-ai-arena/blob/main/docs/version-evolution.md ；第 13 期 2v2 训练赛：https://github.com/chen-006/meow-ai-arena/blob/main/soccer-train/README.md ）

这是本项目所在赛事的资料仓库，第 6 集是坦克 1v1，第 13 期是「150 分钟训练 2v2 足球 AI，把权重直接写进单文件 C++ 交卷」，与本项目「离线训练 → 单文件前向 ONNX → 线上验真」的约束几乎一一对应。

- **评分机制**：所有集都用 Bradley–Terry 把每局拆成两两比较拟合实力值；第 2、3 集刻度是 400 × log10(实力 / 基准实力)，不封顶。第 13 期联合 18,216 局（15,312 局正式 + 复用第 8 集 2,904 局）拟合成 21 方实力值，给 44 粒种子整块重抽样 1,000 次的 95% 区间，相邻两名区间含 0 判并列。复现脚本 `soccer-train/tournament/score.py` 只需 Python 3.9+ 标准库，实测约 90 秒跑完。
- **它靠什么生效**：把「谁最强」变成「在给定对手池和人数构成下的相对强度」，并明确写出「实力值依赖对手池和人数构成，换一个对手池重测数值也会变，只有同一张表内的分数可以互相比较」。每对交过手的选手额外加一局虚拟平局，避免全胜或全负时估计发散。
- **直接打中本项目痛点的证据**：`docs/version-evolution.md` 把每个模型的历史版本重放出来，固定对手池挑战，发现规则直观、反馈清晰的游戏（炸弹人）里强模型几乎单调变强、本地自测和真实强度一致；博弈性强、自测常是对自己或基准的游戏（夺旗、圈地）里几乎没人单调变强，多数人中途某版最强，交卷版常不是最强（Kimi 夺旗 −54、Qwen 夺旗 −49、Sol 圈地 −129）。单个历史版本误差约 ±40 到 ±70。这就是「代理分数在博弈性场景下不能预测真实强度」的开源实测记录。
- **还值得抄的一条**：第 13 期设 3 席手写对照组（不给 TPU、同样时间纯写 C++），和训练组、上届战队、三档内置陪练一起进全循环。手写组是检验「训练是否真的带来增益」的锚点——本项目目前缺的正是这样一个不依赖训练管线的参照。
- **条件是否还在**：仓库最后推送 2026-12-17，活跃；评分脚本是纯标准库，不依赖赛事基础设施。**可直接搬 `bt.py` / `score.py` 的 Bradley–Terry + bootstrap 逻辑**，但赛事的「每个模型只测一次」纪律要按本项目场景加局数。

### 2.2 Ricochet-Tanks-RL：同域完整走一遍「代理 ≠ 真实」

来源：https://github.com/BotKnqP/Ricochet-Tanks-RL
训练史：https://github.com/BotKnqP/Ricochet-Tanks-RL/blob/main/docs/TRAINING_HISTORY_en.md
排位赛：https://github.com/BotKnqP/Ricochet-Tanks-RL/blob/main/docs/LADDER.md

自制离线 2D 坦克决斗，obs 105 维、18 个离散动作、弹射弹道、缩圈、易伤增益。训练路线是 BC → DAgger → 自博弈 → 域随机化 league，与本项目高度同构，且它把踩过的坑全写下来了。

- **训练信号上真正区别于常规 PPO 的部分**：
  - BC 阶段发现「最大单点收益不是网络而是物理一致性」：训练桥的 `shell_decay` 与浏览器不一致时，同一个 clone 在真实物理下只有 14%，统一为标准后同一个 clone 变成 53%。这一条对本项目的 ONNX 逐帧对照有直接借鉴意义——先让仿真和验真环境物理/观测契约一致，再谈算法。
  - DAgger 阶段用**脚本对脚本矩阵**构造「专家地图」，每个对手找一个 ≥0.95 的克制专家；发现结构性蓝方先手优势。
  - 门控不是胜率：checkpoint 只在 **worst-case 对手也提升**（maximin gate）时才晋级；后来扩成多指标门控，①held-out 泛化 ②自伤率 ③对敌方增益的脆弱性 ④maximin 下限 ⑤固定脚本不退步，六条全过才封冠军。
  - 奖励刻意保持稀疏：胜负 ±1、命中 +0.35、自伤 −0.16、超时 −0.7，所有会改变最优解的塑形项（近身、切角、接近势、瞄准加成）全部设为 0.0；加这些项的后期实验把策略带偏，冠军不用它们。
- **评测上怎么暴露代理问题**：`LADDER.md` 用 6 个模型加 5 个脚本共 11 人做全循环，每对 120 局（蓝红各 60，相同种子）， Bradley–Terry 极大似然不动点 129 步收敛、6600 局。结果同一冠军：
  - 在 laika 家族面板上，蓝方 70.3%、模型第一、全场第三；
  - 在全场双座位榜上只有 Elo 967、排第六；对 laika 和 pro 的红方胜率直接是 0%；
  - `easy_laika` Elo 1101 高于冠军 967，但头对头冠军赢 53–47——这是 Elo 的非传递性/赛程强度，不是 bug；
  - `v15` Elo 仅略高于冠军，但头对头 85% 打爆冠军。
  - 项目自己的一句话结论：一张榜回答「综合多强」，另一张回答「当蓝方专打目标家族多强」，换面板才显形。
- **可复用度**：`requirements-rl.txt` 全部是现代库，`_ladder_worker.js` / `_ladder_rank.js` / `_ladder_run.sh` 可直接读改；只需把 JS 引擎换成自己的验真环境。**唯一顾虑是 2 star、无社区维护**，当作参考实现而非依赖。

### 2.3 VGC-Bench：把 seen/unseen 对手拆成两张表

来源：https://github.com/cameronangliss/vgc-bench （README：https://github.com/cameronangliss/vgc-bench/blob/main/README.md ）

- **训练信号**：提供 4 种 PSRO 算法（纯自博弈、fictitious play、double oracle、policy exploitation），可用 BC 输出初始化；评测用交叉对局矩阵、Alpha-Rank、以及分开的 performance test 与 generalization test。
- **评测机制**：每对 200 局，每个可训练 agent 跑 5 个独立种子（合计每对 1000 局）；performance test 对训练见过的 1/4/16/64 支队伍，generalization test 对 72 支从未见过的队伍。两张表结论不同：例如在 16 队设置里 BCDO 对见过的队只有 0.26，对没见过的队却是 0.625。也就是「在见过对手上强」和「在新对手上强」根本不相关。
- **条件是否还在**：最后推送 2026-07-25，MIT，Python 3.10–3.14，有 CI 和 Hugging Face 预训练权重，部署要本地起 pokemon-showdown。**评测脚本可搬，训练代码是宝可梦领域，只能抄 PSRO 的群体/元策略设计**。

### 2.4 OpenSpiel：把「胜率」换成可利用度与 Alpha-Rank

来源：https://github.com/google-deepmind/open_spiel
Alpha-Rank 文档：https://github.com/google-deepmind/open_spiel/blob/master/docs/alpha_rank.md

- **训练信号**：`open_spiel/python/algorithms/psro_v2/` 是 PSRO v2 的现代实现；框架内有 NFSP、double oracle 等一系列以「对群体的最优响应」为核心的算法，而非单策略自博弈。
- **评测**：exploitability / NashConv 衡量「一个策略被最优响应利用多少」；Alpha-Rank 从收益矩阵算 fixation probability 和平稳分布，给整个群体排序，能处理传递性 breakdown（A 胜 B、B 胜 C、C 胜 A 这种循环）。`open_spiel/python/egt/alpharank.py` 和示例可直接调用。
- **为什么对本项目有价值**：代理分数与真对手胜率不相关，本质上就是「在训练分布里最优、在分布外被利用」。exploitability 是这类问题的正式度量。代价是它需要博弈树或收益矩阵，坦克 2v2 只能用近似版本（拿 best-response 近似器对当前策略找利用者），无法直接照搬精确算法。**Alpha-Rank 可直接搬（给一组策略的两两胜率矩阵即可），PSRO 训练只能抄设计**。

### 2.5 RMUC-OfflineRL：同赛题的奖励反演与估计器偏置对消

来源：https://github.com/Harkerbest/RMUC-OfflineRL
README：https://github.com/Harkerbest/RMUC-OfflineRL/blob/main/README.md

RoboMaster 官方 613 场真实比赛日志的离线 RL 框架，IQL / BC / Decision Transformer 三种算法。与本项目同为 RoboMaster 系，且它把「离线指标能不能代表真实强度」这件事查到底。

- **胜率之外的训练信号**：`rm_rl/data/reward_model.py` 用逻辑回归从胜负反演奖励权重，AUC 0.976、准确率 0.918，13 个权重中 12 个符号与人工设定一致。唯一例外是「自身掉血」——数据显示与胜负近乎无关，据此把 `w_ego_hp` 从 1.5 下调到 0.2。这是用对局结果校验奖励函数，而不是直接把胜负当密集奖励。
- **评测的诚实结论**：FQE 的 Δ 绝对值几乎全是估计器偏置，不是策略质量；用同域 BC 作为零点对消后，IQL/DT 相对纯模仿没有可测增益（±0.6 内）。`win_alignment.py` 加「状态无关常数策略」对照后，发现某通道 lift 0.0265 中 0.0260 来自对照、策略自身只有 0.0006；工具默认同时打印 `ctrl_lift` 和 `excess`，只有 `excess` 可归因于策略。
- **最终判定**：在 420 步时域上用离线数据评估行为差异较大的策略，现有手段做不到，判定必须靠闭环。仓库把这条列为「计划：闭环仿真 + 在线 RL / 自博弈，获得可信胜率」。
- **条件是否还在**：最后推送 2026-11-10，Python 3.10+ / PyTorch 2.1+。比赛数据版权归 DJI，不在仓内，需自行从官方论坛获取；license 在 README 写 MIT 但 GitHub API 显示 NOASSERTION，商用或再分发前要看 LICENSE 原文确认。**奖励反演与对照消偏的脚本可直接搬**，但项目自己的结论是「离线判不了」，所以别指望靠它替代线上验真。

### 2.6 Jaxpot：现代栈里的 league + archive + 评测一体化

来源：https://github.com/bards-ai/Jaxpot
README：https://github.com/bards-ai/Jaxpot/blob/main/README.md
Go 评测：https://github.com/bards-ai/Jaxpot/blob/main/docs/go_evaluation.md

- **做法**：JAX + pgx 棋类环境的 PPO 自博弈框架，配置项里显式有 `league_num_envs` / `archive_num_envs` / `league_add_every` / `best_checkpoint_top_k`，即训练时就把历史版本和 league 对手作为独立环境混进去；评测配置单独一份（`config/eval/`），支持随机对手、baseline、league。
- **评测值得抄的一点**：`docs/go_evaluation.md` 给的是 Gomill 全循环 + BayesElo 的完整流程，明确把训练中「对随机对手的周期胜率」和赛后「round-robin Elo 排名」分开，后者给出带 ± 区间的 Rank 表（示例里 KataGo 237±263、Pachi 74±226 这种大区间本身就是「局数不够」的信号）。
- **档位判断**：依赖全部现代（Python 3.12 / JAX 0.8 / Flax 0.12 / pgx 2.6 / Hydra），代码可跑，但技术栈是 JAX，本项目 PyTorch PPO 搬不了代码；**抄的是「训练时按 league/archive 分环境 + 训练后 round-robin BayesElo + 区间」这套组织方式**。

### 2.7 AlphaStar / PSRO / TLeague：名字要对得上实际代码

- **AlphaStar**：https://github.com/google-deepmind/alphastar 。README 原文写得很清楚：提供的是网络架构和 `unplugged/` 下的离线 RL（以 BC 为代表）数据读取、训练、评测脚本，**「we have not provided any online RL training code」**。所以「AlphaStar  league 训练」只有论文（Nature 2019），没有官方开源实现。RLlib 曾有 league-based self-play 的实现 PR（https://github.com/ray-project/ray/pull/21356 ，2022 合入），但历史上有 revert 与后续迁移，当前版本可用性需实测，不能当作稳定依赖。判定：league 思路可借，官方代码不可用。
- **Pipeline PSRO**：https://github.com/JBLanier/pipeline-psro ，58 star、MIT，但 `environment.yml` 锁在 Python 3.6.12 + tensorflow-gpu 1.13.1 + ray 0.8。按四指标规则是典型「思路可借，代码不可用」——它的贡献是用 meta-solver 在策略池中求近似纳什、并把 PSRO 做成可扩展 pipeline。
- **TLeague**：https://github.com/tencent-ailab/tleague ，8 star、MIT，最后推送 2024-12-09。README 只有安装和单机示例入口，大规模建议 k8s。`setup.py` 依赖无版本锁。**它是少数真有 league 代码的框架**，但文档和维护强度低，只适合抄「main agent / exploiter / league 角色划分」的设计。
- **MALib**：https://github.com/sjtu-marl/malib ，557 star、MIT，但 `setup.py` 锁 `ray==1.13.0`、`gym==0.23.0`、`nashpy==0.0.21`、`mujoco_py`，最后推送 2023-12-14。population-based MARL 的思路可抄，代码在当前环境跑不起来。

## 3. 对 TankGo 的可执行建议（按依赖顺序）

按 research-workflow 的口径，给「排除表 + 唯一可行形态 + 依赖顺序」，不把候选清单本身当交付。

**已排除的路（不重复推荐）**：PPO+BC 拴绳、课程学习、对手池/PFSP、规则策略、搜索蒸馏、transformer/conformer、加容量加量，均按任务约束不再展开。本轮新排除：偏好学习/reward model 类仓库（依赖旧或不是领域）、隐式推理蒸馏（LLM 控制以外）、 Pipeline PSRO 与 MALib（依赖锁死）。

**唯一先在评测侧下手的形态**：本项目的症状是「本地代理 93% 对真对手 0–20%，真对手周期性调参」，这与训练信号的关系弱，与评测面板的关系强。四个开源项目的一致做法是把评测拆成四件事：①固定并公开对手池与座位；②seen 与 unseen 对手分开报；③多面板并列、报告排名会翻转这个事实本身；④离线指标只作线索，胜负判定走闭环。在这四件事做好之前换训练算法，无法区分「策略变强」和「面板变宽」。

**依赖顺序（为什么不能反）**：

1. **先固定验真面板与座位契约**：把线上真对手按参数族抽样成 held-out 集合，训练过程完全不接触；每个对手固定种子、蓝红各打相同局数。为什么先做：Ricochet 的冠军在双座位榜上红方对部分对手是 0%，不均衡的座位会把这个真实弱点整个藏起来。
2. **再换选模型门控**：把「代理胜率最高就导出」改成多维门控——held-out 泛化、maximin、至少一条与胜率正交的行为指标（如自伤率/无效开火率），全部满足才导出。为什么第二步：门控决定了导出的策略是谁，不改门控则后续任何训练改动都无法归因。
3. **然后改评分方式**：用 Bradley–Terry + block bootstrap 出区间替代单点胜率，多个面板并列出；引入至少一个不依赖训练管线的手写/规则锚点。为什么第三步：没有 Panel 与区间，就没法判断第 2 步的门控是否真的挑选出更强的策略。
4. **最后才考虑训练信号层**：若前三步显示策略确实在 held-out 上被周期性调参的对手利用，再引入 population 层思路（PSRO 式的 best-response 生成、Alpha-Rank 式群体排名、或从胜负反演奖励权重校验 shaping）。为什么放最后：这些都能提高上限，但都无法修复「测不准」本身；RMUC-OfflineRL 的结论就是离线/代理指标判不了，必须闭环。

**待决策项与代价**：

- 是否引入手写/规则锚点：代价是额外维护一条不共享训练管线的评测路径；收益是能区分「训练有效」和「评测 biased」。建议引入。
- 是否把 ONNX 前向与验真环境做物理一致性对账：Ricochet 的案例里这是 14% → 53% 的单点收益，代价低，优先做。
- 是否改用 population-based 训练：代价是需要维护对手生成器和额外的评测算力，建议等前三步证实「被利用」后再启动。

## 4. 翻盘判据

- 如果按新面板重测后真对手胜率仍与代理不相关，且多面板之间也不相关，那么问题不在评测面板而在策略本身的可利用性，此时重开训练信号层的评估（PSRO / exploitability 近似）。
- 如果 Bradley–Terry 区间宽到覆盖名次差（如 meow 第 13 期示例里 ±263 这种量级），说明局数不足，应先加对局数而不是改模型。
- 如果 Ricochet 式的多维门控在 held-out 上反而降低导出频率到无法接受，说明其中某条指标与真实目标冲突，需要重定权重，而不是放弃门控。

（本报告未涉及任何账号或凭据。）
