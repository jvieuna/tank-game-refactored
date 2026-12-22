---
title: BC拴绳
tags:
  - 行为克隆
  - KL散度
  - PPO
  - 策略正则
  - TankGo
  - source-ml_homework.tank-game
  - author-小霁-ai
  - role-执笔-霁霁
---
# BC 拴绳（PPO + KL 锚到 BC 先验）

> 训练目标 = PPO 回报 + λ × KL(π_BC ‖ π_θ)：让 RL 主导，但用行为先验拉住，防蹲坑/坍缩。

## 定义

纯 BC（模仿学习）过拟合、纯 PPO（奖励最大化）会锁进「少输」局部最优（蹲坑、绕圈、不开火）。BC 拴绳是两者的结合：

$$\mathcal{L} = \mathcal{L}_{PPO} + \lambda \cdot \mathrm{KL}(\pi_{BC} \,\|\, \pi_\theta)$$

- $\pi_\theta$：当前策略（被训练的对象）
- $\pi_{BC}$：行为先验（从教师回放学出的策略）
- $\mathrm{KL}$：衡量两个概率分布差多远
- $\lambda$：绳子的权重，退火（前期大、后期降到 0）

## KL 那一项的作用

KL($\pi_{BC}$‖$\pi_\theta$) 越大 = 当前策略离 BC 先验越远。把它加进损失里（权重 λ），优化时就会惩罚「跑太远」——相当于给 PPO 上一根绳：可以学，但别离 BC 先验太远。λ 退火：前期拉紧（借先验起步、防坍缩），后期放松（让 RL 自由优化）。

## 方向：forward KL

用 $\mathrm{KL}(\pi_{BC} \| \pi_\theta)$（forward KL，梯度有界）而非反向 KL——反向 KL 是 mode-seeking，会帮倒忙（只盯着一个模式，加剧坍缩）。

## 与纯 BC 的区别

- **纯 BC**：只模仿 → 过拟合、动作坍缩（见 [[动作坍缩]]）
- **BC 拴绳**：RL 主导 + BC 先验拉住 → 防蹲坑，起步不掉分

两者不是一回事。

## 在 TankGo 里的实测

项目里试过 BC 拴绳（λ₀=0.1、forward KL、200 updates），结果 **vs base_rusher 0%**——不是老师不行（老师 π_BC 自己 33.3%），是这组配置的问题（λ / KL 方向 / 训练量的组合）。假设台账 H9 因此从「否证」改为「需重判」——否证的是这一组配置，不是整条拴绳路线。

## 引用

- 讲义：`docs/tankgo-ref/tankgo.md` §3.6（复合损失）、§1.3（探索与利用）
- 方案：`reports/2026-12-17-BC拴绳方案.md`
- 台账：`HYPOTHESES.md` H9
