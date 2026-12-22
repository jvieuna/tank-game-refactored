#!/usr/bin/env python3
"""V11Ln8-3 · 报告用数字汇总：每 seed 的边/环/胜率统计 + 逐边出处 + Wilson CI。

输出：work/v11_seed_robust/report_numbers.json
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_seed_analysis import (build_edges, tarjan_scc, count_triangles,  # noqa: E402
                                 load_records, ROOT, WORK, V11, STAGE2_ALL, WEIGHTED)

S2B = WORK / "v10ln2_stage2b" / "all.jsonl"


def wilson(w: int, n: int, z: float = 1.96):
    if n <= 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def jaccard(a: set, b: set) -> float:
    u = a | b
    return 1.0 if not u else len(a & b) / len(u)


def directed_triangles(nodes, edges):
    """返回有向三元环列表 [(a,b,c)]，a→b→c→a（保留方向，勿用无序三元组）。"""
    out_adj = defaultdict(set)
    for (w, l) in edges:
        out_adj[w].add(l)
    tris = []
    for a in nodes:
        for b in out_adj[a]:
            for c in out_adj[b]:
                if c == a or c == b:
                    continue
                if a in out_adj[c]:
                    tris.append((a, b, c))
    return tris


def main():
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    rm = json.loads((HERE / "ring_membership.json").read_text(encoding="utf-8"))
    ring = set(rm["ring_members"])

    seeds = {
        "0": [r for r in load_records(STAGE2_ALL) if r["a"] in ring and r["b"] in ring],
        "1": load_records(V11 / "ring65" / "seed1" / "all.jsonl"),
        "2": load_records(V11 / "ring65" / "seed2" / "all.jsonl"),
    }

    out = {"criteria": {"n_gate": 20, "wilson_lo": 0.5, "wilson_hi": 0.5,
                        "jaccard_stable": 0.6, "triangle_overlap_stable": 0.5,
                        "min_seeds_with_cycle": 2},
           "per_seed": {}, "cross": {}}

    scc_members = {}
    tri_sets = {}
    edge_sets = {}
    for sd, recs in seeds.items():
        edges, models, indec = build_edges(recs)
        adj = defaultdict(list)
        for (w, l) in edges:
            adj[w].append(l)
        sccs = tarjan_scc(sorted(models), adj)
        big = [c for c in sccs if len(c) >= 3]
        tri_n, tri_set = count_triangles(models, edges)
        maxc = set(max(big, key=len)) if big else set()
        scc_members[sd] = maxc
        tri_sets[sd] = tri_set
        edge_sets[sd] = set(edges)
        wrs = sorted(r["wr_a"] for r in recs)
        med = wrs[len(wrs) // 2]
        out["per_seed"][sd] = {
            "n_pairs": len(recs), "n_games": sum(r["n"] for r in recs),
            "n_models": len(models), "n_edges": len(edges),
            "n_indecisive": len(indec),
            "n_big_scc": len(big),
            "big_scc_sizes": sorted((len(c) for c in big), reverse=True),
            "max_cycle": max((len(c) for c in big), default=0),
            "max_scc_size": len(maxc),
            "max_scc_members": sorted(maxc),
            "n_triangles": tri_n,
            "wr_a_median": med,
            "wr_a_min": wrs[0], "wr_a_max": wrs[-1],
            "pairs_with_draws": sum(1 for r in recs if r["draws"] > 0),
            "total_draws": sum(r["draws"] for r in recs),
        }

    # 跨 seed
    out["cross"] = {
        "max_scc_jaccard_0_1": jaccard(scc_members["0"], scc_members["1"]),
        "max_scc_jaccard_0_2": jaccard(scc_members["0"], scc_members["2"]),
        "max_scc_jaccard_1_2": jaccard(scc_members["1"], scc_members["2"]),
        "triangle_overlap_0_1": jaccard(tri_sets["0"], tri_sets["1"]),
        "triangle_overlap_0_2": jaccard(tri_sets["0"], tri_sets["2"]),
        "triangle_overlap_1_2": jaccard(tri_sets["1"], tri_sets["2"]),
        "edge_jaccard_0_1": jaccard(edge_sets["0"], edge_sets["1"]),
        "edge_jaccard_0_2": jaccard(edge_sets["0"], edge_sets["2"]),
        "edge_jaccard_1_2": jaccard(edge_sets["1"], edge_sets["2"]),
        "common_ring_members": sorted(set.intersection(*scc_members.values())),
        "n_common_ring_members": len(set.intersection(*scc_members.values())),
    }
    # 共有成员的稳定性：这些成员在每个 seed 的环内占据度
    common = set(out["cross"]["common_ring_members"])
    stab = {}
    for sd, recs in seeds.items():
        edges, models, _ = build_edges(recs)
        comp = scc_members[sd]
        occ = {m: (sum(1 for x in comp if x != m and (m, x) in edges) / (len(comp) - 1))
               for m in comp}
        stab[sd] = {m: occ.get(m) for m in sorted(common)}
    out["cross"]["common_member_occ_in_ring"] = stab
    # 共有成员的占据度跨 seed 方差
    vals = defaultdict(list)
    for sd in ("0", "1", "2"):
        for m, v in stab[sd].items():
            if v is not None:
                vals[m].append(v)
    out["cross"]["common_member_occ_var"] = {
        m: {"values": v, "spread": (max(v) - min(v)) if v else None,
            "mean": sum(v) / len(v) if v else None}
        for m, v in vals.items()}

    # 三元环强度（三元环内最弱边）分布 —— 检验「环由小赢撑起」
    for sd, recs in seeds.items():
        edges, models, _ = build_edges(recs)
        _, tris = count_triangles(models, edges)
        weights = []
        for (a, b, c) in directed_triangles(models, edges):
            for (w, l) in ((a, b), (b, c), (c, a)):
                r = edges.get((w, l))
                if r is None:
                    continue
                dec = r["wins_a"] + r["wins_b"]
                if dec == 0:
                    continue
                weights.append((r["wins_a"] if w == r["a"] else r["wins_b"]) / dec)
        weights.sort()
        out["per_seed"][sd]["tri_edge_weight_min"] = weights[0] if weights else None
        out["per_seed"][sd]["tri_edge_weight_median"] = weights[len(weights)//2] if weights else None
        out["per_seed"][sd]["tri_edge_weight_max"] = weights[-1] if weights else None

    # 边权分布（环内边）
    for sd, recs in seeds.items():
        edges, models, _ = build_edges(recs)
        ws = []
        for (w, l), r in edges.items():
            dec = r["wins_a"] + r["wins_b"]
            if dec == 0:
                continue
            ws.append((r["wins_a"] if w == r["a"] else r["wins_b"]) / dec)
        ws.sort()
        out["per_seed"][sd]["edge_weight_min"] = ws[0] if ws else None
        out["per_seed"][sd]["edge_weight_median"] = ws[len(ws)//2] if ws else None
        out["per_seed"][sd]["edge_weight_max"] = ws[-1] if ws else None
        out["per_seed"][sd]["n_edges_weight_lt_0_7"] = sum(1 for x in ws if x < 0.7)
        out["per_seed"][sd]["n_edges_weight_lt_0_6"] = sum(1 for x in ws if x < 0.6)

    (V11 / "report_numbers.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["cross"], ensure_ascii=False, indent=1)[:2000])
    for sd in ("0", "1", "2"):
        print(sd, json.dumps({k: v for k, v in out["per_seed"][sd].items()
                              if k != "max_scc_members"}, ensure_ascii=False))
    print("WROTE", V11 / "report_numbers.json")


if __name__ == "__main__":
    main()
