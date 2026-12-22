# 非平稳真实对手下的代理到真实验真迁移：近年学术方法论调研（2022–2026）

## 0. 结论置顶

本项目的现象——本地规则代理对手上胜率从 60% 涨到 93%，对周期性调参的真实教师队始终 0–20%，且代理分数与真对手表现不相关——在文献中有三个彼此独立、可叠加的解释机制：竞争过拟合导致自博弈指标失真、策略空间非传递性导致"对手池内胜率"不是全局强度、以及代理奖励过优化（Goodhart）导致优化代理分数本身损害真实目标。三者分别有对照实验的实证 [Territory Paint Wars, arXiv:2604.04983]、大规模锦标赛实证 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9] 和理论加实验 [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144] 支撑。

对"会周期性变化的真实强对手"，文献给出的不是"追上当前版本"而是"放弃单点最优、转向覆盖或最坏情况"的路线：非平稳对手下样本有效的学习在一般情况下被证明不可能 [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]，可学习的子类需要额外的一致性假设 [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]。因此纯前向 ONNX 策略的合理目标应是"对一族可能参数化的最坏情况稳健"，而不是"对某个固定强对手过拟合到 90%"。

在所有候选里，最贴合本项目部署契约（离线训练、纯前向导出、不能在线更新）的是**评测侧改造**与**训练侧分布/目标改造**两类，而不是需要在线对手建模或决策时搜索的方法；后者在 ICLR/NeurIPS 上有效，但要求历史观测输入或在线计算，与当前 `grid_v3` 固定观测加纯前向导出的契约冲突 [Towards Offline Opponent Modeling with In-context Learning, ICLR 2024; Opponent Modeling with In-context Search, NeurIPS 2024]。

---

## 1. 问题界定与证据分级

### 1.1 现象的操作定义

"代理分数涨、真对手胜率不涨"在文献中对应三个可区分的量：训练对手上的回报、留出代理对手上的胜率、以及真实部署对手上的胜率；三者可以在同一训练过程中朝不同方向变化 [Territory Paint Wars, arXiv:2604.04983]。自博弈胜率尤其不能当作泛化代理：协同适应的双方同步变强时，自博弈胜率长期停在 50% 附近，而留出对手胜率从 73.5% 跌到 21.6% [Territory Paint Wars, arXiv:2604.04983]。非传递博弈中不存在对全部合理对手都最优的单一策略，排名只在指定对手池和评测协议下有意义 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。

### 1.2 证据等级定义

- **【已验证有效】**：有对照实验、消融或跨环境/多种子验证，且论断直接落在所声称的机制上。
- **【理论提出】**：有证明或算法保证，实验仅为合成环境或次要佐证，或未在对抗对战场景验证。
- **【仅相关】**：跨领域机制借鉴、综述或背景工作，未在本任务设定（对抗游戏、离线 PPO、纯前向部署）下验证。

等级针对"该文献对本文某条论断的支撑强度"，不是对论文整体质量的评级。

---

## 2. 机制解释：为什么代理分数涨、真对手胜率不涨

### 2.1 竞争过拟合与自博弈指标盲区

【已验证有效】竞争性过拟合（competitive overfitting）指两个协同训练的 agent 互相针对对方当前策略形成高度专门化反制，自博弈表现稳定，但对分布外对手的泛化胜率崩塌 [Territory Paint Wars, arXiv:2604.04983]。该论文在一个 10×10 网格、250 步、对称零和环境中修复五类实现问题后观察到：留出随机对手胜率在第 8,000 集为 73.5%，第 12,000 集跌到 21.6%，而双方自博弈胜率全程接近 50% [Territory Paint Wars, arXiv:2604.04983]。作者把"自博弈指标看不出崩塌"列为独立发现，并建议任何自博弈训练都周期性对固定外部基线做评测 [Territory Paint Wars, arXiv:2604.04983]。论文同时给出 10 个种子的对照：20% 回合用均匀随机策略替换协同适应对手后，泛化胜率恢复到 77.1%±12.6%，且自博弈胜率与留出胜率的皮尔逊相关只有 r=0.47 [Territory Paint Wars, arXiv:2604.04983]。该证据来自单一最小环境且为预印本，外推到本项目需谨慎，但"监控指标与真实目标脱钩"的机制是直接的。

【已验证有效】MARL 对训练伙伴过拟合、评测时换个伙伴就退化，在 Melting Pot 上被系统性观察；Ranked Policy Memory 通过按回合回报保存历史策略、扩大训练交互的行为多样性，在未见伙伴上平均提升最高 402% [RPM: Generalizable Behaviors for Multi-Agent Reinforcement Learning, arXiv:2210.09646]。这说明"训练对手固定或过度同质"本身就能解释代理分数与真对手表现脱钩 [RPM: Generalizable Behaviors for Multi-Agent Reinforcement Learning, arXiv:2210.09646]。

【已验证有效】自博弈强策略对专门针对它训练的对抗策略会灾难性失败，且只针对一个对手做对抗训练只能得到对该对手的稳健性，换新对手仍然被利用 [Reducing Exploitability with Population Based Training, arXiv:2208.05083]。该文用"攻击者 exploiting 受害者所需的训练步数"度量稳健性，并发现稳健性与训练时对手群体规模相关 [Reducing Exploitability with Population Based Training, arXiv:2208.05083]。这条直接解释了"对手池试过但无效"的可能原因：池的规模不等于池的覆盖质量 [Reducing Exploitability with Population Based Training, arXiv:2208.05083]。

### 2.2 非传递性与对手池相对性

【已验证有效】在 54 个 agent、18 个原型、500 轮双循环赛、10 个种子的重复石头剪刀布基准中，换一套评测对手名单后排名显著变化（两套名单的 Spearman ρ=0.83），且两两收益矩阵中检出 134 个三循环 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。该研究由此得出"胜者随对手池组成变化"，并给出可在线计算的 regret certificate 作为审计信号 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。

