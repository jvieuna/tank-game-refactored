#!/usr/bin/env python3
"""V11Ln8-3 · 跨 seed 环稳健性对账（判据写死，开跑前锁定）。

判据（来自任务书 issues/V11Ln8-3-seed-robustness-task.md §3，不许事后调）：
  - 边判据（与 V10Ln2-stage2 逐字节一致）：
      n >= 20；a 克 b ⟺ wilson_lo(a) > 0.5；b 克 a ⟺ wilson_hi(a) < 0.5；
      否则该对无判定（CI 跨 0.5）。
  - 环存在  = 长度 >= 3 的 SCC 在 >= 2 个 seed 下都出现
  - 环稳定  = 最大 SCC 成员 Jaccard 在 seed 间 >= 0.6
  - 三元环稳定 = 三元环集合在 seed 间重叠 >= 0.5（重叠度 = |A∩B| / |A∪B|）

三种子集各自独立对账：
  top20_literal  : weighted_analysis.json 的 ranked_by_weighted_occupancy 前 20
  top20_faithful : 环内加权占据度 Top20（真正属于 65 人环的 20 个）
  ring65         : 65 人环成员全体（2080 对）—— 判定「环存在/稳定」的有效检验
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_seed_analysis import (build_edges, tarjan_scc, count_triangles,  # noqa: E402
                                 load_records, ROOT, WORK, V11, STAGE2_ALL,
                                 WEIGHTED, JACCARD_STABLE, TRIANGLE_OVERLAP_STABLE,
                                 MIN_SEEDS_WITH_CYCLE, N_GATE, WILSON_LO, WILSON_HI)

S2B = WORK / "v10ln2_stage2b" / "all.jsonl"
RING = HERE / "ring_membership.json"


def jaccard(a: set, b: set) -> float:
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


def subset_models(subset: str) -> list[str]:
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    if subset == "top20_literal":
        return d["v94_decided"]["ranked_by_weighted_occupancy"][:20]
    rm = json.loads(RING.read_text(encoding="utf-8"))
    ring = set(rm["ring_members"])
    if subset == "ring65":
        return list(rm["ring_members"])
    if subset == "top20_faithful":
        rows = {r["model"]: r for r in d["v94_decided"]["models"]}
        scored = [(rows[m]["weighted_occupancy_in_ring"], m) for m in ring if m in rows]
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [m for _, m in scored[:20]]
    raise ValueError(subset)


def analyze_seed(recs, label):
    edges, models, indecisive = build_edges(recs)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    tri_n, tri_set = count_triangles(models, edges)
    outd = defaultdict(int); ind = defaultdict(int)
    for (w, l) in edges:
        outd[w] += 1; ind[l] += 1
    copeland = {m: outd[m] - ind[m] for m in models}
    ranked = sorted(models, key=lambda m: (-copeland[m], -outd[m], m))
    max_scc = set(max(big, key=len)) if big else set()
    # 环内加权占据度（对该 seed 的 SCC 内部重新算）
    occ_in = {}
    if big:
        comp = max(big, key=len)
        for m in comp:
            beaten = sum(1 for x in comp if x != m and (m, x) in edges)
            occ_in[m] = beaten / (len(comp) - 1)
    return {
        "label": label,
        "n_models": len(models),
        "n_pairs": len(recs),
        "total_games": sum(r["n"] for r in recs),
        "n_edges": len(edges),
        "n_indecisive": len(indecisive),
        "n_decisive_pairs": len(edges),
        "edge_density": len(edges) / max(1, len(recs)),
        "n_scc_total": len(sccs),
        "n_big_scc": len(big),
        "big_scc_sizes": sorted((len(c) for c in big), reverse=True),
        "max_cycle": max((len(c) for c in big), default=0),
        "max_scc_members": sorted(max_scc),
        "n_triangles": tri_n,
        "triangle_set": tri_set,
        "out_deg": dict(outd), "in_deg": dict(ind),
        "copeland": copeland, "ranked": ranked,
        "occ_in_ring": occ_in,
        "edges": sorted([list(e) for e in edges]),
    }


def run_subset(subset: str, seed_recs: dict[str, list]):
    sds = sorted(seed_recs)
    res = {sd: analyze_seed(seed_recs[sd], f"seed{sd}") for sd in sds}
    tri_sets = {sd: res[sd]["triangle_set"] for sd in sds}

    scc_sets = {sd: set(res[sd]["max_scc_members"]) for sd in sds if res[sd]["n_big_scc"] >= 1}
    seeds_with_cycle = [sd for sd in sds if res[sd]["n_big_scc"] >= 1]
    cycle_exists = len(seeds_with_cycle) >= MIN_SEEDS_WITH_CYCLE

    jacc = {}; tri_ov = {}
    for i in range(len(sds)):
        for j in range(i + 1, len(sds)):
            a, b = sds[i], sds[j]
            jacc[f"{a}|{b}"] = (jaccard(scc_sets[a], scc_sets[b])
                                if a in scc_sets and b in scc_sets else None)
            tri_ov[f"{a}|{b}"] = jaccard(tri_sets[a], tri_sets[b])
    min_j = min((v for v in jacc.values() if v is not None), default=None)
    min_t = min(tri_ov.values(), default=None)

    cycle_stable = min_j is not None and min_j >= JACCARD_STABLE
    tri_stable = min_t is not None and min_t >= TRIANGLE_OVERLAP_STABLE

    if not cycle_exists:
        verdict = "环不存在（无 seed 出现长度≥3 的 SCC）"
    elif cycle_stable and tri_stable:
        verdict = "环跨 seed 稳定"
    elif cycle_stable and not tri_stable:
        verdict = "大环成员跨 seed 稳定，但三元环结构跨 seed 不稳定（部分不稳）"
    else:
        verdict = "环不稳：跨 seed 成员重叠未达 Jaccard 0.6 阈值"

    # 环成员交集（跨 seed 共有成员）
    common = None
    if scc_sets:
        common = set.intersection(*scc_sets.values())

    out = {
        "subset": subset,
        "n_models": len(subset_models(subset)),
        "per_seed": {sd: {k: v for k, v in res[sd].items()
                          if k not in ("triangle_set",)} for sd in sds},
        "triangle_sets": {sd: sorted(tri_sets[sd]) for sd in sds},
        "cross_seed": {
            "seeds_with_cycle": seeds_with_cycle,
            "cycle_exists": cycle_exists,
            "max_scc_jaccard": jacc,
            "min_max_scc_jaccard": min_j,
            "triangle_overlap": tri_ov,
            "min_triangle_overlap": min_t,
            "cycle_stable": cycle_stable,
            "triangle_stable": tri_stable,
            "common_ring_members": sorted(common) if common is not None else [],
            "verdict": verdict,
        },
    }
    return out


def main():
    sds = ["0", "1", "2"]
    results = {}

    # --- top20_literal ---
    S = set(subset_models("top20_literal"))
    seed_recs = {
        "0": [r for r in load_records(STAGE2_ALL) if r["a"] in S and r["b"] in S],
        "1": load_records(V11 / "seed1" / "all.jsonl"),
        "2": load_records(V11 / "seed2" / "all.jsonl"),
    }
    results["top20_literal"] = run_subset("top20_literal", seed_recs)

    # --- top20_faithful ---
    S = set(subset_models("top20_faithful"))
    seed_recs = {
        "0": [r for r in load_records(STAGE2_ALL) if r["a"] in S and r["b"] in S],
        "1": load_records(V11 / "top20_faithful" / "seed1" / "all.jsonl"),
        "2": load_records(V11 / "top20_faithful" / "seed2" / "all.jsonl"),
    }
    results["top20_faithful"] = run_subset("top20_faithful", seed_recs)

    # --- ring65 ---
    S = set(subset_models("ring65"))
    seed_recs = {
        "0": [r for r in load_records(STAGE2_ALL) if r["a"] in S and r["b"] in S],
        "1": load_records(V11 / "ring65" / "seed1" / "all.jsonl"),
        "2": load_records(V11 / "ring65" / "seed2" / "all.jsonl"),
    }
    results["ring65"] = run_subset("ring65", seed_recs)

    out = {
        "criteria_locked": {
            "n_gate": N_GATE,
            "wilson_lo_threshold": WILSON_LO,
            "wilson_hi_threshold": WILSON_HI,
            "cycle_exists": f"长度>=3 的 SCC 在 >={MIN_SEEDS_WITH_CYCLE} 个 seed 下出现",
            "cycle_stable": f"最大 SCC 成员 Jaccard >= {JACCARD_STABLE}",
            "triangle_stable": f"三元环集合 seed 间重叠(Jaccard) >= {TRIANGLE_OVERLAP_STABLE}",
        },
        "subsets": results,
    }
    (V11 / "cross_seed_analysis.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, r in results.items():
        print(f"\n===== {name} =====")
        for sd in sds:
            p = r["per_seed"][sd]
            print(f"  seed{sd}: models={p['n_models']} pairs={p['n_pairs']} games={p['total_games']} "
                  f"edges={p['n_edges']} indecisive={p['n_indecisive']} bigSCC={p['n_big_scc']} "
                  f"sizes={p['big_scc_sizes']} maxcycle={p['max_cycle']} tri={p['n_triangles']}")
        print("  cross_seed:", json.dumps(r["cross_seed"], ensure_ascii=False))
    print("\nWROTE", V11 / "cross_seed_analysis.json")


if __name__ == "__main__":
    main()
