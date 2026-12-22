#!/usr/bin/env python3
"""V10Ln5b: render the weighted dominance graph + weight distribution figures.

Reads:  work/v10ln5/out/weighted_graph.json  (produced by weighted_graph.py)
Writes: work/v10ln5/out/weighted_graph.png
        work/v10ln5/out/weight_distribution.png

Plotting conventions are FIXED by the task book:
  - graph: edge width proportional to win_rate, edge colour by seat (home win vs away win)
  - distribution: histogram + role-strata comparison
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager, rcParams

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "work" / "v10ln5" / "out"

# CJK-capable font
for cand in ("Microsoft YaHei", "Noto Sans SC", "SimHei"):
    try:
        font_manager.findfont(cand, fallback_to_default=False)
        rcParams["font.sans-serif"] = [cand]
        break
    except Exception:
        continue
rcParams["axes.unicode_minus"] = False


def short(sha, n=8):
    return sha[:n]


def plot_graph(wg):
    edges = wg["edges"]
    nodes = sorted({e["winner"] for e in edges} | {e["loser"] for e in edges})
    tier = {r["sha"]: r["tier"] for r in wg["nodes"]}
    wocc = {r["sha"]: r["weighted_occupancy"] for r in wg["nodes"]}

    G = nx.DiGraph()
    for e in edges:
        G.add_edge(e["winner"], e["loser"], weight=e["win_rate"], seat=e["seat"], n=e["n"])

    # layout: layered by DAG topological generation (winner above loser),
    # within a generation nodes are stacked vertically in weighted-occupancy order
    # and jittered horizontally so dense bands stay distinguishable.
    gens = list(nx.topological_generations(G))
    n_gen = len(gens)
    band_rows = {}
    row = 0.0
    for gi, g in enumerate(gens):
        band_rows[gi] = (row, row + len(g))
        row += len(g)
    total = max(row, 1)
    band_w = 0.85 / n_gen
    pos = {}
    for gi, g in enumerate(gens):
        gs = sorted(g, key=lambda s: (-wocc.get(s, 0.0), s))
        lo, hi = band_rows[gi]
        k = len(gs)
        for i, s in enumerate(gs):
            xc = gi / max(1, n_gen - 1)
            # deterministic jitter across the band (spread the stack in x a bit)
            frac = (i + 0.5) / k
            jit = ((i * 7) % max(1, k)) / max(1, k) - 0.5
            x = xc + jit * band_w * 0.9
            y = (lo + frac * (hi - lo)) / total
            pos[s] = (x, y)
    # mirror vertically so champions are on top
    pos = {s: (x, 1.0 - y) for s, (x, y) in pos.items()}

    fig, ax = plt.subplots(figsize=(20, 15), dpi=140)
    COL = {"home_wins": "#1f6fb4", "away_wins": "#d1495b"}
    for (u, v, d) in G.edges(data=True):
        w = d["weight"]
        ax.annotate("", xy=pos[v], xytext=pos[u],
                    arrowprops=dict(arrowstyle="-|>", color=COL[d["seat"]],
                                    lw=0.4 + 5.0 * (w - 0.5) / 0.5,
                                    alpha=0.30 + 0.65 * (w - 0.5) / 0.5,
                                    shrinkA=7, shrinkB=7,
                                    connectionstyle="arc3,rad=0.06"))

    TIERC = {"champion": "#f2b134", "challenger": "#5b8c5a", "middle": "#8a8f98"}
    for s in nodes:
        x, y = pos[s]
        sz = 60 + 900 * (wocc.get(s, 0.0) / max(1e-9, max(wocc.values())))
        ax.scatter([x], [y], s=sz, c=TIERC[tier.get(s, "middle")],
                   edgecolors="#222222", linewidths=0.7, zorder=3)
    # label only the top nodes to avoid clutter; stagger offsets and skip labels
    # that would still collide (simple greedy collision avoidance in pixel space).
    top = sorted(nodes, key=lambda s: -wocc.get(s, 0.0))[:18]
    offs = [(0, 14), (0, -18), (30, 2), (-30, 2), (0, 28), (0, -32),
            (44, -16), (-44, -16), (44, 16), (-44, 16)]
    placed = []  # occupied (x, y) in data coords with a radius
    for li, s in enumerate(top):
        x, y = pos[s]
        chosen = None
        for dx, dy in offs:
            lx = x + dx * 0.0045
            ly = y + dy * 0.0045
            if all((lx - px) ** 2 + (ly - py) ** 2 > 0.0016 for px, py in placed):
                chosen = (dx, dy, lx, ly)
                break
        if chosen is None:
            continue
        dx, dy, lx, ly = chosen
        placed.append((lx, ly))
        ax.annotate(short(s), (x, y), textcoords="offset points", xytext=(dx, dy),
                    ha="center", fontsize=8.5, color="#111111", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))

    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=COL["home_wins"], lw=3, label="主座胜 (home_wins)"),
               Line2D([], [], color=COL["away_wins"], lw=3, label="客座胜 (away_wins)")]
    for t, c in TIERC.items():
        handles.append(Line2D([], [], marker="o", color="none", markerfacecolor=c,
                              markeredgecolor="#222222", markersize=9,
                              label={"champion": "擂主 champion (out_deg>=3)",
                                     "challenger": "挑战者 challenger (in_deg>=3)",
                                     "middle": "中间层 middle"}[t]))
    handles.append(Line2D([], [], color="#777777", lw=0.8, label="边宽 ∝ win_rate"))
    ax.legend(handles=handles, loc="lower left", fontsize=9, framealpha=0.92)
    ax.set_title("V10Ln5b · 线上克制环「胜率加权图」  n>=20 & Wilson 95% lo>0.5\n"
                 "165 条显著边 · 109 节点 · 边宽∝win_rate · 边色=胜方坐席 · "
                 "节点大小∝加权占据度 · y 轴分层=加权占据度序",
                 fontsize=13)
    ax.set_xlabel("擂主（高加权占据度）→ 挑战者（低加权占据度）")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(alpha=0.12)
    fig.tight_layout()
    p = OUT / "weighted_graph.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return p


def plot_distribution(wg):
    edges = wg["edges"]
    wrs = [e["win_rate"] for e in edges]
    role = wg["role_strata"]
    seat = wg["seat"]

    fig, axes = plt.subplots(1, 3, figsize=(17, 5.4), dpi=140)

    # (1) histogram
    ax = axes[0]
    bins = [0.5 + 0.05 * i for i in range(11)]
    ax.hist(wrs, bins=bins, color="#4c78a8", edgecolor="#222222", linewidth=0.6)
    for bound, col, lab in ((0.6, "#2ca02c", "小胜 0.5-0.6"),
                            (0.8, "#d1495b", "碾压 >=0.8")):
        ax.axvline(bound, color=col, ls="--", lw=1.4)
        ax.annotate(lab, (bound, ax.get_ylim()[1] * 0.92), rotation=90,
                    fontsize=9, color=col, ha="right", va="top")
    ax.set_title("① 加权边权分布（165 条显著边）\n"
                 f"碾压≥0.8: {wg['weight_distribution']['buckets']['crush_ge_0.8']} · "
                 f"中段0.6-0.8: {wg['weight_distribution']['buckets']['mid_0.6_0.8']} · "
                 f"小胜0.5-0.6: {wg['weight_distribution']['buckets']['close_0.5_0.6']}",
                 fontsize=11)
    ax.set_xlabel("边权 = 胜者 win_rate（W/(W+L)）")
    ax.set_ylabel("边数")
    ax.grid(alpha=0.2, axis="y")

    # (2) role strata boxplot
    ax = axes[1]
    series = []
    labels = []

    def add(vals, lab):
        if vals:
            series.append(vals)
            labels.append(lab)

    node_tier = {r["sha"]: r["tier"] for r in wg["nodes"]}
    champ, mid, chall = [], [], []
    for e in edges:
        t = node_tier.get(e["winner"])
        (champ if t == "champion" else mid if t == "middle" else chall).append(e["win_rate"])
    add(champ, f"擂主为胜者\n(n={len(champ)})")
    add(mid, f"中间层为胜者\n(n={len(mid)})")
    add(chall, f"挑战者为胜者\n(n={len(chall)})")
    bp = ax.boxplot(series, tick_labels=labels, patch_artist=True, widths=0.55)
    for patch, col in zip(bp["boxes"], ("#f2b134", "#8a8f98", "#5b8c5a")):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    for med in bp["medians"]:
        med.set_color("#222222")
        med.set_linewidth(1.6)
    means = [sum(s) / len(s) for s in series]
    for i, m in enumerate(means):
        ax.scatter([i + 1], [m], marker="D", color="#c1121f", zorder=5, s=45)
    st = wg["weighted_connectivity"]["strata_tests"]
    p_cm = st["champion_vs_middle"]["p_two_sided"]
    ax.set_title("② 按角色分层的边权（◆=均值）\n"
                 f"擂主 {means[0]:.3f} · 中间层 {means[1]:.3f} · 挑战者 {means[2]:.3f}\n"
                 f"擂主 vs 中间层 Mann-Whitney p={p_cm:.3f}",
                 fontsize=11)
    ax.set_ylabel("边权 = win_rate")
    ax.grid(alpha=0.2, axis="y")
    ax.set_ylim(0.5, 1.02)

    # (3) seat split
    ax = axes[2]
    hw = [e["win_rate"] for e in edges if e["seat"] == "home_wins"]
    aw = [e["win_rate"] for e in edges if e["seat"] == "away_wins"]
    bp = ax.boxplot([hw, aw], tick_labels=[f"主座胜\n(n={len(hw)})", f"客座胜\n(n={len(aw)})"],
                    patch_artist=True, widths=0.45)
    for patch, col in zip(bp["boxes"], ("#1f6fb4", "#d1495b")):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    for med in bp["medians"]:
        med.set_color("#222222")
        med.set_linewidth(1.6)
    ax.set_title(f"③ 坐席维度：主座胜 vs 客座胜\n"
                 f"均权 {seat['weight_home_wins']['mean']:.3f} vs {seat['weight_away_wins']['mean']:.3f}"
                 f"  (p={st['seat_home_wins_vs_away_wins']['p_two_sided']:.3f})",
                 fontsize=11)
    ax.set_ylabel("边权 = win_rate")
    ax.grid(alpha=0.2, axis="y")
    ax.set_ylim(0.5, 1.02)

    fig.suptitle("V10Ln5b · 边权分布与角色分层（判据：n>=20 且 Wilson 95% CI 下界>0.5；"
                 "边权=胜者 win_rate，平局剔出分母）", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    p = OUT / "weight_distribution.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return p


def main():
    wg = json.load(open(OUT / "weighted_graph.json", encoding="utf-8"))
    p1 = plot_graph(wg)
    p2 = plot_distribution(wg)
    print("wrote", p1)
    print("wrote", p2)


if __name__ == "__main__":
    main()
