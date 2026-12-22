#!/usr/bin/env python3
"""V11Ln8-3 · 阵营层分析：同图换边后，边是否翻转？环是否还在？

输入：work/v11_seed_robust/ring65/side_seed0/all.jsonl（每对 20 场 = 20 图 × 2 边）
  + work/v11_seed_robust/ring65/side_seed0/<a>__vs__<b>__permap.json（逐场明细）

输出：work/v11_seed_robust/side_analysis.json

口径说明：
  主口径（seed 层）A 恒为 side 0；本层用 a_side = idx % 2（同一张图打两次并换边），
  相当于 mirrored_bo2=False + swap_sides=True 的等价实现（每对 20 场 → 10 图 × 2 边）。
  判据沿用同一套 Wilson 支配边判据。
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_seed_analysis import build_edges, tarjan_scc, count_triangles, load_records  # noqa: E402

V11 = HERE


def main():
    recs = load_records(V11 / "ring65" / "side_seed0" / "all.jsonl")
    edges, models, indec = build_edges(recs)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    tri_n, tri_set = count_triangles(models, edges)
    maxc = set(max(big, key=len)) if big else set()

    # 阵营内胜率：A 赢绿场 / A 赢橙场 / B 赢绿场 / B 赢橙场
    ag = sum(r.get("a_green_wins", 0) for r in recs)
    ao = sum(r.get("a_orange_wins", 0) for r in recs)
    bg = sum(r.get("b_green_wins", 0) for r in recs)
    bo = sum(r.get("b_orange_wins", 0) for r in recs)
    dec = ag + ao + bg + bo
    draws = sum(r["draws"] for r in recs)

    # 绿场胜率（绿方 = A 在绿边时的 A，B 在绿边时的 B）
    green_games = ag + bg + sum(1 for r in recs if r["draws"] > 0) * 0  # 占位，下方精确算
    # 精确：从 per-map 明细统计
    green_w = green_l = green_d = 0
    orange_w = orange_l = orange_d = 0
    for pm in (V11 / "ring65" / "side_seed0").glob("*__permap.json"):
        for m in json.loads(pm.read_text(encoding="utf-8")):
            if m["winner_side"] == 0:
                # side 0 = Green
                if m["winner"] == "a":
                    green_w += 1
                elif m["winner"] == "b":
                    green_l += 1
                else:
                    green_d += 1
            else:
                if m["winner"] == "a":
                    orange_w += 1
                elif m["winner"] == "b":
                    orange_l += 1
                else:
                    orange_d += 1

    # 主口径（seed0, A 恒绿）的边集，用于与阵营层边集比对
    seed0 = [r for r in load_records(
        (V11.parents[1] / "work" / "v10ln2_stage2" / "all.jsonl"))
        if r["a"] in models and r["b"] in models]
    e0, m0, _ = build_edges(seed0)
    # 注意：seed0 主口径是 20 张图各打一次（不是同图换边），20 场；阵营层是 10 图 × 2 边

    def jac(a, b):
        u = a | b
        return 1.0 if not u else len(a & b) / len(u)

    out = {
        "layer": "side (阵营层) — 同图换边，a_side = idx % 2",
        "seed": 0, "n_pairs": len(recs), "n_models": len(models),
        "n_games": sum(r["n"] for r in recs),
        "n_edges": len(edges), "n_indecisive": len(indec),
        "n_big_scc": len(big),
        "big_scc_sizes": sorted((len(c) for c in big), reverse=True),
        "max_cycle": max((len(c) for c in big), default=0),
        "max_scc_members": sorted(maxc),
        "n_triangles": tri_n,
        "side_breakdown": {
            "A_wins_green": ag, "A_wins_orange": ao,
            "B_wins_green": bg, "B_wins_orange": bo,
            "draws": draws,
        },
        "per_map_breakdown": {
            "green_side": {"wins_green_side": green_w, "wins_orange_side": green_l,
                           "draws": green_d, "n": green_w + green_l + green_d},
            "orange_side": {"wins_orange_side": orange_w, "wins_green_side": orange_l,
                            "draws": orange_d, "n": orange_w + orange_l + orange_d},
        },
        "green_side_win_rate": (green_w / (green_w + green_l)) if (green_w + green_l) else None,
        "orange_side_win_rate": (orange_w / (orange_w + orange_l)) if (orange_w + orange_l) else None,
        "edge_jaccard_vs_main_seed0": jac(set(edges), set(e0)),
        "edge_count_main_seed0": len(e0),
    }
    # 阵营层边集的权重分布
    ws = []
    for (w, l), r in edges.items():
        d = r["wins_a"] + r["wins_b"]
        if d:
            ws.append((r["wins_a"] if w == r["a"] else r["wins_b"]) / d)
    ws.sort()
    out["edge_weight_median"] = ws[len(ws) // 2] if ws else None
    out["edge_weight_min"] = ws[0] if ws else None
    out["n_edges_weight_lt_0_7"] = sum(1 for x in ws if x < 0.7)

    (V11 / "side_analysis.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("WROTE", V11 / "side_analysis.json")


if __name__ == "__main__":
    main()
