#!/usr/bin/env python3
"""V10Ln2-stage2c: 出图（2 张主图 + 1 张辅助图）。

① 加权支配图：节点=模型，边宽∝win_rate，颜色区分「环内互克」/「跨环」，
   高亮 65 人大环成员（decided 口径下为 64 人，见报告）。
② 权重分布图：win_rate 直方图（全部显著边 / 环内 / 环外）+ 对局层无判定对的胜率分布。

字体：运行时按可用性挑选中文字体（微软雅黑/黑体/等线/宋体）。只读 weighted_graph*.json / weighted_analysis.json。
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import networkx as nx

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "work" / "v10ln2_stage2c"

# 中文字体：按可用性挑选（系统自带）。matplotlib 注册名见下，均为拉丁名。
_FONT_CANDIDATES = ["Microsoft YaHei", "SimHei", "DengXian", "SimSun", "KaiTi", "FangSong"]
import matplotlib.font_manager as _fm
_avail = {f.name for f in _fm.fontManager.ttflist}
FONT = next((c for c in _FONT_CANDIDATES if c in _avail), "DejaVu Sans")
if FONT == "DejaVu Sans":
    raise RuntimeError(f"未找到中文字体，可用：{sorted(_avail)[:20]}")
plt.rcParams["font.sans-serif"] = [FONT, "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150
plt.rcParams["savefig.dpi"] = 150

ALIAS = "tg__bc_best__68af96"
MIXED = "mixed_bc"


def wilson(w: int, n: int, z: float = 1.96):
    if n <= 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def short(name: str) -> str:
    """把长模型名压短，用于图上标签"""
    n = name
    for pre in ("tg__v8l3-3_distill_", "tg__v8l3-2_distill_", "tg__v8l3-1_",
                "tg__bc_best__", "tg__koth_probe_", "tg__t4_", "tg__t5_", "tg__t6_",
                "tg__t7_", "tg__t8_", "tg__cand_", "tg__best__", "yolo__best__",
                "yolo__latest__", "yolo2__best__", "tg__latest__", "tg__u1", "tg__u"):
        if n.startswith(pre):
            n = pre.rstrip("_") + ":" + n[len(pre):]
            break
    return n


# ---------------- 图① 加权支配图 ----------------
def fig_weighted_graph(g, ana, outfile):
    edges = g["edges"]
    meta = g["meta"]
    ring = set(meta["big_scc_members"][0])
    models = list(meta["models"])
    rows = {r["model"]: r for r in ana["models"]}

    G = nx.DiGraph()
    G.add_nodes_from(models)
    for e in edges:
        G.add_edge(e["winner"], e["loser"], weight=e["weight"])

    in_ring_edges = [e for e in edges if e["winner"] in ring and e["loser"] in ring]
    cross_edges = [e for e in edges if not (e["winner"] in ring and e["loser"] in ring)]

    # ---------- 布局：大环成员排成圆（按加权占据度排序），环外排外圈 ----------
    ring_list = sorted(ring, key=lambda m: -rows[m]["weighted_occupancy"])
    out_list = sorted([m for m in models if m not in ring],
                      key=lambda m: -rows[m]["weighted_occupancy"])

    def circle_pos(order, radius, start=-math.pi / 2, squash=1.0):
        p = {}
        for i, m in enumerate(order):
            a = 2 * math.pi * i / len(order) + start
            p[m] = (radius * math.cos(a), radius * math.sin(a) * squash)
        return p

    R_IN, R_OUT = 1.0, 1.46
    pos = circle_pos(ring_list, R_IN)
    pos.update(circle_pos(out_list, R_OUT))

    fig = plt.figure(figsize=(25, 21))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.12)
    fig.patch.set_facecolor("#0d1117")

    # ================= 左：环形布局的加权支配图 =================
    ax = fig.add_subplot(gs[0, 0])
    ax.set_facecolor("#0d1117")
    ax.set_aspect("equal")

    def draw(elist, color, alpha, rad):
        widths = [(e["weight"] - 0.70) / 0.30 * 2.6 + 0.25 for e in elist]
        nx.draw_networkx_edges(
            G, pos, edgelist=[(e["winner"], e["loser"]) for e in elist],
            width=widths, edge_color=color, alpha=alpha,
            arrowsize=5, node_size=200, ax=ax, arrows=True,
            connectionstyle=f"arc3,rad={rad}")

    draw(in_ring_edges, "#3fb950", 0.16, 0.16)
    draw(cross_edges, "#58a6ff", 0.13, -0.10)

    nx.draw_networkx_nodes(G, pos, nodelist=ring_list,
                           node_color="#1f6f43", node_size=280, edgecolors="#7ee787",
                           linewidths=1.0, ax=ax, alpha=1.0)
    nx.draw_networkx_nodes(G, pos, nodelist=out_list,
                           node_color="#21262d", node_size=150, edgecolors="#8b949e",
                           linewidths=0.9, ax=ax, alpha=1.0)

    # 切向标签：环内沿圆周排，环外沿外圈排
    def tangential_labels(ax, order, pos, radius, fontsize, color, inward):
        for m in order:
            x, y = pos[m]
            a = math.atan2(y / 1.0, x)
            rot = math.degrees(a)
            if 90 < rot < 270:
                rot += 180
            ha = "right" if 90 < (math.degrees(a) % 360) < 270 else "left"
            if inward:
                off = 0.035
                xx = x * (1 - off)
                yy = y * (1 - off)
            else:
                off = 0.045
                xx = x * (1 + off)
                yy = y * (1 + off)
            ax.text(xx, yy, short(m), fontsize=fontsize, color=color, rotation=rot,
                    rotation_mode="anchor", ha=ha, va="center", zorder=11)

    tangential_labels(ax, ring_list, pos, R_IN, 6.3, "#c9f0d0", True)
    tangential_labels(ax, out_list, pos, R_OUT, 6.3, "#c9d1d9", False)

    # top 标注：放在节点外圈（外圈节点用外侧，内圈节点用内侧），避免叠字
    for m in ana["ranked_by_weighted_occupancy"][:5]:
        x, y = pos[m]
        if m in out_list:
            xx, yy = x * 1.13, y * 1.13
        else:
            xx, yy = x * 0.80, y * 0.80
        ax.text(xx, yy, f"★{short(m)}", color="#f0883e", fontsize=8.4,
                ha="center", va="center", fontweight="bold", zorder=12,
                bbox=dict(boxstyle="round,pad=0.22", fc="#2d1a05", ec="#f0883e",
                          lw=0.7, alpha=0.92))

    ax.text(0.005, 0.995,
            f"(a) 加权支配图 · {meta['n_models']} 人 · {meta['n_edges']} 条显著边\n"
            f"weight = win_rate = W/decided，Wilson lo>0.5，n=20\n"
            f"绿边 = {len(ring)} 人大环内部互克（{len(in_ring_edges)} 条）；"
            f"蓝边 = 跨环/环外（{len(cross_edges)} 条）；边宽 ∝ win_rate\n"
            f"内圈 = 大环成员，外圈 = 环外节点；★ = 加权占据度 Top5",
            transform=ax.transAxes, fontsize=10.5, color="#e6edf3", va="top",
            bbox=dict(boxstyle="round,pad=0.5", fc="#161b22", ec="#30363d"))
    ax.legend(handles=[
        Patch(facecolor="#1f6f43", edgecolor="#7ee787", label=f"大环成员（{len(ring)} 人）"),
        Patch(facecolor="#21262d", edgecolor="#8b949e", label=f"环外节点（{len(out_list)} 人）"),
        Line2D([], [], color="#3fb950", lw=3, label="环内互克边（宽 = win_rate 高）"),
        Line2D([], [], color="#58a6ff", lw=1.2, label="跨环/环外边"),
    ], loc="lower left", fontsize=9.5, labelcolor="#e6edf3",
        facecolor="#161b22", edgecolor="#30363d", framealpha=0.92)
    ax.axis("off")
    ax.set_title("图①a 加权支配图（环形布局，95 人 / decided 分母）",
                 fontsize=14, color="#e6edf3", pad=14)

    # ================= 右：环内 64×64 加权邻接热力图 =================
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_facecolor("#161b22")
    n = len(ring_list)
    import numpy as np
    M = np.full((n, n), np.nan)
    idx = {m: i for i, m in enumerate(ring_list)}
    for e in in_ring_edges:
        M[idx[e["winner"]]][idx[e["loser"]]] = e["weight"]
    cmap = plt.get_cmap("Greens").copy()
    cmap.set_bad("#161b22")   # 无显著边 = 深色（不是浅色）
    im = ax2.imshow(np.ma.masked_invalid(M), cmap=cmap, vmin=0.70, vmax=1.0,
                    interpolation="nearest", aspect="auto")
    cb = fig.colorbar(im, ax=ax2, fraction=0.046, pad=0.03)
    cb.set_label("win_rate（weight）", color="#e6edf3", fontsize=10)
    cb.ax.tick_params(colors="#8b949e")
    cb.outline.set_edgecolor("#30363d")
    step = 4
    ax2.set_xticks(range(0, n, step))
    ax2.set_yticks(range(0, n, step))
    ax2.set_xticklabels([short(ring_list[i]) for i in range(0, n, step)],
                        rotation=90, fontsize=5.6, color="#c9d1d9")
    ax2.set_yticklabels([short(ring_list[i]) for i in range(0, n, step)],
                        fontsize=5.6, color="#c9d1d9")
    ax2.tick_params(length=0)
    for s in ax2.spines.values():
        s.set_color("#30363d")
    ax2.set_title(f"(b) 大环内部 {n}×{n} 加权邻接矩阵\n"
                  f"（行=胜者，列=败者，颜色=win_rate；深色 = 无显著边）",
                  color="#e6edf3", fontsize=11.5)

    fig.suptitle("图① 本地天梯胜率加权克制图（95 人 / decided 分母 / 判据锁定）",
                 fontsize=17, color="#e6edf3", y=0.975)
    fig.savefig(outfile, facecolor="#0d1117", bbox_inches="tight")
    plt.close(fig)
    print("WROTE", outfile)


# ---------------- 图② 权重分布 ----------------
def fig_weight_distribution(g, ana, outfile, pair_records):
    edges = g["edges"]
    ring = set(g["meta"]["big_scc_members"][0])
    in_ring = [e["weight"] for e in edges if e["winner"] in ring and e["loser"] in ring]
    out_ring = [e["weight"] for e in edges if not (e["winner"] in ring and e["loser"] in ring)]
    all_w = [e["weight"] for e in edges]

    fig = plt.figure(figsize=(17, 11))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1], hspace=0.32, wspace=0.22)
    fig.patch.set_facecolor("#0d1117")

    # (a) 显著边 win_rate 直方图
    ax = fig.add_subplot(gs[0, :])
    ax.set_facecolor("#161b22")
    bins = [0.70, 0.74, 0.78, 0.82, 0.86, 0.90, 0.94, 0.96, 0.98, 1.001]
    ax.hist(all_w, bins=bins, color="#58a6ff", alpha=0.82, edgecolor="#0d1117", linewidth=0.8,
            label=f"全部显著边 (n={len(all_w)})")
    ax.hist(in_ring, bins=bins, color="#3fb950", alpha=0.70, edgecolor="#0d1117", linewidth=0.8,
            label=f"大环内部边 (n={len(in_ring)})")
    ax.hist(out_ring, bins=bins, color="#f0883e", alpha=0.62, edgecolor="#0d1117", linewidth=0.8,
            label=f"环外/跨环边 (n={len(out_ring)})")
    ax.axvline(0.8, color="#f85149", ls="--", lw=1.6, label="碾压线 0.8")
    ax.axvline(0.7368, color="#d29922", ls=":", lw=1.8,
               label="机械下限 0.7368（n=20 下 Wilson lo>0.5 的最小 win_rate）")
    ax.set_xlabel("weight = win_rate（胜者对败者的胜率，平局剔出分母）", color="#e6edf3", fontsize=11)
    ax.set_ylabel("边数", color="#e6edf3", fontsize=11)
    ax.set_title("(a) 显著边 win_rate 分布：小赢(0.5-0.6)=0 条 —— 判据的机械后果",
                 color="#e6edf3", fontsize=12.5)
    ax.tick_params(colors="#8b949e")
    for s in ax.spines.values():
        s.set_color("#30363d")
    lg = ax.legend(fontsize=10, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax.grid(alpha=0.12, color="#8b949e")

    # (b) 对局层：全部对 vs 无判定对的强势方胜率
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor("#161b22")
    sup_all, sup_ind, sup_ring = [], [], []
    for r in pair_records:
        dec = r["wins_a"] + r["wins_b"]
        if dec == 0:
            continue
        wr = r["wins_a"] / dec
        lo, hi = wilson(r["wins_a"], dec)
        sup = max(wr, 1 - wr)
        sup_all.append(sup)
        if not (lo > 0.5 or hi < 0.5):
            sup_ind.append(sup)
        if r["a"] in ring and r["b"] in ring:
            sup_ring.append(sup)
    b2 = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.001]
    ax2.hist(sup_all, bins=b2, color="#58a6ff", alpha=0.75, edgecolor="#0d1117",
             label=f"全部对 (n={len(sup_all)})")
    ax2.hist(sup_ind, bins=b2, color="#f85149", alpha=0.72, edgecolor="#0d1117",
             label=f"无判定对（CI 跨 0.5，n={len(sup_ind)}）")
    ax2.axvline(0.7368, color="#d29922", ls=":", lw=1.8, label="0.7368")
    ax2.set_xlabel("强势方 win_rate", color="#e6edf3", fontsize=11)
    ax2.set_ylabel("对数", color="#e6edf3", fontsize=11)
    ax2.set_title("(b) 对局层胜率分布：小赢样本全在「无判定」里",
                  color="#e6edf3", fontsize=12)
    ax2.tick_params(colors="#8b949e")
    for s in ax2.spines.values():
        s.set_color("#30363d")
    ax2.legend(fontsize=9, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax2.grid(alpha=0.12, color="#8b949e")

    # (c) 环内 vs 环外：对局层强势方胜率
    ax3 = fig.add_subplot(gs[1, 1])
    ax3.set_facecolor("#161b22")
    sup_out = []
    for r in pair_records:
        dec = r["wins_a"] + r["wins_b"]
        if dec == 0:
            continue
        wr = r["wins_a"] / dec
        if r["a"] in ring and r["b"] in ring:
            continue
        sup_out.append(max(wr, 1 - wr))
    b3 = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.001]
    ax3.hist(sup_ring, bins=b3, color="#3fb950", alpha=0.78, edgecolor="#0d1117",
             label=f"大环内对局 (n={len(sup_ring)})")
    ax3.hist(sup_out, bins=b3, color="#f0883e", alpha=0.70, edgecolor="#0d1117",
             label=f"环外对局 (n={len(sup_out)})")
    ax3.axvline(0.7368, color="#d29922", ls=":", lw=1.8, label="0.7368")
    ax3.set_xlabel("强势方 win_rate", color="#e6edf3", fontsize=11)
    ax3.set_ylabel("对数", color="#e6edf3", fontsize=11)
    ax3.set_title("(c) 环内互克 vs 环外：环内更「弱」（多在 0.5-0.7）",
                  color="#e6edf3", fontsize=12)
    ax3.tick_params(colors="#8b949e")
    for s in ax3.spines.values():
        s.set_color("#30363d")
    ax3.legend(fontsize=9, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax3.grid(alpha=0.12, color="#8b949e")

    fig.suptitle("图② 权重分布：显著边 vs 对局层 vs 环内/环外",
                 fontsize=15, color="#e6edf3", y=0.985)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(outfile, facecolor="#0d1117", bbox_inches="tight")
    plt.close(fig)
    print("WROTE", outfile)


def main():
    g = load(OUT_DIR / "weighted_graph.json")
    ana_all = load(OUT_DIR / "weighted_analysis.json")
    ana = ana_all["v95_decided"]
    recs = [json.loads(l) for l in
            (ROOT / "work" / "v10ln2_stage2" / "all.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    recs += [json.loads(l) for l in
             (ROOT / "work" / "v10ln2_stage2b" / "all.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    fig_weighted_graph(g, ana, OUT_DIR / "图1_加权支配图.png")
    fig_weight_distribution(g, ana, OUT_DIR / "图2_权重分布.png", recs)
    # 辅助图：三元环强度 + 占据度对比
    fig_triangle(ana, OUT_DIR / "图3_三元环强度与占据度.png")


def fig_triangle(ana, outfile):
    import numpy as np
    tris = ana["all_triangles"]
    prods = [t["product"] for t in tris]
    mins = [t["min"] for t in tris]
    allp = ana["triangle_product_quantiles"]

    fig, axes = plt.subplots(1, 3, figsize=(23, 6.4))
    fig.patch.set_facecolor("#0d1117")

    # (a) 全部三元环的乘积分布
    ax = axes[0]
    ax.set_facecolor("#161b22")
    ax.hist(prods, bins=24, color="#3fb950", alpha=0.86, edgecolor="#0d1117")
    ax.axvline(allp["p50"], color="#f0883e", ls="--", lw=2, label=f"中位数 {allp['p50']:.3f}")
    ax.axvline(allp["p10"], color="#58a6ff", ls=":", lw=2, label=f"p10 {allp['p10']:.3f}")
    ax.axvline(allp["p90"], color="#d29922", ls=":", lw=2, label=f"p90 {allp['p90']:.3f}")
    ax.set_title(f"(a) 全部 {len(tris)} 个三元环的胜率乘积分布",
                 color="#e6edf3", fontsize=12)
    ax.set_xlabel("三条边 win_rate 的乘积", color="#e6edf3")
    ax.set_ylabel("三元环个数", color="#e6edf3")
    ax.tick_params(colors="#8b949e")
    for s in ax.spines.values():
        s.set_color("#30363d")
    ax.legend(fontsize=9, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax.grid(alpha=0.12, color="#8b949e")

    # (b) 最硬 10 个三元环：三边胜率
    ax = axes[1]
    ax.set_facecolor("#161b22")
    hard = ana["hardest_triangles"][:10]
    x = np.arange(len(hard))
    w = 0.26
    for i in range(3):
        ax.bar(x + (i - 1) * w, [t["weights"][i] for t in hard], width=w,
               color=["#3fb950", "#58a6ff", "#f0883e"][i],
               alpha=0.88, edgecolor="#0d1117", label=f"边 {i+1}")
    ax.set_xticks(x)
    ax.set_xticklabels(["\n".join(short(m)[:14] for m in t["members"]) for t in hard],
                       fontsize=5.6, color="#e6edf3")
    ax.set_ylim(0.68, 1.02)
    ax.set_title("(b) 最硬 10 个三元环的三条边胜率", color="#e6edf3",
                 fontsize=12)
    ax.set_ylabel("win_rate", color="#e6edf3")
    ax.tick_params(colors="#8b949e")
    for s in ax.spines.values():
        s.set_color("#30363d")
    ax.legend(fontsize=9, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax.grid(alpha=0.12, color="#8b949e", axis="y")

    # (c) 加权占据度 vs 二值 Copeland
    ax = axes[2]
    ax.set_facecolor("#161b22")
    rows = {r["model"]: r for r in ana["models"]}
    binrank = {m: i + 1 for i, m in enumerate(
        sorted([r["model"] for r in ana["models"]],
               key=lambda m: (-rows[m]["binary_copeland"] or 0, -rows[m]["binary_outd"] or 0, m)))}
    top = ana["ranked_by_weighted_occupancy"][:15]
    xs = range(len(top))
    ax.bar([x - 0.2 for x in xs], [binrank[m] for m in top], width=0.4,
           color="#f0883e", alpha=0.85, label="二值 Copeland 排名（越小越强）")
    ax.bar([x + 0.2 for x in xs], [i + 1 for i, m in enumerate(top)], width=0.4,
           color="#58a6ff", alpha=0.85, label="加权占据度排名")
    ax.set_xticks(list(xs))
    ax.set_xticklabels([short(m) for m in top], rotation=52, ha="right", fontsize=7,
                       color="#e6edf3")
    ax.set_title("(c) 加权占据度 vs 二值 Copeland：头部基本同序", color="#e6edf3",
                 fontsize=12)
    ax.tick_params(colors="#8b949e")
    for s in ax.spines.values():
        s.set_color("#30363d")
    ax.legend(fontsize=9, facecolor="#0d1117", edgecolor="#30363d", labelcolor="#e6edf3")
    ax.invert_yaxis()

    fig.suptitle("图③ 三元环强度与加权占据度对比", fontsize=14, color="#e6edf3")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(outfile, facecolor="#0d1117", bbox_inches="tight")
    plt.close(fig)
    print("WROTE", outfile)


if __name__ == "__main__":
    main()