【已验证有效】更早的多智能体基准用 43 个赛事条目（含故意次优者）同时报告平均回报与可利用度，发现多种 RL、在线学习和语言模型方法都能学到好的反制策略，但最终输给顶级 bot [Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196]。这说明"对池内多数对手胜率高"和"对强手胜率高"是两件事 [Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196]。

【已验证有效】PSRO 框架中的"策略多样性"并不自动等价于更接近纳什均衡；该文证明常见多样性指标更高的群体不保证更好的均衡近似，并提出改进后能保证更好均衡近似的指标与 PSD-PSRO 变体 [Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884]。在多个博弈上的实验显示 PSD-PSRO 产生显著更低可利用度的策略 [Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884]。这解释了"加了对手池/PFSP 仍不涨"的机制：多样性度量选错了，池可以更大但更没用 [Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884]。

【已验证有效】中国象棋上的实证分析表明，完备信息博弈同时存在传递与非传递成分；结合 MCTS 与 PSRO 近似纳什均衡的 JiangJun 在微信小程序上对人类玩家达到 99.41% 胜率，并用相对群体表现等指标验证其克服非传递性的效果 [JiangJun: Mastering Xiangqi by Tackling Non-Transitivity in Two-Player Zero-Sum Games, arXiv:2308.04719]。坦克对战属于同步、部分可观测的对抗游戏，非传递性只会更强，不会更弱 [JiangJun: Mastering Xiangqi by Tackling Non-Transitivity in Two-Player Zero-Sum Games, arXiv:2308.04719]。

【仅相关（窗口外背景，2018）】Nash averaging 指出 Elo 隐含传递性假设，在循环博弈中没有预测力，且复制多个自己能击败的 agent 就能抬高 Elo，因此提出对冗余自动不敏感的 Nash 平均 [Re-evaluating Evaluation, arXiv:1806.02643]。该工作早于 2022，仅作评测思想的背景引用 [Re-evaluating Evaluation, arXiv:1806.02643]。

### 2.3 代理奖励过优化（Goodhart）

【已验证有效】Goodhart's Law in RL 把奖励函数视为真实目标的代理，提出量化代理优化过度程度的方法，在多种环境与奖励设定上实证代理奖励上升导致真实目标下降，并给出 MDP 中的几何解释 [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144]。该文还提出可证明避免该陷阱的最优早停方法、相应遗憾界，以及真实奖励不确定时的最坏情况奖励训练法 [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144]。

【已验证有效】在固定的金标准奖励模型与代理奖励模型的合成设定中，随代理奖励被优化，金标准分数的变化呈可拟合的函数形式，且系数随奖励模型参数量平滑变化，并受数据集规模、策略规模和 KL 惩罚系数影响 [Scaling Laws for Reward Model Overoptimization, arXiv:2210.10760]。该结果直接对应"代理分数 60→93、真目标不动"的曲线形态 [Scaling Laws for Reward Model Overoptimization, arXiv:2210.10760]。

【已验证有效】Catastrophic Goodhart 研究证明：代理奖励误差轻尾时，放松 KL 约束的最优策略可以达到任意高真实效用；误差重尾时，某些策略能拿到任意高代理奖励却真实效用不高于基座模型 [Catastrophic Goodhart: regularizing RLHF with KL divergence does not mitigate heavy-tailed reward misspecification, arXiv:2407.14503]。该文实测所用奖励模型的尾部与轻尾一致，但指出现实应用中重尾普遍，因而 KL 正则不一定能防 reward hacking [Catastrophic Goodhart: regularizing RLHF with KL divergence does not mitigate heavy-tailed reward misspecification, arXiv:2407.14503]。这是本项目"PPO+KL 锚失败"最直接的机制解释，尽管其实验域是语言模型对齐 [Catastrophic Goodhart: regularizing RLHF with KL divergence does not mitigate heavy-tailed reward misspecification, arXiv:2407.14503]。

【已验证有效】Constrained RLHF 指出组合多个奖励模型时，各分量之间的相关性会改变过优化临界点，并提出用约束式 RL 加拉格朗日乘子动态加权，使每个奖励模型停在其仍有效代理的范围内 [Confronting Reward Model Overoptimization with Constrained RLHF, arXiv:2310.04373]。这是"KL 锚之外另一种约束形式"的参考，但同样来自语言模型域 [Confronting Reward Model Overoptimization with Constrained RLHF, arXiv:2310.04373]。

