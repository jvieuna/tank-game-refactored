# V12Ln1-1 · 顶层陪练蒸馏（线上顶层选手 → 陪练对手集）

- **任务号**：V12Ln1-1
- **执行者**：dev-coder-x
- **优先级**：高
- **计算资源**：本机 CPU（用户 2026-12-22 授权可用本机）
- **性质**：只读 collector + 本地蒸馏，不碰线上账号、不上传、不打对局

## 背景

阿哲 2026-12-22 开 V12：把线上最顶层选手蒸馏成**陪练对手集**，同时把顶层所克制的中层也蒸馏下来；最终训一个"能打顶层 + 不失中层克制"的成品。

> ⚠ **核心认知**：蒸馏产物是**陪练，不是成品**。Ln4 已证：蒸 `ab3f71d94118` 得到的 `ab3f_distill_bc` 对真教师 48.0% < 原身 64.9%；L8-2 证明 `mixed_bc` 是池内三层真强。**本卡只产陪练对手，不声称能打赢原身。**

**命名强制 CONVENTIONS §3c**：`<role>_<src_sha12>[_<variant>]` → `opponent_<src_sha12>_bc`。sha12 进名，角色不写强弱，别名记台账。

## 顶层目标清单（派卡人已从 collector 实测）

| 角色 | sha12 | 依据 |
|---|---|---|
| 教师 | `e8c466b27e36` | 线上教师当前 sha，Ln5 加权占据度 #1（15.54，克 41 个） |
| 未来道具 A | `75d79f980cc2` | 未来道具当前主 sha，Ln5 #2（in_deg 0，克 17 个） |
| 未来道具 B | `ddcfc0990d7b` | 未来道具旧 sha，Ln5 #3（in_deg 0，克 15 个） |
| 顶层擂主 | `dc75b2d2a362` | Ln5 #4（in_deg 0，克 16 个） |
| 顶层擂主 | `5bb5669fb483` | Ln5 #5（in_deg 0，克 16 个） |
| 打老师冠军 | `19ce75dc7ad2` | 对教师 **327/496 = 65.9% CI[0.616,0.700]**（n=506，大样本第一） |
| 打老师亚军的蒸馏源 | `ab3f71d94118` | 对教师 **886/1365 = 64.9% CI[0.623,0.674]**（n=1381） |

> 教师胜率天花板：collector 9,459 场教师对局，点估计>75% 的 21 个 sha 全 n≤20、CI 下界全 ≤0.699；n>100 最高 65.9%。结果在 `~/tankgo/server-agent/workspace/teacher75.json`。

## 步骤

### 1. 可用性预检（ABORT 条件）
- 只读 `collector.db`（`mode=ro`），对每个目标 sha 统计：带 `last_action` 的 replay 场数、样本数、对手 team/sha 分布、时间跨度
- 写 `work/v12_opponent_distill/funnel_report.json`（每 sha 一行）
- **门槛 n≥20 场带 last_action**；不足的 sha 标"数据不足"跳过，不硬凑——如实报告哪些没蒸馏成

### 2. 蒸馏（复用现成管线，不重写）
- 取目标 sha 侧的 `last_action` 作标签，obs 旋转/口径**逐字复制** `work/distill_ab3f/scripts/export_bc_ab3f.py` 或 `work/v10ln1/scripts/export_bc_mixed.py`（绝不自己重写旋转函数，CONVENTIONS §7 硬规则）
- 静态质量门 + `每对手≤30%` cap 按 CONVENTIONS §3b（专精模型 >90% 单一对手时豁免并写明理由）
- 每个目标独立训练一份 BC（CPU、seed42、match-group 95/5 split），导出合规 ONNX：`grid_v3 [B,22,15,15]→[B,7]`、opset17、无 Loop/Scan/If、<10MB
- 门禁按项目标准 `ws<1e-4 and mm==0`（出处 `work/distill_ab3f/scripts/gate.py:92`），**不许设 tol=0**

### 3. 命名与登记
- 输出文件名严格 `opponent_<src_sha12>_bc.onnx`（如 `opponent_19ce75dc7ad2_bc.onnx`）
- 落 `work/v12_opponent_distill/models/`，每份记完整 sha256 + 来源 sha + 别名（若有）
- 写 `work/v12_opponent_distill/registry.json`：规范名 / sha256 / 源 sha / 别名 / 漏斗数字 / val_acc / 门禁结果

### 4. 报告
`reports/2026-12-22-V12Ln1-1-顶层陪练蒸馏.md`：
- 7 个目标逐一：带 last_action 场数 / 样本数 / 漏斗 / val_acc / 合规门禁 / 产物 sha256
- 数据不足或失败的如实报
- **明确声明**：这是陪练对手集，保真度（val_acc）不等于能打赢原身
- 红线核对

## 硬约束

1. **只读 collector.db**（`file:...?mode=ro`），不写库、不改 collector、不重启进程。
2. **不碰线上账号**：不登录、不上传、不打对局、不碰 714/714a/714b/封存号。
3. **命名强制 CONVENTIONS §3c**：`opponent_<src_sha12>_bc`，sha12 进名，不写强弱。
4. **不改源码**：复用现成导出/训练脚本，新脚本放 `work/v12_opponent_distill/`。
5. **门禁按项目标准 tol=1e-4**，不许设 0；旋转函数逐字复制，不自己重写。
6. **数字带出处**（哪份 json / 哪条记录 / n）。
7. 负结果也算结论：数据不足就跳过并报，不硬凑样本。

## 交接摘要

```
1. 7 个目标可用性: __ 个达标(n>=20), __ 个数据不足
2. 成功蒸馏: __ 个，文件名逐个列出
3. 每份 val_acc + 门禁 pass/fail + sha256
4. 别名与规范名对账
5. 漏斗与 cap 豁免说明
6. 产物路径
7. 异常/偏离
```
