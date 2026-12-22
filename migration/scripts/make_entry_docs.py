#!/usr/bin/env python3
"""生成 tank-game-refactored 的入口文档与 .gitignore"""
import os, json, hashlib
from pathlib import Path

DST = Path(r"tank-game-refactored")

# ---------- .gitignore ----------
GITIGNORE = """# ---- 凭据与私密 ----
*.pem
*.key
*.secret.json
.secrets/
secrets/
.env
.env.*
monitor/.secret.json
*.credentials.json

# ---- 大体积可重建数据 ----
data/
train/
work/**/replays/
work/**/data/
work/**/*.npz
work/**/*.npy
work/**/*.pt
work/**/*.gz
work/**/ring65/
kanban_*_scratch/
scratch_*/

# ---- 运行产物 ----
*.log
*.pid
*.err
__pycache__/
*.pyc
.pytest_cache/
.venv/
venv/
node_modules/

# ---- 本机路径 ----
.DS_Store
Thumbs.db
"""

# ---------- MANIFEST.sha256 ----------
def sha256(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20), b''): h.update(c)
    return h.hexdigest()

rows = []
for r, d, fs in os.walk(DST):
    d[:] = [x for x in d if x != '__pycache__']
    for f in sorted(fs):
        if f == 'MANIFEST.sha256': continue
        p = Path(r)/f
        rel = os.path.relpath(p, DST).replace('\\','/')
        if rel in ('HANDOVER.md','README.md','STATUS.md','MOBILE-BRIEF.md'): continue
        rows.append(f"{sha256(p)}  {rel}")
(DST/'MANIFEST.sha256').write_bytes(("\n".join(sorted(rows, key=lambda x: x.split('  ',1)[1]))+"\n").encode('utf-8'))

# ---------- 统计 ----------
top = {}
for r, d, fs in os.walk(DST):
    rel = os.path.relpath(r, DST).split(os.sep)
    k = rel[0] if rel[0] != '.' else '(root)'
    top[k] = top.get(k, 0) + len(fs)

# ---------- README ----------
readme = f"""# tank-game-refactored

> TankGo 坦克对战策略模型的**重构版**仓库。以 V11（评测侧改造）为起点重整。
> **先读 `{{{{PASSWORD_ijj3giym}}}}`**，再按里面的指针深入。

## 这是什么

BUPT 智能交互课程作业：在 TankGo V2.0 训练策略模型，导出合规 ONNX 上线打天梯。
**双目标**：① 同分段 rating 涨分 ② 对真教师小队胜率 ≥75%。

## 目录怎么读

| 目录 | 内容 |
|---|---|
| `models/` | {top.get('models',0)} 个 ONNX 模型（合规定版 + 蒸馏陪练 + 规则锚点） |
| `work/` | {top.get('work',0)} 个文件——各版本线的实验产物（评测面板 / 环分析 / 蒸馏 / 稳健性） |
| `facts/` | 已固化的结论（克制环结构、三层强度、跨 seed 稳健性） |
| `atoms/` | {top.get('atoms',0)} 篇概念笔记（GAE、残差头、重要性采样…） |
| `reports/` | {top.get('reports',0)} 份实验报告（含带日期的历史） |
| `issues/` | {top.get('issues',0)} 张任务书（含已完成卡的原始 spec） |
| `research/` | 可复用的调研事实（12-21 三轨调研 + 克制环方向综述） |
| `migration/` | 搬迁清单与执行报告 |

## 三条关键结论（怎么复现）

1. **本地尺子对强对手不迁移** — 本地 88–95/100，线上对 rank-1 对手 6–10%。
   复现：`reports/2026-12-22-V10Ln4-线上验真.md` ↔ `reports/2026-12-22-V10Ln4-补样本裁决.md`
2. **非传递环真实存在但只在低段** — 65 人环跨 3 个 seed 稳健（Jaccard ≥0.892）；高段是传递序。
   复现：`facts/跨seed环稳健性.md`、`facts/克制环结构.md`
3. **教师小队没有通用天敌** — 线上 17 个 n≥20 对手无一个胜率 ≥50%。
   复现：`facts/三层强度-抗剥削.md`、`work/v10ln5/加权克制环.md`

## 怎么给建议

1. 读 `{{{{PASSWORD_ijj3giym}}}}`（全局地图）+ `STATUS.md`（当前状态）
2. 看 `issues/` 里你想推进的那条线的任务书
3. 提 issue：见 `issues/README.md` 模板（标题 / 背景 / 建议 / 依据 / 影响面）
4. 要数字就自己去 `work/` 和 `reports/` 里找，**别信本文档的转述**——本文档只给指针

## 许可与安全

- 本仓库**不含凭据**（已脱敏，见 `migration/sanitize_log.json`）
- `MANIFEST.sha256` 可校验完整性：`sha256sum -c MANIFEST.sha256`
- 账号是共享的，用线上槽位前必须在共享区登记（见 `{{{{PASSWORD_ijj3giym}}}}` §2）
"""
(DST/'README.md').write_text(readme, encoding='utf-8')

# ---------- .gitignore ----------
(DST/'.gitignore').write_text(GITIGNORE, encoding='utf-8')

# ---------- MOBILE-BRIEF ----------
brief = """# 一页纸简报（给手机 / 外部 agent）

## 进展（2026-12-22）
- **V10**（蒸馏克制手）已收口 —— 结论：蒸馏产物是陪练不是成品，本地对强手不迁移
- **V11**（评测侧改造）已收口 ★ —— 建成评测面板、把"强"拆三层、验证环跨 seed 稳健
- **V12**（对手集蒸馏 + 双目标训练）进行中 —— 第一步"顶层陪练蒸馏"完成（7 份）
- **重构搬迁** 完成 —— 本仓库即新结构

## 已知结论（别再重复推导）
1. **本地尺子对强对手不迁移**（本地 88–95 → 线上 6–10%）
2. **非传递环只在低段**，高段是传递序；环跨 seed 稳健但**环内强弱排序不可外推**
3. **没有通吃模型**（65 人环内也分不出通吃者）；已否证"全能=占所有生态位"
4. **教师没有通用天敌**（17 个 n≥20 对手无一个 ≥50%）
5. **按模型 sha 统计，不按账号**（同号跨 5 个 sha，胜率 0%~43.8%）

## 待决策
- V12 双目标训练的**阈值 X/Y**（本地门/保持门）要用评测面板首轮读数标定
- 重构后 GitHub 是否公开（当前仓库已建未推）

## 怎么回建议
在 GitHub 提 issue，格式见 `issues/README.md`。**必须给依据**（指到 `work/` 或 `reports/` 里的具体文件与数字）。
"""
(DST/'MOBILE-BRIEF.md').write_text(brief, encoding='utf-8')

print(json.dumps({
  'manifest_lines': len(rows),
  'gitignore': True, 'readme': True, 'mobile_brief': True,
  'top_dirs': dict(sorted(top.items(), key=lambda x:-x[1])[:8]),
}, ensure_ascii=False, indent=2))