【仅相关】RL 评测基准的 Oracle Performance Gap（OPG）诊断显示：在 MATH、GSM8K、HeadQA、DeepScaler 上，RL 训练模型与直接在测试集上训练的 oracle 表现几乎相同，OPG 接近零，而 SFT 模型有明显 OPG [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。该文进一步按难度分层后发现，"平均分数相同"掩盖了跨难度迁移的非对称差异，并据此提出充分难度、均衡评测、分布稳健三条基准设计原则 [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。域是 LLM 推理，机制层面可借鉴 "聚合均分掩盖真实差异" [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。

### 2.4 训练—部署分布偏移与覆盖率

【已验证有效】Minimum Coverage Set（MCS）被定义为"对环境任意伙伴策略的最优响应策略集合"，该文证明稳健的即席协作 agent 需要模仿 MCS 中的策略，并指出以往基于启发式多样性的伙伴生成并不总能在所有协作问题上最大化稳健性 [Minimum Coverage Sets for Training Robust Ad Hoc Teamwork Agents, arXiv:2308.09595]。其 L-BRDiv 通过约束优化联合训练伙伴策略与近似 MCS 成员，在两类双人协作问题上优于当时最好方法，原因是优先发现 MCS 的不同成员而不是反复找到冗余策略 [Minimum Coverage Sets for Training Robust Ad Hoc Teamwork Agents, arXiv:2308.09595]。这条给出了"对手池该按什么标准建"的答案：按最优响应覆盖，而非按多样性分数 [Minimum Coverage Sets for Training Robust Ad Hoc Teamwork Agents, arXiv:2308.09595]。

【已验证有效】Off-dynamics RL 研究源域到目标域的动力学变化：只在源域用分布匹配修正奖励，只能保证源域行为像目标最优轨迹，不能保证部署到目标域后的性能 [Off-Dynamics Reinforcement Learning via Domain Adaptation and Reward Augmented Imitation, arXiv:2411.09891]。DARAIL 把奖励修正与生成对抗模仿结合，并给出动力学偏移温和假设下的误差界，在 off-dynamics 基准上优于纯奖励修正 [Off-Dynamics Reinforcement Learning via Domain Adaptation and Reward Augmented Imitation, arXiv:2411.09891]。本地代理对手与真实教师队的策略差异，在形式上就是训练—部署的动力学偏移 [Off-Dynamics Reinforcement Learning via Domain Adaptation and Reward Augmented Imitation, arXiv:2411.09891]。

【仅相关】机器人 sim-to-real 综述把迁移手段归为域适应、域随机化、逆动力学建模和元学习等，并指出模拟器不可避免的不完美导致仿真策略在真实世界表现不佳 [Transferring policy of deep reinforcement learning from simulation to reality for robotics, Nature Machine Intelligence 4:1077–1087, 2022]。这一"仿真—现实差距"结构与"代理对手—真对手差距"同构，但域不同 [Transferring policy of deep reinforcement learning from simulation to reality for robotics, Nature Machine Intelligence 4:1077–1087, 2022]。

【已验证有效】训练关卡采样方式同时造成过拟合与过泛化两种失败：内部表征与训练关卡集之间的互信息（MI）与实例过拟合相关，按价值损失自适应采样能降低 MI，而无监督环境设计（UED）虽更降 MI 却显著移动训练分布、导致过泛化和更差的零样本泛化 [How the level sampling process impacts zero-shot generalisation in deep reinforcement learning, arXiv:2310.03494]。该文提出 SSED 用变分自编码器生成关卡，在降 MI 的同时约束分布偏移 [How the level sampling process impacts zero-shot generalisation in deep reinforcement learning, arXiv:2310.03494]。这对"加训练量/换采样"为什么没用给出了机制解释 [How the level sampling process impacts zero-shot generalisation in deep reinforcement learning, arXiv:2310.03494]。

【已验证有效】探索策略本身影响泛化：在表格化上下文 MDP 中，探索有助于获得可用于未见环境的知识；基于 Q 值分布集成的 EDE 在 Procgen 和 Crafter 上达到当时最好的泛化表现 [On the Importance of Exploration for Generalization in Reinforcement Learning, arXiv:2306.05483]。这条说明"加容量/加训练量"不替代训练期行为覆盖 [On the Importance of Exploration for Generalization in Reinforcement Learning, arXiv:2306.05483]。

### 2.5 对手适应与非平稳的理论边界

【理论提出】在 learner 与可适应对手的马尔可夫博弈中，外部遗憾不适合作目标，应改用 policy regret；该文证明若对手无界记忆或非平稳，则样本有效学习不可能，即使对手有界记忆且平稳，在 learner 策略集指数大时仍然统计困难 [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]。可学习的条件是新提出的"一致自适应对手"（对相似策略反应相似），此时算法可达 √T policy regret [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]。周期性调参的教师队属于非平稳对手，因此"静态纯前向策略必胜"没有理论保证 [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]。

【理论提出】非平稳多智能体学习的黑箱方法在总变差 Δ 度量下，已知 Δ 时达到 Õ(Δ^{1/4}T^{3/4}) 遗憾，未知 Δ 时 Õ(Δ^{1/5}T^{4/5})，且可适用于一般和博弈、势博弈和马尔可夫博弈 [A Black-box Approach for Non-stationary Multi-agent Reinforcement Learning, arXiv:2306.07465]。该工作给出的是遗憾界而非"战胜某个对手"的保证 [A Black-box Approach for Non-stationary Multi-agent Reinforcement Learning, arXiv:2306.07465]。

【理论提出（窗口外背景，2020/2025）】非平稳 MDP 中允许奖励与转移随时间任意变化但总变差受预算约束，RestartQ-UCB 给出动态遗憾界 [Model-Free Non-Stationary RL: Near-Optimal Regret and Applications in Multi-Agent RL and Inventory Control, arXiv:2010.03161]。预印本 2020、期刊 2025，早于窗口，仅作理论背景 [Model-Free Non-Stationary RL: Near-Optimal Regret and Applications in Multi-Agent RL and Inventory Control, arXiv:2010.03161]。

### 2.6 强策略被对抗策略打到 20% 的机制

【已验证有效】对抗策略研究指出，已有工作能把超人级围棋 AI 的胜率压到约 20%，而 SUB-PLAY 进一步在攻击者只能部分观测的多智能体竞争环境下仍能生成对抗策略，用子博弈与子策略间共享转移缓解部分可观测性 [SUB-PLAY: Adversarial Policies against Partially Observed Multi-Agent Reinforcement Learning Systems, arXiv:2402.03741]。该文在三种部分观测限制下做了广泛评测，并可视化了对抗策略导致受害者策略网络激活显著改变 [SUB-PLAY: Adversarial Policies against Partially Observed Multi-Agent Reinforcement Learning Systems, arXiv:2402.03741]。这与本项目 0–20% 的量级吻合，提示真对手可能不是在"更强地按同一维度打"，而是在利用观测盲点 [SUB-PLAY: Adversarial Policies against Partially Observed Multi-Agent Reinforcement Learning Systems, arXiv:2402.03741]。

【已验证有效】广义攻击框架允许建模攻击者对 agent 的部分控制程度并调节状态分布偏移以产生更隐蔽的对抗策略，同时给出通过时间尺度分离的对抗训练、多项式收敛到最稳健受害者策略的可证明防御 [Rethinking Adversarial Policies: A Generalized Attack Formulation and Provable Defense in RL, arXiv:2305.17342]。Robosumo 实验显示同胜率下隐蔽性更高、防御后受害者更不易被利用 [Rethinking Adversarial Policies: A Generalized Attack Formulation and Provable Defense in RL, arXiv:2305.17342]。

【已验证有效】合作式 MARL 的鲁棒性测试框架 MARLSafe 覆盖奖励、状态、动作三个攻击面，用于部署前系统测试 [Towards Comprehensive Testing on the Robustness of Cooperative Multi-agent Reinforcement Learning, arXiv:2204.07932]。这提示"评测代理效度"不能只测胜率一个面 [Towards Comprehensive Testing on the Robustness of Cooperative Multi-agent Reinforcement Learning, arXiv:2204.07932]。

---

## 3. 训练侧方法论（超出 PPO+自博弈+对手池）

### 3.1 对手识别与决策时适应（与当前部署契约冲突，单列）

【已验证有效】TAO 定义离线对手建模问题，用预训练 Transformer 的上下文学习在部署时仅凭对手轨迹窗口自适应，理论上等价于对手建模中的贝叶斯后验采样并保证对手策略识别收敛，在稀疏/稠密奖励竞争环境中对未见对手快速适应 [Towards Offline Opponent Modeling with In-context Learning, ICLR 2024]。

【已验证有效】OMIS 用上下文学习预训练 actor、对手模仿器、critic 三个组件，测试时面对未知非平稳对手做决策时搜索来改进 actor，理论上给出对手识别收敛、泛化性质和搜索改进保证，在竞争、合作、混合环境中比基线更稳定 [Opponent Modeling with In-context Search, NeurIPS 2024]。

【已验证有效】HOP 分层推断对手目标并学习目标条件策略，再用 MCTS 选最优响应，在混合动机环境中对未见策略实现少样本适应 [Efficient Adaptation in Mixed-Motive Environments via Hierarchical Opponent Modeling and Planning, arXiv:2406.08002]。

【已验证有效 / 理论部分】OPS-DeMo 用动态误差衰减在线检测对手策略切换，维护假设对手策略库与预训练响应策略库，在 Predator-Prey 动态场景中优于 PPO 基线 [Adaptive Opponent Policy Detection in Multi-Agent MDPs: Real-Time Strategy Switch Identification Using Running Error Estimation, arXiv:2406.06500]。这是与"周期性调参"最直接对应的方法，但需要在线状态与额外输入 [Adaptive Opponent Policy Detection in Multi-Agent MDPs: Real-Time Strategy Switch Identification Using Running Error Estimation, arXiv:2406.06500]。

**契约判断**：以上四类都要求把对手历史写进观测、或在线搜索/更新，与 `grid_v3` 固定观测加纯前向 ONNX 导出的契约冲突，不应作为直接的线上方案；可作为训练期的对手生成器或诊断工具 [Towards Offline Opponent Modeling with In-context Learning, ICLR 2024; Opponent Modeling with In-context Search, NeurIPS 2024]。

### 3.2 最小覆盖集与最优响应覆盖

【已验证有效】MCS/L-BRDiv 把"对手池该长什么样"改写成"用最优响应覆盖伙伴策略空间"，明确优于按启发式多样性生成的池 [Minimum Coverage Sets for Training Robust Ad Hoc Teamwork Agents, arXiv:2308.09595]。

【已验证有效】Simplex NeuPL 用单个条件网络同时表示策略群体与对单纯形上任意混合的最优响应，在可解博弈中达到接近最优回报，并验证其在不确定性下的贝叶斯最优行为 [Simplex Neural Population Learning: Any-Mixture Bayes-Optimality in Symmetric Zero-sum Games, arXiv:2205.15879]。该文还指出"对任意混合做最优响应"本身是有效的战略探索辅助任务 [Simplex Neural Population Learning: Any-Mixture Bayes-Optimality in Symmetric Zero-sum Games, arXiv:2205.15879]。

【已验证有效】Self-Play PSRO 每轮向群体加入近似最优随机策略而非只加确定性最佳响应，在多个博弈中比 Anytime PSRO 收敛更快、迭代数更少 [Self-Play PSRO: Toward Optimal Populations in Two-Player Zero-Sum Games, arXiv:2207.06541]。

【已验证有效】NeuPL-JPSRO 面向 n 人一般和博弈，收敛到粗相关均衡，在 OpenSpiel 上用精确求解器严格验证经验收敛，并扩展到 MuJoCo 控制与 capture-the-flag [Neural Population Learning beyond Symmetric Zero-sum Games, arXiv:2401.05133]。

【仅相关（综述）】PSRO 综述把"策略探索问题"——如何以最小成本组装仍能代表原博弈的策略子集——列为核心开放问题 [Policy Space Response Oracles: A Survey, IJCAI 2024, doi:10.24963/ijcai.2024/880]；种群式 DRL 综述把 naive self-play、fictitious self-play、population-play、演化方法和 PSRO 家族归为同一框架，并指出多样性、可扩展性、适应性是其宣称优势 [A Survey on Population-Based Deep Reinforcement Learning, Mathematics 11(10):2234, 2023]。两篇都是综述背景，不构成本项目的新方案 [Policy Space Response Oracles: A Survey, IJCAI 2024, doi:10.24963/ijcai.2024/880; A Survey on Population-Based Deep Reinforcement Learning, Mathematics 11(10):2234, 2023]。

### 3.3 鲁棒 / minimax 训练

【已验证有效】ERNIE 证明在温和条件下存在 Lipschitz 且接近最优的策略，通过对状态观测和动作的对抗正则推动策略 Lipschitz 连续，把对抗正则重述为 Stackelberg 博弈以稳定训练，在交通灯控制和粒子环境上有效，并扩展到基于分布鲁棒优化的 mean-field MARL [Robust Multi-Agent Reinforcement Learning via Adversarial Regularization: Theoretical Foundation and Stable Algorithms, arXiv:2310.10810]。该框架针对噪声观测、变化的转移动力学和恶意动作，正是代理—真实差距的组成项 [Robust Multi-Agent Reinforcement Learning via Adversarial Regularization: Theoretical Foundation and Stable Algorithms, arXiv:2310.10810]。

【已验证有效】GRAD 把"时间上耦合的扰动"建模为部分可观测两人零和博弈并求近似均衡，在连续控制任务上比先前方法对多种攻击域更稳健 [Game-Theoretic Robust Reinforcement Learning Handles Temporally-Coupled Perturbations, arXiv:2307.12062]。周期性调参属于典型的时间耦合变化，比独立同分布噪声更难 [Game-Theoretic Robust Reinforcement Learning Handles Temporally-Coupled Perturbations, arXiv:2307.12062]。

【已验证有效】QARL 把对抗训练的目标从纳什均衡换成熵正则下的 Quantal Response Equilibrium，用温度调节对手理性程度并按课程逐步提高对手理性，在 MuJoCo 运动与导航任务上整体表现和稳健性优于 RARL 及近期基线 [Robust Adversarial Reinforcement Learning via Bounded Rationality Curricula, arXiv:2311.01642]。注意其课程是"对手理性度"，不是本项目已失败的任务难度课程 [Robust Adversarial Reinforcement Learning via Bounded Rationality Curricula, arXiv:2311.01642]。

【已验证有效】MAESTRO 把无监督环境设计扩展到双人对抗，联合生成环境与共同玩家上的对抗课程，在纳什均衡处给出 minimax-regret 保证，在离散与连续对抗游戏上超过强基线 [MAESTRO: Open-Ended Environment Design for Multi-Agent Reinforcement Learning, arXiv:2303.03376]。其关键洞察是共同玩家的强弱依赖环境特征，二者不能分别独立调度 [MAESTRO: Open-Ended Environment Design for Multi-Agent Reinforcement Learning, arXiv:2303.03376]。

### 3.4 分布鲁棒与 off-policy evaluation

【理论提出】Distributionally Robust RL 的统一建模框架以鲁棒 MDP 为核心，要求在对手造成的最坏分布偏移下取最优策略，系统分析信息结构（历史依赖、马尔可夫、时间齐次）与偏移约束（SA-/S-rectangularity）组合下动态规划原理是否存在，并为 DPP 失效情形构造反例 [On the Foundation of Distributionally Robust Reinforcement Learning, arXiv:2311.09018]。这套框架把"真实对手参数未知"显式写成不确定性集 [On the Foundation of Distributionally Robust Reinforcement Learning, arXiv:2311.09018]。

【理论提出】无模型分布鲁棒 RL 用多层蒙特卡洛处理全变差、卡方、KL 等不确定性集，给出样本复杂度与阈值机制 [Model-Free Robust Reinforcement Learning with Sample Complexity Analysis, arXiv:2406.17096]。相比基于模型的方法，这条更接近纯策略导出的训练形态 [Model-Free Robust Reinforcement Learning with Sample Complexity Analysis, arXiv:2406.17096]。

【仅相关（综述 / 估计器）】离线策略评估综述覆盖效率界、主流估计器及其统计性质 [A Review of Off-Policy Evaluation in Reinforcement Learning, arXiv:2212.06355]。OPERA 把多个 OPE 估计器按数据自适应混合，证明一致性，在医疗与机器人任务上能用于选出更高性能的策略 [OPERA: Automatic Offline Policy Evaluation with Re-weighted Aggregates of Multiple Estimators, arXiv:2405.17708]。弱分布重叠下的双重稳健估计研究重新审视了目标策略与采数策略稳态分布必须有界比值这一强假设 [Off-Policy Evaluation in Markov Decision Processes under Weak Distributional Overlap, arXiv:2402.08201]。三者共同点是：用留出对局数据估计新策略的真目标表现，而不是用训练对手的胜率代替 [A Review of Off-Policy Evaluation in Reinforcement Learning, arXiv:2212.06355; OPERA: Automatic Offline Policy Evaluation with Re-weighted Aggregates of Multiple Estimators, arXiv:2405.17708; Off-Policy Evaluation in Markov Decision Processes under Weak Distributional Overlap, arXiv:2402.08201]。对本项目的可用性取决于是否留存了足够覆盖真实教师队行为的对局日志 [A Review of Off-Policy Evaluation in Reinforcement Learning, arXiv:2212.06355]。

---

## 4. 评测侧方法论：代理效度怎么验

【已验证有效（跨领域）】OPG 用"直接在测试分布上训练的模型表现"减"在训练集上训练的模型在同一测试集的表现"，作为基准判别力的诊断；RL 模型 OPG 近零而 SFT 模型有明显 OPG，说明近天花板的代理分数不能区分真实泛化 [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。按难度分层后差异重新显现，说明聚合均分掩盖了结构性差异 [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。

【已验证有效】43 条目 RPS 基准建议同时报告平均回报与可利用度，并包含故意次优条目作为对照 [Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196]。54 agent、10 种子的后续基准用 Spearman 相关与三循环枚举量化"换池就换排名"，并给出可在线计算的 regret certificate [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。这两条给出本项目评测改造的具体形态：固定外部基线 + 群体均分 + 可利用度 + 换池稳定性，而不是单一本地代理胜率 [Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196; Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。

【已验证有效】Goodhart's Law in RL 的最优早停方法给出可证明避免代理过优化的手段和 regret 界 [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144]。该方法要求能同时观测代理目标和真实目标，因此在本项目里等价于"用真对手胜率做早停信号而非训练信号" [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144]。

【仅相关（背景）】Nash averaging 对评测中的冗余自动不敏感，且 mElo 能处理循环交互 [Re-evaluating Evaluation, arXiv:1806.02643]。窗口外，仅作为群体评测的思想来源 [Re-evaluating Evaluation, arXiv:1806.02643]。

---

## 5. 对已知失败路线的机制解释（不是新推荐）

| 已失败路线 | 文献给出的机制 | 为什么不作为新推荐 |
|---|---|---|
| PPO+KL 锚 | 重尾代理误差下 KL 正则不能防高代理奖励、零真实效用 [Catastrophic Goodhart, arXiv:2407.14503] | 机制解释成立，但同族约束已被试过；只有当能测出教师队代理误差的尾部分布时才值得重开 [Catastrophic Goodhart, arXiv:2407.14503] |
| BC 拴绳 | 行为克隆把策略拴在覆盖不足的数据上；稳健性要求覆盖 MCS 中的最优响应 [Minimum Coverage Sets, arXiv:2308.09595] | 数据覆盖问题未解决，换约束形式不改善覆盖 [Minimum Coverage Sets, arXiv:2308.09595] |
| 课程学习 | 自适应关卡采样可同时降低实例过拟合却造成过泛化、分布偏移 [How the level sampling process impacts zero-shot generalisation, arXiv:2310.03494] | 已失败，且窗口内文献提示课程调度本身有两类失败 [How the level sampling process impacts zero-shot generalisation, arXiv:2310.03494] |
| 对手池 / PFSP | 池规模与稳健性相关但不是充分条件；启发式多样性不保证更接近均衡 [Reducing Exploitability with Population Based Training, arXiv:2208.05083; Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884] | 不重复推荐"加池"；若要重做，判据须换成最优响应覆盖或可利用度 [Minimum Coverage Sets, arXiv:2308.09595; Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884] |
| 规则策略 | 固定规则是策略空间中的一个点，无法覆盖周期变化 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9] | 与"覆盖一族参数化"的目标直接冲突 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9] |
| 搜索蒸馏 | 在线对手建模类工作靠决策时搜索获得改进，蒸馏掉搜索会丢掉改进保证 [Opponent Modeling with In-context Search, NeurIPS 2024] | 已失败；保留搜索与纯前向 ONNX 契约冲突 [Opponent Modeling with In-context Search, NeurIPS 2024] |
| 架构变换 | 短上下文对抗博弈中 transformer 未超过调好的循环基线 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9] | 与"架构不是瓶颈"一致 [Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9] |
| 加容量 / 加训练量 | 持续训练可使留出胜率从 73.5% 跌到 21.6% 而自博弈指标无警示 [Territory Paint Wars, arXiv:2604.04983]；AlphaZero 的强度随参数幂律增长的前提是未被算力瓶颈限制 [Scaling Laws for a Multi-Agent Reinforcement Learning Model, arXiv:2210.00849] | 不是单调收益，且强度是相对对手池的 [Scaling Laws for a Multi-Agent Reinforcement Learning Model, arXiv:2210.00849] |

---

## 6. 哪些可能对本项目有用、为什么

以下判断按"是否能在纯前向 ONNX 契约下落地"排序。证据级指该方向本身的证据，不是对本项目成功的保证。

### P0：评测改造（不改部署，只改训练期判断标准）

1. **周期性固定外部基线评测 + 早停**。理由：竞争过拟合的核心症状是自博弈/代理分数在真泛化崩塌时无警示，唯一被验证的监测手段是定期对固定外部对手评测 [Territory Paint Wars, arXiv:2604.04983]；Goodhart 框架给出以真实目标早停的理论依据 [Goodhart's Law in Reinforcement Learning, arXiv:2310.09144]。证据级：已验证有效（单环境）+ 理论提出。代价：需要一个稳定、版本冻结的真对手评测入口与统计置信区间。
2. **把单一胜率换成群体评测：平均回报 + 可利用度 + 换池稳定性**。理由：非传递博弈中排名随对手池改变，含故意次优者的基准用双指标才不误导 [Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196; Population-dependent agent performance in non-transitive games, doi:10.1038/s41598-026-55417-9]。证据级：已验证有效。代价：需要多套评测对手与双循环赛量级的对局数。
3. **OPG 式诊断：比较"用代理训练"与"用真实教师队数据/权重训练"的上界**。理由：OPG 近零意味着代理基准没有判别力，能解释 93% 代理分与 0–20% 真分并存 [Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods?, arXiv:2510.10541]。证据级：仅相关（LLM 域）。代价：需要真实教师队的合法评测数据；拿不到就只能做定性版本。

### P1：训练目标改造（仍导出纯前向，但训练分布/目标变了）

4. **按最优响应覆盖建对手集，替代按多样性建池**。理由：启发式多样性不保证均衡近似，MCS 明确要求覆盖对任意伙伴的最优响应 [Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884; Minimum Coverage Sets, arXiv:2308.09595]。这是对"对手池试过无效"的针对性修正，而不是重复推荐同一路线。证据级：已验证有效。代价：需要能生成/保存不同策略点并估计其最优响应关系。
5. **分布鲁棒 / 时间耦合扰动下的最坏情况训练**。理由：非平稳对手下样本有效学习一般不可能 [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]，因此目标应改为在一族参数化上取最坏情况性能；GRAD 明确处理时间耦合扰动 [Game-Theoretic Robust Reinforcement Learning Handles Temporally-Coupled Perturbations, arXiv:2307.12062]，DRRL 提供不确定性集的形式化 [On the Foundation of Distributionally Robust Reinforcement Learning, arXiv:2311.09018]。证据级：理论提出 + 连续控制实证。代价：训练更慢，可能需要缩小可解的不确定性集。
6. **Lipschitz / 对抗正则作为稳健性约束**。理由：ERNIE 给出控制策略 Lipschitz 常数可带来对噪声观测、变化动力学和恶意动作的稳健性，并有交通灯与粒子环境验证 [Robust Multi-Agent Reinforcement Learning via Adversarial Regularization: Theoretical Foundation and Stable Algorithms, arXiv:2310.10810]。证据级：已验证有效。代价：可能引入训练不稳定，论文用 Stackelberg 重述缓解 [Robust Multi-Agent Reinforcement Learning via Adversarial Regularization: Theoretical Foundation and Stable Algorithms, arXiv:2310.10810]。
7. **OPE 用作离线模型选择**。理由：若留有真实教师队对局日志，可用 OPE 估计候选策略在目标分布上的表现而不必线上试错，OPERA 提供多估计器自适应混合 [OPERA: Automatic Offline Policy Evaluation with Re-weighted Aggregates of Multiple Estimators, arXiv:2405.17708; A Review of Off-Policy Evaluation in Reinforcement Learning, arXiv:2212.06355]。证据级：仅相关（估计器本身已验证，用于本任务是迁移）。代价：强重叠假设可能不成立 [Off-Policy Evaluation in Markov Decision Processes under Weak Distributional Overlap, arXiv:2402.08201]。

### P2：需要改观测契约或在线计算，当前不建议直接落地

8. 对手切换检测与响应策略库 [Adaptive Opponent Policy Detection in Multi-Agent MDPs: Real-Time Strategy Switch Identification Using Running Error Estimation, arXiv:2406.06500]、离线对手建模上下文自适应 [Towards Offline Opponent Modeling with In-context Learning, ICLR 2024]、决策时搜索 [Opponent Modeling with In-context Search, NeurIPS 2024]、分层目标推断 [Efficient Adaptation in Mixed-Motive Environments via Hierarchical Opponent Modeling and Planning, arXiv:2406.08002]。四条在与"周期性调参对手"的匹配度上最高，但都要求历史输入或在线搜索，与 `grid_v3` 固定观测加纯前向 ONNX 冲突；建议只作为训练期对手生成器或诊断基线。证据级：已验证有效（各自域内）。

### 一句话总判断

最值得先做的是第 1 和第 2 项：它们不改 ONNX 契约、直接针对"代理分数与真对手不相关"这个症状，且有同形态实证 [Territory Paint Wars, arXiv:2604.04983; Population-based Evaluation in Repeated Rock-Paper-Scissors as a Benchmark for Multiagent Reinforcement Learning, arXiv:2303.03196]。若外部基线显示真有竞争过拟合，再做第 4 项把对手池判据换成最优响应覆盖 [Minimum Coverage Sets, arXiv:2308.09595; Policy Space Diversity for Non-Transitive Games, arXiv:2306.16884]。在理论层面接受第 5 项的限制：对周期性变化的对手，目标应从"追上"改为"覆盖最坏情况" [Learning in Markov Games with Adaptive Adversaries, arXiv:2411.00707]。

---

## 7. 证据等级汇总

| 等级 | 文献（arXiv id / DOI / URL） | 支撑的论断 |
|---|---|---|
| 已验证有效 | Territory Paint Wars (arXiv:2604.04983) | 竞争过拟合、自博弈指标盲区、固定基线监测 |
| 已验证有效 | Goodhart's Law in RL (arXiv:2310.09144) | 代理过优化、几何解释、早停 |
| 已验证有效 | Scaling Laws for Reward Model Overoptimization (arXiv:2210.10760) | 代理分数与金标准分数脱钩的曲线 |
| 已验证有效 | Catastrophic Goodhart (arXiv:2407.14503) | KL 锚在重尾误差下无效 |
| 已验证有效 | Confronting Reward Model Overoptimization with Constrained RLHF (arXiv:2310.04373) | 约束式替代 KL |
| 已验证有效 | Reducing Exploitability with PBT (arXiv:2208.05083) | 单对手对抗训练不泛化、池规模相关 |
| 已验证有效 | RPM (arXiv:2210.09646) | 训练伙伴同质导致过拟合 |
| 已验证有效 | Minimum Coverage Sets (arXiv:2308.09595) | MCS 优于启发式多样性 |
| 已验证有效 | Policy Space Diversity for Non-Transitive Games (arXiv:2306.16884) | 多样性指标不等于均衡近似 |
| 已验证有效 | Population-based Evaluation in RPS (arXiv:2303.03196) | 平均回报+可利用度双指标 |
| 已验证有效 | Population-dependent agent performance in non-transitive games (doi:10.1038/s41598-026-55417-9) | 换池换排名、三循环 |
| 已验证有效 | JiangJun (arXiv:2308.04719) | 完备信息博弈中的非传递性 |
| 已验证有效 | How the level sampling process impacts ZSG (arXiv:2310.03494) | 过拟合/过泛化两失败 |
| 已验证有效 | On the Importance of Exploration for Generalization (arXiv:2306.05483) | 探索影响泛化 |
| 已验证有效 | Simplex NeuPL (arXiv:2205.15879) | 任意混合最优响应 |
| 已验证有效 | Self-Play PSRO (arXiv:2207.06541) | 随机策略加速群体收敛 |
| 已验证有效 | NeuPL-JPSRO (arXiv:2401.05133) | 一般和博弈群体收敛 |
| 已验证有效 | ERNIE (arXiv:2310.10810) | Lipschitz 稳健性 |
| 已验证有效 | GRAD (arXiv:2307.12062) | 时间耦合扰动稳健性 |
| 已验证有效 | QARL (arXiv:2311.01642) | 对手理性课程 |
| 已验证有效 | MAESTRO (arXiv:2303.03376) | 环境×共同玩家联合课程 |
| 已验证有效 | DARAIL (arXiv:2411.09891) | off-dynamics 迁移 |
| 已验证有效 | SUB-PLAY (arXiv:2402.03741) | 部分观测对抗策略 |
| 已验证有效 | Rethinking Adversarial Policies (arXiv:2305.17342) | 隐蔽对抗策略与可证明防御 |
| 已验证有效 | MARLSafe (arXiv:2204.07932) | 多攻击面鲁棒性测试 |
| 已验证有效 | TAO (ICLR 2024) | 离线对手建模与上下文自适应 |
| 已验证有效 | OMIS (NeurIPS 2024) | 非平稳对手的决策时搜索 |
| 已验证有效 | HOP (arXiv:2406.08002) | 少样本对手适应 |
| 已验证有效 | OPS-DeMo (arXiv:2406.06500) | 策略切换在线检测 |
| 理论提出 | Learning in Markov Games with Adaptive Adversaries (arXiv:2411.00707) | 非平稳对手下不可学性 |
| 理论提出 | A Black-box Approach for Non-stationary MARL (arXiv:2306.07465) | 非平稳遗憾界 |
| 理论提出 | On the Foundation of DRRL (arXiv:2311.09018) | 鲁棒 MDP 与 DPP |
| 理论提出 | Model-Free Robust RL (arXiv:2406.17096) | 无模型分布鲁棒样本复杂度 |
| 仅相关 | Rethinking RL Evaluation (arXiv:2510.10541) | OPG、聚合均分掩盖差异（LLM 域） |
| 仅相关 | Transferring policy of DRL from simulation to reality (Nature Mach Intell 2022) | sim-to-real 差距同构 |
| 仅相关 | A Review of Off-Policy Evaluation (arXiv:2212.06355) / OPERA (arXiv:2405.17708) / Weak Overlap (arXiv:2402.08201) | 离线评估候选策略 |
| 仅相关（窗口外） | Re-evaluating Evaluation (arXiv:1806.02643) | Nash 平均、mElo |
| 仅相关（窗口外） | Model-Free Non-Stationary RL (arXiv:2010.03161) | 非平稳 MDP 动态遗憾 |
| 仅相关（综述） | PSRO Survey (IJCAI 2024, doi:10.24963/ijcai.2024/880) / Population-Based DRL Survey (Mathematics 11:2234, 2023) | 策略探索与种群式训练背景 |

---

## 8. 参考来源（URL）

1. Territory Paint Wars: Diagnosing and Mitigating Failure Modes in Competitive Multi-Agent PPO — https://arxiv.org/abs/2604.04983
2. Rethinking RL Evaluation: Can Benchmarks Truly Reveal Failures of RL Methods? — https://arxiv.org/abs/2510.10541
3. Goodhart's Law in Reinforcement Learning — https://arxiv.org/abs/2310.09144
4. Scaling Laws for Reward Model Overoptimization — https://arxiv.org/abs/2210.10760
5. Catastrophic Goodhart — https://arxiv.org/abs/2407.14503
6. Confronting Reward Model Overoptimization with Constrained RLHF — https://arxiv.org/abs/2310.04373
7. Reducing Exploitability with Population Based Training — https://arxiv.org/abs/2208.05083
8. RPM: Generalizable Behaviors for Multi-Agent Reinforcement Learning — https://arxiv.org/abs/2210.09646
9. A Black-box Approach for Non-stationary Multi-agent Reinforcement Learning — https://arxiv.org/abs/2306.07465
10. Learning in Markov Games with Adaptive Adversaries — https://arxiv.org/abs/2411.00707
11. Policy Space Diversity for Non-Transitive Games — https://arxiv.org/abs/2306.16884
12. JiangJun: Mastering Xiangqi by Tackling Non-Transitivity — https://arxiv.org/abs/2308.04719
13. Population-based Evaluation in Repeated Rock-Paper-Scissors — https://arxiv.org/abs/2303.03196
14. Population-dependent agent performance in non-transitive games — https://www.nature.com/articles/s41598-026-55417-9
15. Minimum Coverage Sets for Training Robust Ad Hoc Teamwork Agents — https://arxiv.org/abs/2308.09595
16. Off-Dynamics RL via Domain Adaptation and Reward Augmented Imitation — https://arxiv.org/abs/2411.09891
17. How the level sampling process impacts zero-shot generalisation — https://arxiv.org/abs/2310.03494
18. On the Importance of Exploration for Generalization in RL — https://arxiv.org/abs/2306.05483
19. Adaptive Opponent Policy Detection in Multi-Agent MDPs — https://arxiv.org/abs/2406.06500
20. Efficient Adaptation in Mixed-Motive Environments via HOP — https://arxiv.org/abs/2406.08002
21. Towards Offline Opponent Modeling with In-context Learning — https://proceedings.iclr.cc/paper_files/paper/2024/hash/a1d04870cf83a0f29819d66f1dfdbfcb-Abstract-Conference.html
22. Opponent Modeling with In-context Search — https://proceedings.neurips.cc/paper_files/paper/2024/hash/710445227fa8c1b6a9ceada902dd4741-Abstract-Conference.html
23. Simplex Neural Population Learning — https://arxiv.org/abs/2205.15879
24. Self-Play PSRO — https://arxiv.org/abs/2207.06541
25. Neural Population Learning beyond Symmetric Zero-sum Games — https://arxiv.org/abs/2401.05133
26. Robust Multi-Agent RL via Adversarial Regularization (ERNIE) — https://arxiv.org/abs/2310.10810
27. Game-Theoretic Robust RL Handles Temporally-Coupled Perturbations (GRAD) — https://arxiv.org/abs/2307.12062
28. Robust Adversarial RL via Bounded Rationality Curricula (QARL) — https://arxiv.org/abs/2311.01642
29. MAESTRO — https://arxiv.org/abs/2303.03376
30. On the Foundation of Distributionally Robust RL — https://arxiv.org/abs/2311.09018
31. Model-Free Robust RL with Sample Complexity Analysis — https://arxiv.org/abs/2406.17096
32. A Review of Off-Policy Evaluation in RL — https://arxiv.org/abs/2212.06355
33. OPERA — https://arxiv.org/abs/2405.17708
34. Off-Policy Evaluation under Weak Distributional Overlap — https://arxiv.org/abs/2402.08201
35. SUB-PLAY — https://arxiv.org/abs/2402.03741
36. Rethinking Adversarial Policies — https://arxiv.org/abs/2305.17342
37. Towards Comprehensive Testing on the Robustness of Cooperative MARL — https://arxiv.org/abs/2204.07932
38. Transferring policy of deep RL from simulation to reality for robotics — https://www.nature.com/articles/s42256-022-00573-6
39. Re-evaluating Evaluation — https://arxiv.org/abs/1806.02643
40. Model-Free Non-Stationary RL — https://arxiv.org/abs/2010.03161
41. Policy Space Response Oracles: A Survey — https://doi.org/10.24963/ijcai.2024/880
42. A Survey on Population-Based Deep Reinforcement Learning — https://www.mdpi.com/2227-7390/11/10/2234
43. Scaling Laws for a Multi-Agent Reinforcement Learning Model — https://arxiv.org/abs/2210.00849
44. A Survey of Zero-shot Generalisation in Deep RL — https://arxiv.org/abs/2111.09794
