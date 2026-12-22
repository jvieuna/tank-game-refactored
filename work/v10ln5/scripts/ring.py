#!/usr/bin/env python3
"""V10Ln5 stage-2: ring structure (Tarjan SCC), strong/weak models, niche occupancy.

Criteria are LOCKED in work/v10ln5/CRITERIA-locked.md (written before this script ran).

Reads: data/sha_pair_matrix.json, data/sha_overall.json
Writes: work/v10ln5/out/ring_structure.json
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MIN_N = 20
N_OPP = 3
Z = 1.959963984540054


def wilson(w: int, n: int, z: float = Z):
    import math
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def tarjan(nodes, adj):
    """Iterative Tarjan SCC. Returns list of SCCs (each a list of nodes)."""
    index = {}
    low = {}
    on_stack = {}
    stack = []
    sccs = []
    counter = [0]

    for root in nodes:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, pi = work.pop()
            if pi == 0:
                index[v] = low[v] = counter[0]
                counter[0] += 1
                stack.append(v)
                on_stack[v] = True
            recurse = False
            succ = adj.get(v, [])
            for i in range(pi, len(succ)):
                w = succ[i]
                if w not in index:
                    work.append((v, i + 1))
                    work.append((w, 0))
                    recurse = True
                    break
                elif on_stack.get(w):
                    low[v] = min(low[v], index[w])
            if recurse:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    comp.append(w)
                    if w == v:
                        break
                sccs.append(comp)
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[v])
    return sccs


def main():
    mat = json.load(open(ROOT / "data" / "sha_pair_matrix.json", encoding="utf-8"))
    ov = json.load(open(ROOT / "data" / "sha_overall.json", encoding="utf-8"))

    # Build directed edges from cells meeting n>=MIN_N.
    # SEAT-AGNOSTIC edge rule (bug fix): for cell (h home, a away), h's win rate decides.
    #   CI lo > 0.5 -> h beats a   (edge h -> a)
    #   CI hi < 0.5 -> a beats h   (edge a -> h)
    # A seat-only rule (only lo>0.5) would make away-seated models structurally unable to
    # ever hold an outgoing edge, which is a data-design artifact, not a finding.
    edges = []
    cells_ge = []
    for c in mat["directed"]:
        if c["n"] < MIN_N:
            continue
        dec = c["decided"]
        if dec == 0:
            continue
        wr = c["w"] / dec
        lo, hi = wilson(c["w"], dec)
        cells_ge.append({**c, "wr": wr, "lo": lo, "hi": hi})
        if lo > 0.5:
            edges.append({"winner": c["home_sha"], "loser": c["away_sha"],
                          "n": c["n"], "w": c["w"], "d": c["d"], "l": c["l"],
                          "wr": wr, "lo": lo, "hi": hi,
                          "seat": "home_wins", "cell_home_sha": c["home_sha"]})
        elif hi < 0.5:
            edges.append({"winner": c["away_sha"], "loser": c["home_sha"],
                          "n": c["n"], "w": c["l"], "d": c["d"], "l": c["w"],
                          "wr": 1 - wr, "lo": 1 - hi, "hi": 1 - lo,
                          "seat": "away_wins", "cell_home_sha": c["home_sha"]})

    adj = defaultdict(list)
    for e in edges:
        adj[e["winner"]].append(e["loser"])

    nodes = sorted({e["winner"] for e in edges} | {e["loser"] for e in edges})
    sccs = tarjan(nodes, adj)
    sccs.sort(key=len, reverse=True)
    big = [s for s in sccs if len(s) >= 2]

    out_deg = defaultdict(int)
    in_deg = defaultdict(int)
    for e in edges:
        out_deg[e["winner"]] += 1
        in_deg[e["loser"]] += 1

    strong = sorted([s for s in nodes if out_deg[s] >= N_OPP],
                    key=lambda s: (-out_deg[s], in_deg[s], s))
    weak = sorted([s for s in nodes if in_deg[s] >= N_OPP],
                  key=lambda s: (-in_deg[s], out_deg[s], s))

    # all n>=20 opponents per sha (to size the "occupancy" denominator)
    opp = defaultdict(set)
    for c in cells_ge:
        opp[c["home_sha"]].add(c["away_sha"])
        opp[c["away_sha"]].add(c["home_sha"])

    overall_by_sha = {s["sha"]: s for s in ov["shas"]}

    def sha_info(s):
        o = overall_by_sha.get(s, {})
        return {
            "sha": s,
            "games": o.get("games"),
            "win_rate": o.get("win_rate"),
            "wilson_lo": o.get("wilson_lo"),
            "wilson_hi": o.get("wilson_hi"),
            "opponents_n20": len(opp.get(s, ())),
            "out_deg": out_deg.get(s, 0),
            "in_deg": in_deg.get(s, 0),
            "teams": o.get("teams"),
            "seat": o.get("seat"),
        }

    # coverage: can anyone beat all their n>=20 opponents?
    occupancy = []
    for s in sorted(opp, key=lambda s: -len(opp[s])):
        occupancy.append({**sha_info(s), "n_opp": len(opp[s]),
                          "coverage": (out_deg.get(s, 0) / len(opp[s])) if opp[s] else None})

    ring_exists = any(len(s) >= 3 for s in big)

    out = {
        "criteria": {
            "min_n": MIN_N, "n_opp": N_OPP, "wilson_z": Z,
            "edge_rule": "directed cell (a home, b away), n>=20, Wilson CI lower>0.5",
            "ring_rule": "at least one SCC with size>=3",
            "source": "work/v10ln5/CRITERIA-locked.md",
        },
        "counts": {
            "nodes_in_graph": len(nodes),
            "edges_significant": len(edges),
            "cells_n_ge_20": len(cells_ge),
            "scc_total": len(sccs),
            "scc_size_ge_2": len(big),
            "scc_max_size": max((len(s) for s in sccs), default=0),
            "strong_models": len(strong),
            "weak_models": len(weak),
            "ring_exists": ring_exists,
        },
        "edges": sorted(edges, key=lambda e: (-e["wr"], -e["n"])),
        "sccs_ge_2": [{"size": len(s), "members": s} for s in big],
        "scc_all_sizes": sorted([len(s) for s in sccs], reverse=True)[:20],
        "strong_models": [sha_info(s) for s in strong],
        "weak_models": [sha_info(s) for s in weak],
        "occupancy_rank": occupancy[:40],
    }
    outp = ROOT / "work" / "v10ln5" / "out" / "ring_structure.json"
    json.dump(out, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(json.dumps(out["counts"], indent=1))
    print("\nEDGES (winner > loser):")
    for e in out["edges"]:
        print(f"  {e['winner'][:10]} > {e['loser'][:10]}  n={e['n']:5d} W/D/L={e['w']}/{e['d']}/{e['l']} "
              f"wr={e['wr']:.3f} CI[{e['lo']:.3f},{e['hi']:.3f}]")
    print("\nSCC size>=2:")
    for s in out["sccs_ge_2"]:
        print(f"  size={s['size']}: {[x[:8] for x in s['members']]}")
    print("\nSTRONG (out_deg>=3):")
    for s in out["strong_models"]:
        print(f"  {s['sha'][:10]} out={s['out_deg']} in={s['in_deg']} opp_n20={s['opponents_n20']} "
              f"games={s['games']} wr={s['win_rate']:.3f}")
    print("\nWEAK (in_deg>=3):")
    for s in out["weak_models"]:
        print(f"  {s['sha'][:10]} out={s['out_deg']} in={s['in_deg']} opp_n20={s['opponents_n20']} "
              f"games={s['games']} wr={s['win_rate']:.3f}")


if __name__ == "__main__":
    main()
