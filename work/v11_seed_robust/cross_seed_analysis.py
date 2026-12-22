#!/usr/bin/env python3
"""V11Ln8-3 · 跨 seed 环稳健性对账（判据写死，开跑前锁定）。

判据（来自任务书 issues/V11Ln8-3-seed-robustness-task.md §3，不许事后调）：
  - 边判据（与 V10Ln2-stage2 逐字节一致）：
      n >= 20；a 克 b ⟺ wilson_lo(a) > 0.5；b 克 a ⟺ wilson_hi(a) < 0.5；
      否则该对无判定（CI 跨 0.5）。
  - 环存在  = 长度 >= 3 的 SCC 在 >= 2 个 seed 下都出现
  - 环稳定  = 最大 SCC 成员 Jaccard 在 seed 间 >= 0.6
  - 三元环稳定 = 三元环集合在 seed 间重叠 >= 0.5
      （重叠度 = |A∩B| / |A∪B|，Jaccard 口径）

输入：
  work/v10ln2_stage2/all.jsonl            (seed 0, 94 人全量 → 取子集内 190 对)
  work/v11_seed_robust/seed1/all.jsonl    (seed 1, 子集 190 对)
  work/v11_seed_robust/seed2/all.jsonl    (seed 2, 子集 190 对)
输出：
  work/v11_seed_robust/cross_seed_analysis.json
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORK = ROOT / "work"
V11 = WORK / "v11_seed_robust"
STAGE2_ALL = WORK / "v10ln2_stage2" / "all.jsonl"
WEIGHTED = WORK / "v10ln2_stage2c" / "weighted_analysis.json"

N_GATE = 20
WILSON_LO = 0.5
WILSON_HI = 0.5

# ---- 锁定判据阈值 ----
JACCARD_STABLE = 0.6
TRIANGLE_OVERLAP_STABLE = 0.5
MIN_SEEDS_WITH_CYCLE = 2


def wilson(w: int, n: int, z: float = 1.96):
    if n <= 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def load_records(p: pathlib.Path):
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        out.append(json.loads(line))
    return out


def build_edges(recs):
    """返回 (edges, models, indecisive)。边 = (winner, loser) -> rec。"""
    edges = {}
    models = set()
    indecisive = []
    for r in recs:
        a, b = r["a"], r["b"]
        models.add(a); models.add(b)
        if r["n"] < N_GATE:
            indecisive.append((r, "n_gate"))
            continue
        lo = r.get("wilson_lo", 0.0)
        hi = r.get("wilson_hi", 1.0)
        if lo > WILSON_LO:
            edges[(a, b)] = r
        elif hi < WILSON_HI:
            edges[(b, a)] = r
        else:
            indecisive.append((r, "ci_straddles"))
    return edges, models, indecisive


def tarjan_scc(nodes, adj):
    index_counter = [0]; stack = []; lowlink = {}; index = {}; on_stack = {}
    result = []

    def strongconnect(v0):
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = index_counter[0]; lowlink[v] = index_counter[0]
                index_counter[0] += 1; stack.append(v); on_stack[v] = True
            recurse = False
            nbrs = adj.get(v, [])
            for i in range(pi, len(nbrs)):
                w = nbrs[i]
                if w not in index:
                    work[-1] = (v, i + 1); work.append((w, 0))
                    recurse = True; break
                elif on_stack.get(w):
                    lowlink[v] = min(lowlink[v], index[w])
            if recurse:
                continue
            if lowlink[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop(); on_stack[w] = False; comp.append(w)
                    if w == v:
                        break
                result.append(comp)
            work.pop()
            if work:
                pv, ppi = work[-1]
                lowlink[pv] = min(lowlink[pv], lowlink[v])

    for n in nodes:
        if n not in index:
            strongconnect(n)
    return result


def count_triangles(nodes, edges):
    """三元环（a->b->c->a），无序三元组去重。返回 (数量, 集合)。"""
    out_adj = defaultdict(set)
    for (w, l) in edges:
        out_adj[w].add(l)
    tris = set()
    for a in nodes:
        for b in out_adj[a]:
            for c in out_adj[b]:
                if c == a or c == b:
                    continue
                if a in out_adj[c]:
                    tris.add(tuple(sorted((a, b, c))))
    return len(tris), tris


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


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
    max_scc = max(big, key=len) if big else set()
    return {
        "label": label,
        "n_models": len(models),
        "n_pairs": len(recs),
        "total_games": sum(r["n"] for r in recs),
        "n_edges": len(edges),
        "n_indecisive": len(indecisive),
        "edge_density": len(edges) / max(1, len(recs)),
        "n_scc_total": len(sccs),
        "n_big_scc": len(big),
        "big_scc_sizes": sorted((len(c) for c in big), reverse=True),
        "max_cycle": max((len(c) for c in big), default=0),
        "max_scc_members": sorted(max_scc),
        "n_triangles": tri_n,
        "triangles": sorted(tri_set),
        "out_deg": dict(outd),
        "in_deg": dict(ind),
        "copeland": copeland,
        "ranked": ranked,
        "edges": sorted([list(e) for e in edges]),
    }


def main():
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    top20 = d["v94_decided"]["ranked_by_weighted_occupancy"][:20]
    S = set(top20)

    seeds = {}
    # seed 0: 从 stage2 全量里取子集内 190 对
    s0 = [r for r in load_records(STAGE2_ALL) if r["a"] in S and r["b"] in S]
    seeds["0"] = s0
    for sd in ("1", "2"):
        seeds[sd] = load_records(V11 / f"seed{sd}" / "all.jsonl")

    res = {}
    for sd, recs in seeds.items():
        res[sd] = analyze_seed(recs, f"seed{sd}")
        res[sd].pop("triangles")
        res[sd]["triangle_set"] = res[sd].get("triangle_set")

    tri_sets = {}
    for sd, recs in seeds.items():
        edges, models, _ = build_edges(recs)
        _, tris = count_triangles(models, edges)
        tri_sets[sd] = tris

    # ---- 跨 seed 对账 ----
    sds = sorted(seeds)
    # 1) 环存在：长度>=3 的 SCC 在 >=2 seed 出现
    seeds_with_cycle = [sd for sd in sds if res[sd]["n_big_scc"] >= 1]
    cycle_exists = len(seeds_with_cycle) >= MIN_SEEDS_WITH_CYCLE
    # 注意：判定"同一个环"是否跨 seed 出现 → 用最大 SCC 成员 Jaccard；
    # 若某 seed 完全无 SCC，则该 seed 不参与成员比较。
    scc_sets = {sd: set(res[sd]["max_scc_members"]) for sd in sds if res[sd]["n_big_scc"] >= 1}

    jacc = {}
    for i in range(len(sds)):
        for j in range(i + 1, len(sds)):
            a, b = sds[i], sds[j]
            if a in scc_sets and b in scc_sets:
                jacc[f"{a}|{b}"] = jaccard(scc_sets[a], scc_sets[b])
            else:
                jacc[f"{a}|{b}"] = None

    tri_overlap = {}
    for i in range(len(sds)):
        for j in range(i + 1, len(sds)):
            a, b = sds[i], sds[j]
            tri_overlap[f"{a}|{b}"] = jaccard(tri_sets[a], tri_sets[b])

    min_jacc = min((v for v in jacc.values() if v is not None), default=None)
    min_tri = min(tri_overlap.values(), default=None)

    cycle_stable = (min_jacc is not None and min_jacc >= JACCARD_STABLE)
    tri_stable = (min_tri is not None and min_tri >= TRIANGLE_OVERLAP_STABLE)

    if not cycle_exists:
        verdict = "环是 seed 假象（换 seed 后长度≥3 的 SCC 不再出现）"
    elif cycle_stable and tri_stable:
        verdict = "环跨 seed 稳定"
    elif cycle_stable and not tri_stable:
        verdict = "大环成员稳定但三元环结构不稳定（部分不稳）"
    else:
        verdict = "环不稳（跨 seed 成员重叠未达阈值）"

    out = {
        "criteria_locked": {
            "n_gate": N_GATE,
            "wilson_lo_threshold": WILSON_LO,
            "wilson_hi_threshold": WILSON_HI,
            "cycle_exists": f"长度>=3 的 SCC 在 >={MIN_SEEDS_WITH_CYCLE} 个 seed 下出现",
            "cycle_stable": f"最大 SCC 成员 Jaccard >= {JACCARD_STABLE}",
            "triangle_stable": f"三元环集合 seed 间重叠(Jaccard) >= {TRIANGLE_OVERLAP_STABLE}",
        },
        "subset": {"models": top20, "n_models": len(top20),
                   "pairs_per_seed": len(seeds["0"])},
        "per_seed": {sd: {k: v for k, v in res[sd].items()} for sd in sds},
        "triangle_sets": {sd: sorted(tri_sets[sd]) for sd in sds},
        "cross_seed": {
            "seeds_with_cycle": seeds_with_cycle,
            "cycle_exists": cycle_exists,
            "max_scc_jaccard": jacc,
            "min_max_scc_jaccard": min_jacc,
            "triangle_overlap": tri_overlap,
            "min_triangle_overlap": min_tri,
            "cycle_stable": cycle_stable,
            "triangle_stable": tri_stable,
            "verdict": verdict,
        },
    }
    (V11 / "cross_seed_analysis.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["cross_seed"], ensure_ascii=False, indent=2))
    for sd in sds:
        r = res[sd]
        print(f"seed{sd}: models={r['n_models']} pairs={r['n_pairs']} games={r['total_games']} "
              f"edges={r['n_edges']} indecisive={r['n_indecisive']} bigSCC={r['n_big_scc']} "
              f"maxcycle={r['max_cycle']} tri={r['n_triangles']}")
    print("WROTE", V11 / "cross_seed_analysis.json")


if __name__ == "__main__":
    main()
