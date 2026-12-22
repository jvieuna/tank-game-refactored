#!/usr/bin/env python3
"""V11Ln8-3 · 辅助核对：
  (a) 用本卡自己的边判据+SCC 实现，复现 stage2 全量 94/95 人图的 65 人环（验证分析实现正确）
  (b) 环成员与 Top20 子集的包含关系
  (c) 全量图内是否存在「环成员两两诱导子图」的环（seed0）
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_seed_analysis import (build_edges, tarjan_scc, count_triangles,  # noqa: E402
                                 load_records, ROOT, WORK, V11, STAGE2_ALL, WEIGHTED)

S2B = WORK / "v10ln2_stage2b" / "all.jsonl"
BIN95 = WORK / "v10ln2_stage2b" / "cycle_analysis_stage2b.json"


def full95():
    recs = load_records(STAGE2_ALL) + load_records(S2B)
    return recs


def main():
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    top20 = d["v94_decided"]["ranked_by_weighted_occupancy"][:20]
    top20_95 = d["v95_decided"]["ranked_by_weighted_occupancy"][:20]
    S = set(top20)

    recs = full95()
    edges, models, indec = build_edges(recs)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    print(f"[full95] models={len(models)} pairs={len(recs)} edges={len(edges)} "
          f"bigSCC={len(big)} sizes={sorted((len(c) for c in big), reverse=True)}")
    for c in sorted(big, key=len, reverse=True):
        print(f"  SCC size={len(c)}")
    ring = set(max(big, key=len)) if big else set()
    tri_n, tris = count_triangles(models, edges)
    print(f"[full95] triangles={tri_n}")

    # 与既有 stage2b 产物对照
    if BIN95.is_file():
        b = json.loads(BIN95.read_text(encoding="utf-8"))
        print(f"[ref] stage2b cycle_analysis: n_models={b.get('n_models')} "
              f"n_big_scc={b.get('n_big_scc')} max_cycle={b.get('max_cycle')} "
              f"triangles={b.get('triangles')}")
        ref_ring = set(b["big_sccs"][0]) if b.get("big_sccs") else set()
        print(f"[ref] ring size={len(ref_ring)}; "
              f"本卡复现 ring 与既有 ring 交集={len(ring & ref_ring)}")

    print(f"\n[top20 v94] {top20}")
    print(f"[top20 v95] {top20_95}")
    print(f"[membership] Top20(v94) ∩ ring = {len(S & ring)}/20")
    print(f"[membership] Top20(v95) ∩ ring = {len(set(top20_95) & ring)}/20")

    # 环成员诱导子图的环（seed0）：这是"65 人环"本体的诱导子图
    if ring:
        sub = [r for r in recs if r["a"] in ring and r["b"] in ring]
        e2, m2, _ = build_edges(sub)
        adj2 = defaultdict(list)
        for (w, l) in e2:
            adj2[w].append(l)
        s2 = tarjan_scc(sorted(m2), adj2)
        b2 = [c for c in s2 if len(c) >= 3]
        t2, _ = count_triangles(m2, e2)
        print(f"\n[ring-induced seed0] ring_members={len(ring)} pairs={len(sub)} "
              f"edges={len(e2)} bigSCC={len(b2)} sizes={sorted((len(c) for c in b2), reverse=True)} "
              f"triangles={t2}")
        print(f"[ring-induced seed0] top20 within ring pairs = "
              f"{sum(1 for r in recs if r['a'] in S and r['b'] in S and r['a'] in ring and r['b'] in ring)}")

    out = {"ring_size": len(ring), "ring_members": sorted(ring),
           "top20_v94": top20, "top20_v95": top20_95,
           "top20_in_ring_v94": len(S & ring),
           "top20_in_ring_v95": len(set(top20_95) & ring)}
    (V11 / "ring_membership.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nWROTE", V11 / "ring_membership.json")


if __name__ == "__main__":
    main()
