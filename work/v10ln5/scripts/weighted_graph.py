#!/usr/bin/env python3
"""V10Ln5b: weighted (win-rate) dominance graph over collector online pairs.

READ-ONLY analysis. Reuses:
  data/sha_pair_matrix.json   (directed cells, n>=20 subset)
  data/sha_overall.json       (per-sha overall + seat split)
  work/v10ln5/out/ring_structure.json  (binary graph, cross-check only; NOT modified)

Criteria (LOCKED, see issues/V10Ln5b-weighted-graph-task.md + work/v10ln5/CRITERIA-locked.md):
  - MIN_N = 20 per directed cell
  - Wilson 95% CI (z=1.959964); significant if CI bound on one side is beyond 0.5
      cell(home,away):  CI lo > 0.5  -> edge home->away (winner = home)
                       CI hi < 0.5  -> edge away->home (winner = away)
                       otherwise      -> no edge (indecisive)
    (seat-agnostic direction rule, identical to Ln5 ring.py; Ln2-stage2 uses the same)
  - edge weight = winner's win_rate in that cell, draws excluded from denominator
    win_rate = W/(W+L), win_rate_loser = 1 - win_rate (same cell, same denominator rule)
  - second (separately reported) criterion: point-estimate graph, win_rate > 0.5
    regardless of CI, used only to look for weighted cycles / hardest triangle.

Writes:
  work/v10ln5/out/weighted_graph.json
  work/v10ln5/out/weighted_graph.png       (weighted dominance graph)
  work/v10ln5/out/weight_distribution.png  (histogram + role strata)
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "work" / "v10ln5" / "out"
MIN_N = 20
Z = 1.959963984540054


def wilson(w: int, n: int, z: float = Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main():
    mat = json.load(open(ROOT / "data" / "sha_pair_matrix.json", encoding="utf-8"))
    ov = json.load(open(ROOT / "data" / "sha_overall.json", encoding="utf-8"))
    ring = json.load(open(OUT / "ring_structure.json", encoding="utf-8"))
    overall_by_sha = {s["sha"]: s for s in ov["shas"]}

    # ---------------- 1. build weighted edges (identical edge set to Ln5) -------------
    edges = []
    cells_ge = []
    for c in mat["directed"]:
        if c["n"] < MIN_N:
            continue
        dec = c["decided"]
        if dec == 0:
            continue
        wr_home = c["w"] / dec
        lo, hi = wilson(c["w"], dec)
        cells_ge.append({**c, "wr": wr_home, "lo": lo, "hi": hi})
        if lo > 0.5:
            e = {"winner": c["home_sha"], "loser": c["away_sha"],
                 "n": c["n"], "w": c["w"], "d": c["d"], "l": c["l"],
                 "win_rate": wr_home, "wilson_lo": lo, "wilson_hi": hi,
                 "win_rate_loser": c["l"] / dec,
                 "seat": "home_wins", "cell_home_sha": c["home_sha"],
                 "cell_away_sha": c["away_sha"],
                 "weight": wr_home}
        elif hi < 0.5:
            e = {"winner": c["away_sha"], "loser": c["home_sha"],
                 "n": c["n"], "w": c["l"], "d": c["d"], "l": c["w"],
                 "win_rate": c["l"] / dec, "wilson_lo": 1 - hi, "wilson_hi": 1 - lo,
                 "win_rate_loser": c["w"] / dec,
                 "seat": "away_wins", "cell_home_sha": c["home_sha"],
                 "cell_away_sha": c["away_sha"],
                 "weight": c["l"] / dec}
        else:
            continue
        edges.append(e)

    # ---------------- 2. cross-check against binary graph ----------------------------
    mine = {(e["winner"], e["loser"]): e for e in edges}
    theirs = {(e["winner"], e["loser"]): e for e in ring["edges"]}
    only_mine = sorted(set(mine) - set(theirs))
    only_theirs = sorted(set(theirs) - set(mine))
    mism = []
    for k in sorted(set(mine) & set(theirs)):
        a, b = mine[k], theirs[k]
        diffs = {}
        for f in ("n", "w", "d", "l"):
            if a[f] != b[f]:
                diffs[f] = [a[f], b[f]]
        for f, bf in (("win_rate", "wr"), ("wilson_lo", "lo"), ("wilson_hi", "hi")):
            if abs(a[f] - b[bf]) > 1e-9:
                diffs[f] = [a[f], b[bf]]
        if a["seat"] != b["seat"]:
            diffs["seat"] = [a["seat"], b["seat"]]
        if diffs:
            mism.append({"edge": list(k), "diffs": diffs})
    crosscheck = {
        "weighted_edges": len(edges),
        "binary_edges": len(ring["edges"]),
        "edge_sets_identical": (not only_mine) and (not only_theirs) and not mism,
        "only_in_weighted": [list(k) for k in only_mine],
        "only_in_binary": [list(k) for k in only_theirs],
        "field_mismatches": mism,
        "weight_rule": "weight = winner win_rate = W/(W+L) in the cell; draws excluded",
        "win_rate_loser_rule": "loser win rate in same cell = L/(W+L)",
    }

    # ---------------- 3. graph stats -------------------------------------------------
    nodes = sorted({e["winner"] for e in edges} | {e["loser"] for e in edges})
    out_deg = defaultdict(int)
    in_deg = defaultdict(int)
    for e in edges:
        out_deg[e["winner"]] += 1
        in_deg[e["loser"]] += 1

    # seat profile per node: how it wins / loses
    seat_prof = defaultdict(lambda: {"win_home": 0, "win_away": 0, "lose_home": 0, "lose_away": 0})
    for e in edges:
        sp = seat_prof[e["winner"]]
        sp["win_home" if e["seat"] == "home_wins" else "win_away"] += 1
        sp = seat_prof[e["loser"]]
        # loser sat on the seat opposite the winner
        sp["lose_away" if e["seat"] == "home_wins" else "lose_home"] += 1

    N_OPP = 3  # Ln5 locked value

    def role_of(sha):
        sp = seat_prof[sha]
        od, idg = out_deg.get(sha, 0), in_deg.get(sha, 0)
        tier = ("champion" if od >= N_OPP else
                "challenger" if idg >= N_OPP else "middle")
        seat_tag = None
        if sp["win_home"] == 0 and sp["win_away"] > 0:
            seat_tag = "pure_win_as_away"
        elif sp["win_away"] == 0 and sp["win_home"] > 0:
            seat_tag = "pure_win_as_home"
        elif sp["lose_home"] == 0 and sp["lose_away"] > 0:
            seat_tag = "pure_lose_as_away"
        elif sp["lose_away"] == 0 and sp["lose_home"] > 0:
            seat_tag = "pure_lose_as_home"
        elif sp["win_home"] + sp["win_away"] == 0:
            seat_tag = "pure_lose_as_home" if sp["lose_home"] else "pure_lose_as_away"
        else:
            seat_tag = "mixed_seat"
        return tier, seat_tag

    # edge-level role stats: weight of edges whose winner is a champion vs whose loser is a challenger
    champ_edge_w, chall_edge_w, mid_edge_w = [], [], []
    loser_tier_w = {"champion": [], "middle": [], "challenger": []}
    for e in edges:
        wt, _ = role_of(e["winner"])
        lt, _ = role_of(e["loser"])
        if wt == "champion":
            champ_edge_w.append(e["win_rate"])
        elif wt == "middle":
            mid_edge_w.append(e["win_rate"])
        if lt == "challenger":
            chall_edge_w.append(e["win_rate"])
        loser_tier_w[lt].append(e["win_rate"])
    # seat tag based edge comparison
    champ_pure_away_w, champ_pure_home_w = [], []
    loser_pure_home_w, loser_pure_away_w = [], []
    for e in edges:
        _, tag = role_of(e["winner"])
        if tag == "pure_win_as_away":
            champ_pure_away_w.append(e["win_rate"])
        elif tag == "pure_win_as_home":
            champ_pure_home_w.append(e["win_rate"])
        _, ltag = role_of(e["loser"])
        if ltag == "pure_lose_as_home":
            loser_pure_home_w.append(e["win_rate"])
        elif ltag == "pure_lose_as_away":
            loser_pure_away_w.append(e["win_rate"])

    def stats(xs):
        if not xs:
            return None
        xs = sorted(xs)
        return {"n": len(xs), "mean": sum(xs) / len(xs), "median": xs[len(xs) // 2],
                "min": xs[0], "max": xs[-1]}

    # weight distribution buckets (locked: 碾压 >=0.8, 小胜 0.5-0.6, mid 0.6-0.8)
    buckets = {"crush_ge_0.8": 0, "mid_0.6_0.8": 0, "close_0.5_0.6": 0}
    for e in edges:
        wr = e["win_rate"]
        if wr >= 0.8:
            buckets["crush_ge_0.8"] += 1
        elif wr >= 0.6:
            buckets["mid_0.6_0.8"] += 1
        else:
            buckets["close_0.5_0.6"] += 1

    # ---------------- 4. weighted occupancy (vs Ln5 binary occupancy) -----------------
    wocc = defaultdict(float)
    occ_opp = defaultdict(set)
    for e in edges:
        wocc[e["winner"]] += e["win_rate"] - 0.5
        occ_opp[e["winner"]].add(e["loser"])
    # denominator: all n>=20 opponents (same as Ln5 occupancy_rank.n_opp)
    opp_all = defaultdict(set)
    for c in cells_ge:
        opp_all[c["home_sha"]].add(c["away_sha"])
        opp_all[c["away_sha"]].add(c["home_sha"])

    bin_occ = {r["sha"]: r for r in ring["occupancy_rank"]}
    weighted_rank = []
    for s in sorted(wocc, key=lambda s: (-wocc[s], -out_deg[s], s)):
        n_opp = len(opp_all.get(s, ()))
        max_w = 0.5 * max(1, len(occ_opp[s]))
        weighted_rank.append({
            "sha": s, "weighted_occupancy": wocc[s],
            "weighted_coverage": (wocc[s] / max_w) if max_w else None,
            "n_opp": n_opp, "beaten_opponents": len(occ_opp[s]),
            "out_deg": out_deg.get(s, 0), "in_deg": in_deg.get(s, 0),
            "binary_coverage": bin_occ.get(s, {}).get("coverage"),
            "binary_rank": next((i + 1 for i, r in enumerate(ring["occupancy_rank"])
                                 if r["sha"] == s), None),
        })

    # rank movement: binary rank (by out_deg) vs weighted rank
    bin_rank_by_outdeg = [r["sha"] for r in ring["occupancy_rank"]]
    bin_rank = {s: i + 1 for i, s in enumerate(bin_rank_by_outdeg)}
    for r in weighted_rank:
        r["binary_rank_by_outdeg"] = bin_rank.get(r["sha"])
        if r["binary_rank_by_outdeg"]:
            r["rank_delta"] = r["binary_rank_by_outdeg"] - \
                next(i + 1 for i, x in enumerate(weighted_rank) if x["sha"] == r["sha"])
        else:
            r["rank_delta"] = None

    # ---------------- 5. weighted connectivity: two criteria --------------------------
    # (a) significant-edge graph (same edges as binary) -> SCC via Tarjan-ish (networkx)
    import networkx as nx
    G = nx.DiGraph()
    for e in edges:
        G.add_edge(e["winner"], e["loser"], weight=e["win_rate"], seat=e["seat"], n=e["n"])
    sccs = [sorted(s) for s in nx.strongly_connected_components(G)]
    sccs.sort(key=len, reverse=True)
    scc_ge2 = [s for s in sccs if len(s) >= 2]
    scc_ge3 = [s for s in sccs if len(s) >= 3]
    # longest path in DAG / cycles count
    try:
        dag = nx.is_directed_acyclic_graph(G)
    except Exception:
        dag = None
    n_cycles = None
    try:
        n_cycles = len(list(nx.simple_cycles(G)))
    except Exception:
        n_cycles = None

    # max-product path (weighted path where node value = product of edge win_rate),
    # computed on the SIGNIFICANT graph (DAG -> longest path in product space)
    # node value: max over paths ending at v of product of edge win_rates
    topo = list(nx.topological_sort(G)) if dag else []
    # max-product path among paths with >=1 edge (product of edge win_rates).
    # (A length-0 path has empty product 1.0 and is excluded, else it always wins.)
    best_prod = {}
    best_path = {}
    for v in topo:
        in_eds = list(G.in_edges(v, data=True))
        if not in_eds:
            continue
        bp, bpth = 0.0, [v]
        for u, _k, d in in_eds:
            p = best_prod.get(u, 1.0) * d["weight"]
            if p > bp:
                bp, bpth = p, best_path.get(u, [u]) + [v]
        if bp > 0:
            best_prod[v] = bp
            best_path[v] = bpth
    max_path_node = max(best_prod, key=lambda v: best_prod[v]) if best_prod else None
    max_path = {"node": max_path_node, "product": best_prod.get(max_path_node),
                "path": best_path.get(max_path_node, []),
                "path_len": len(best_path.get(max_path_node, [])) - 1,
                "note": "empty (length-0) path excluded: its product is trivially 1.0"}
    # longest chain (edge count) in the significant DAG, and its min edge weight
    chain_len = {}
    chain_path = {}
    for v in topo:
        cl, cp = 0, [v]
        for u, _k, d in G.in_edges(v, data=True):
            if chain_len.get(u, 0) + 1 > cl:
                cl, cp = chain_len.get(u, 0) + 1, chain_path[u] + [v]
        chain_len[v] = cl
        chain_path[v] = cp
    cl_node = max(chain_len, key=lambda v: chain_len[v]) if chain_len else None
    longest_chain = {"node": cl_node, "edges": chain_len.get(cl_node),
                     "path": chain_path.get(cl_node, []),
                     "min_edge_weight": min(
                         (G[u][v]["weight"] for u, v in zip(chain_path[cl_node][:-1],
                                                         chain_path[cl_node][1:])), default=None),
                     "mean_edge_weight": (
                         sum(G[u][v]["weight"] for u, v in zip(chain_path[cl_node][:-1],
                                                             chain_path[cl_node][1:]))
                         / max(1, chain_len.get(cl_node, 0)) if cl_node else None)}

    # (b) point-estimate graph: win_rate > 0.5 on either side of every n>=20 cell
    #     (ignores significance) -> cycles + hardest triangle by product of 3 win rates
    G2 = nx.DiGraph()
    pe = []
    for c in cells_ge:
        wr_home = c["w"] / c["decided"]
        if wr_home > 0.5:
            G2.add_edge(c["home_sha"], c["away_sha"], weight=wr_home)
            pe.append((c["home_sha"], c["away_sha"], wr_home))
        else:
            G2.add_edge(c["away_sha"], c["home_sha"], weight=1 - wr_home)
            pe.append((c["away_sha"], c["home_sha"], 1 - wr_home))
    sccs2 = [sorted(s) for s in nx.strongly_connected_components(G2)]
    sccs2.sort(key=len, reverse=True)
    scc2_ge3 = [s for s in sccs2 if len(s) >= 3]
    # all simple cycles in G2 (length<=6) + cycle weight stats
    all_cycles = []
    try:
        all_cycles = [list(c) for c in nx.simple_cycles(G2, length_bound=6)]
    except Exception:
        all_cycles = []
    cyc_stats = []
    for c in all_cycles:
        if len(c) < 2:
            continue
        wts = [G2[c[i]][c[(i + 1) % len(c)]]["weight"] for i in range(len(c))]
        cyc_stats.append({"length": len(c), "members": c, "min_weight": min(wts),
                           "product": math.prod(wts), "mean_weight": sum(wts) / len(wts)})
    cyc_stats.sort(key=lambda x: (-x["min_weight"], -x["product"]))
    cycle_len_hist = defaultdict(int)
    for cs in cyc_stats:
        cycle_len_hist[cs["length"]] += 1

    # directed 3-cycles (from the cycle enumeration; nx.triangles is undirected-only)
    tri_list = []
    for cyc_members in sorted({tuple(sorted(c)) for c in all_cycles if len(c) == 3}):
        a, b, c = cyc_members
        # find the orientation that forms a directed 3-cycle
        for perm in ((a, b, c), (a, c, b)):
            x, y, z = perm
            if G2.has_edge(x, y) and G2.has_edge(y, z) and G2.has_edge(z, x):
                tri_list.append({
                    "members": [x, y, z],
                    "cycle_order": [x, y, z],
                    "rates": {"%s>%s" % (x[:8], y[:8]): G2[x][y]["weight"],
                              "%s>%s" % (y[:8], z[:8]): G2[y][z]["weight"],
                              "%s>%s" % (z[:8], x[:8]): G2[z][x]["weight"]},
                    "product": G2[x][y]["weight"] * G2[y][z]["weight"] * G2[z][x]["weight"],
                })
                break
    tri_list.sort(key=lambda t: -t["product"])
    hardest_tri = tri_list[0] if tri_list else None

    # also: does the point-estimate graph contain a cycle? and max-product cycle
    try:
        cyc = nx.find_cycle(G2, orientation="original")
        cycle_found = True
    except Exception:
        cyc = None
        cycle_found = False

    # ---- hardest 3-model TRIANGLE in the underlying pair graph (not necessarily cyclic):
    # three models whose three unordered pairs ALL have an n>=20 cell.  Weight = product of
    # the three pairwise winner win rates.  Also a transitive-significance variant.
    pair_cell = {}
    for c in cells_ge:
        wr_home = c["w"] / c["decided"]
        if wr_home > 0.5:
            pair_cell[frozenset((c["home_sha"], c["away_sha"]))] = (c["home_sha"], c["away_sha"], wr_home)
        else:
            pair_cell[frozenset((c["home_sha"], c["away_sha"]))] = (c["away_sha"], c["home_sha"], 1 - wr_home)
    adj_pairs = defaultdict(list)
    for k, (w, l, wr) in pair_cell.items():
        adj_pairs[w].append((l, wr))
    tri_full = []
    for a in list(adj_pairs):
        nbrs = adj_pairs[a]
        for i in range(len(nbrs)):
            for j in range(i + 1, len(nbrs)):
                b, wr_ab = nbrs[i]
                c, wr_ac = nbrs[j]
                k = frozenset((b, c))
                if k not in pair_cell:
                    continue
                wr_bc = pair_cell[k][2]
                prod = wr_ab * wr_ac * wr_bc
                # transitive form: one model beats both others
                beats = [w for w in (a, b, c) if sum(1 for l, _ in adj_pairs[w]
                                                  if l in (a, b, c) and l != w) >= 2]
                tri_full.append({"members": sorted([a, b, c]),
                                 "rates": {"%s>%s" % (a[:8], b[:8]): wr_ab,
                                           "%s>%s" % (a[:8], c[:8]): wr_ac,
                                           "%s>%s" % (b[:8], c[:8]): wr_bc},
                                 "product": prod, "transitive_top": beats[0] if len(beats) == 1 else None})
    tri_full.sort(key=lambda t: -t["product"])
    # significant-edge version: all three unordered pairs of the triangle are
    # significant edges in G (in whatever orientation they actually take).
    def sig_pair(x, y):
        return G.has_edge(x, y) or G.has_edge(y, x)

    tri_sig = []
    for t in tri_full:
        m = t["members"]
        if all(sig_pair(x, y) for x, y in ((m[0], m[1]), (m[0], m[2]), (m[1], m[2]))):
            tri_sig.append(t)
    tri_sig.sort(key=lambda t: -t["product"])

    # ---- CORRECTED near-3-cycle scan (Ln5 ring_robust.py had a dict-unpacking bug that
    #      made its near-cycle count structurally 0; this re-derives it correctly).
    #      Logic: A>B and B>C are SIGNIFICANT edges; the A-vs-C cell exists and the
    #      point estimate goes AGAINST the order (C>A).
    sig_pairs = {(e["winner"], e["loser"]): e for e in edges}
    # per unordered pair: point-estimate winner + rate (regardless of significance)
    pair_point = {}
    for c in cells_ge:
        wr_home = c["w"] / c["decided"]
        w, l, wr = (c["home_sha"], c["away_sha"], wr_home) if wr_home > 0.5 else \
                   (c["away_sha"], c["home_sha"], 1 - wr_home)
        pair_point[frozenset((c["home_sha"], c["away_sha"]))] = {
            "winner": w, "loser": l, "wr": wr, "n": c["n"], "w": c["w"], "d": c["d"],
            "lo": c["wilson_lo"], "hi": c["wilson_hi"]}
    in_sig = defaultdict(list)
    out_sig = defaultdict(list)
    for (a, b) in sig_pairs:
        in_sig[b].append(a)
        out_sig[a].append(b)
    near_cycles = []
    seen = set()
    for b in sorted(set(in_sig) | set(out_sig)):
        for a in in_sig.get(b, ()):
            for c2 in out_sig.get(b, ()):
                if c2 == a:
                    continue
                key = frozenset((a, c2))
                if key not in pair_point:
                    continue
                pp = pair_point[key]
                if pp["winner"] != c2:       # only "against the order" cases count
                    continue
                triple = tuple(sorted((a, b, c2)))
                if triple in seen:
                    continue
                seen.add(triple)
                kind = "TRUE_3CYCLE" if (c2, a) in sig_pairs else "ns_against_order"
                near_cycles.append({
                    "kind": kind, "a": a, "b": b, "c": c2,
                    "c_over_a_n": pp["n"], "c_over_a_wr": pp["wr"],
                    "c_over_a_lo": pp["lo"], "c_over_a_hi": pp["hi"],
                })
    near_cycles.sort(key=lambda x: (-x["c_over_a_wr"], -x["c_over_a_n"]))
    near_true = [x for x in near_cycles if x["kind"] == "TRUE_3CYCLE"]
    near_ns = [x for x in near_cycles if x["kind"] == "ns_against_order"]

    # ---------------- 5b. significance of the strata differences + near-cycle null ----
    seat_weight = {"home_wins": [], "away_wins": []}
    for e in edges:
        seat_weight[e["seat"]].append(e["win_rate"])

    def mann_whitney(a, b):
        """Two-sided p for 'a stochastically > b' (normal approx, ties corrected)."""
        import random
        a, b = list(a), list(b)
        if len(a) < 3 or len(b) < 3:
            return None
        combined = [(v, 0) for v in a] + [(v, 1) for v in b]
        ranks = [0.0] * len(combined)
        order = sorted(range(len(combined)), key=lambda i: combined[i][0])
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and combined[order[j + 1]][0] == combined[order[i]][0]:
                j += 1
            r = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                ranks[order[k]] = r
            i = j + 1
        r1 = sum(ranks[k] for k in range(len(combined)) if combined[k][1] == 0)
        n1, n2 = len(a), len(b)
        u1 = r1 - n1 * (n1 + 1) / 2.0
        mu = n1 * n2 / 2.0
        sigma = (n1 * n2 * (n1 + n2 + 1) / 12.0) ** 0.5
        if sigma == 0:
            return None
        z = (u1 - mu) / sigma
        # two-sided normal p
        import math
        p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
        return {"z": z, "p_two_sided": p, "u": u1, "n_a": n1, "n_b": n2}

    # edge weight sets by winner tier
    win_tier_w = {"champion": [], "middle": [], "challenger": []}
    for e in edges:
        win_tier_w[role_of(e["winner"])[0]].append(e["win_rate"])
    strata_tests = {
        "champion_vs_middle": mann_whitney(win_tier_w["champion"], win_tier_w["middle"]),
        "champion_vs_challenger": mann_whitney(win_tier_w["champion"], win_tier_w["challenger"]),
        "champion_vs_challenger_via_loser": mann_whitney(champ_edge_w, chall_edge_w),
        "pure_win_as_away_vs_pure_win_as_home": mann_whitney(champ_pure_away_w, champ_pure_home_w),
        "seat_home_wins_vs_away_wins": mann_whitney(seat_weight["home_wins"], seat_weight["away_wins"]),
        "winner_tier_vs_loser_tier": mann_whitney(
            [e["win_rate"] for e in edges if role_of(e["winner"])[0] == "champion"],
            [e["win_rate"] for e in edges if role_of(e["loser"])[0] == "champion"]),
    }

    # null probability of the hardest near-cycle's counter-edge (binomial, p=0.5)
    near_cycle_null = []
    for x in near_ns[:10]:
        n, k = x["c_over_a_n"], round(x["c_over_a_wr"] * x["c_over_a_n"])
        # P(X >= k | n, p=0.5) two-sided-ish: P(X>=k) + P(X<=n-k)
        p_hi = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
        p_lo = sum(math.comb(n, i) for i in range(0, n - k + 1)) / 2 ** n
        near_cycle_null.append({"members": [x["a"], x["b"], x["c"]], "n": n, "k_wins": k,
                                "point_wr": x["c_over_a_wr"],
                                "wilson_lo": x["c_over_a_lo"], "wilson_hi": x["c_over_a_hi"],
                                "p_two_sided_binomial_p0.5": min(1.0, p_hi + p_lo)})

    # ---------------- 6. seat dimension ------------------------------------------------
    seat_counts = defaultdict(int)
    for e in edges:
        seat_counts[e["seat"]] += 1

    # ---------------- 7. per-node table ------------------------------------------------
    node_rows = []
    for s in nodes:
        tier, tag = role_of(s)
        o = overall_by_sha.get(s, {})
        node_rows.append({
            "sha": s, "tier": tier, "seat_tag": tag,
            "out_deg": out_deg.get(s, 0), "in_deg": in_deg.get(s, 0),
            "weighted_occupancy": wocc.get(s, 0.0),
            "opponents_n20": len(opp_all.get(s, ())),
            "coverage": (out_deg.get(s, 0) / len(opp_all[s])) if opp_all.get(s) else None,
            "games": o.get("games"), "overall_win_rate": o.get("win_rate"),
            "seat": o.get("seat"), "teams": o.get("teams"),
            "seat_profile": dict(seat_prof[s]),
        })
    node_rows.sort(key=lambda r: (-r["weighted_occupancy"], -r["out_deg"]))

    out = {
        "criteria": {
            "min_n": MIN_N, "wilson_z": Z,
            "edge_rule": ("directed cell (h home, a away), n>=20; CI lo>0.5 -> edge h->a; "
                          "CI hi<0.5 -> edge a->h; else no edge"),
            "weight_rule": "edge weight = winner's win_rate = W/(W+L) (draws excluded)",
            "win_rate_loser_rule": "loser's win rate in same cell = L/(W+L)",
            "bucket_rule": "crush >=0.8; mid 0.6-0.8; close 0.5-0.6",
            "weighted_occupancy_rule": "sum over beaten opponents of (win_rate - 0.5)",
            "source": "issues/V10Ln5b-weighted-graph-task.md + work/v10ln5/CRITERIA-locked.md",
            "data_source": "data/sha_pair_matrix.json (directed), data/sha_overall.json",
        },
        "counts": {
            "cells_n_ge_20": len(cells_ge),
            "edges_weighted": len(edges),
            "nodes": len(nodes),
            "cells_indecisive": len(cells_ge) - len(edges),
            "scc_total_significant": len(sccs),
            "scc_size_ge_2_significant": len(scc_ge2),
            "scc_size_ge_3_significant": len(scc_ge3),
            "is_dag_significant": dag,
            "simple_cycles_significant": n_cycles,
            "point_estimate_cells": len(pe),
            "point_estimate_scc_size_ge_3": len(scc2_ge3),
            "point_estimate_triangles": len(tri_list),
            "point_estimate_cycle_found": cycle_found,
        },
        "crosscheck_vs_binary": crosscheck,
        "weight_distribution": {
            "buckets": buckets,
            "stats": stats([e["win_rate"] for e in edges]),
            "quantiles": None,
            "histogram_0.02_bins": None,
        },
        "role_strata": {
            "champion_edge_weight": stats(champ_edge_w),
            "middle_edge_weight": stats(mid_edge_w),
            "challenger_edge_weight": stats(chall_edge_w),
            "champion_pure_win_as_away_edge_weight": stats(champ_pure_away_w),
            "champion_pure_win_as_home_edge_weight": stats(champ_pure_home_w),
            "loser_tier_edge_weight": {k: stats(v) for k, v in loser_tier_w.items()},
            "loser_pure_lose_as_home_edge_weight": stats(loser_pure_home_w),
            "loser_pure_lose_as_away_edge_weight": stats(loser_pure_away_w),
            "note": ("champion_edge_weight = edges whose WINNER is a champion; "
                     "challenger_edge_weight = edges whose LOSER is a challenger; "
                     "loser_tier_edge_weight = edge weight grouped by the LOSER's tier "
                     "(this is the 'how hard did it win' view for a challenger's victims)"),
        },
        "seat": {
            "edge_counts": dict(seat_counts),
            "weight_home_wins": stats(seat_weight["home_wins"]),
            "weight_away_wins": stats(seat_weight["away_wins"]),
        },
        "weighted_connectivity": {
            "criterion_A_significant_graph": {
                "edge_set_identical_to_binary": crosscheck["edge_sets_identical"],
                "is_dag": dag,
                "scc_size_ge_3": len(scc_ge3),
                "max_product_path": max_path,
                "longest_chain": longest_chain,
                "note": "weight does not change the edge set, so topological shape is unchanged",
            },
            "criterion_B_point_estimate_graph": {
                "definition": "n>=20 cell, edge winner = side with win_rate > 0.5 (CI ignored)",
                "cycle_found": cycle_found,
                "scc_size_ge_3_count": len(scc2_ge3),
                "largest_scc": scc2_ge3[0] if scc2_ge3 else None,
                "triangles": len(tri_list),
                "hardest_triangle": hardest_tri,
                "top_triangles": tri_list[:10],
                "cycle_length_histogram": dict(sorted(cycle_len_hist.items())),
                "cycles_top": cyc_stats[:10],
            },
            "hardest_triangle_any_significance": {
                "definition": ("three models whose three unordered pairs all have an n>=20 cell; "
                               "weight = product of the three pairwise winner win rates; "
                               "NOT required to be a cyclic triangle"),
                "count": len(tri_full),
                "hardest": tri_full[0] if tri_full else None,
                "top10": tri_full[:10],
                "hardest_all_three_significant": tri_sig[0] if tri_sig else None,
            },
            "near_cycles_corrected": {
                "definition": ("A>B and B>C are significant edges; the A-vs-C cell exists and "
                               "the point estimate goes against the order (C>A). "
                               "Re-derivation of Ln5 ring_robust.py's near_cycles scan, "
                               "which was structurally 0 due to a dict-unpacking bug."),
                "true_3cycles": len(near_true),
                "ns_against_order": len(near_ns),
                "examples": near_ns[:12],
                "binomial_null_on_counter_edge": near_cycle_null,
            },
            "strata_tests": strata_tests,
        },
        "weighted_occupancy_rank": weighted_rank[:40],
        "nodes": node_rows,
        "edges": sorted(edges, key=lambda e: (-e["win_rate"], -e["n"])),
    }
    xs = sorted(e["win_rate"] for e in edges)
    def q(p):
        if not xs:
            return None
        i = min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))
        return xs[i]
    out["weight_distribution"]["quantiles"] = {f"p{int(p*100)}": q(p) for p in (0.05, 0.25, 0.5, 0.75, 0.95)}
    hist = defaultdict(int)
    for x in xs:
        b = min(int(x * 50), 49)
        hist[b] += 1
    out["weight_distribution"]["histogram_0.02_bins"] = {f"{b/50:.2f}": hist[b] for b in sorted(hist)}

    json.dump(out, open(OUT / "weighted_graph.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # console summary
    print("== crosscheck ==", json.dumps(crosscheck, ensure_ascii=False)[:1200])
    print("== counts ==", json.dumps(out["counts"], ensure_ascii=False))
    print("== buckets ==", buckets)
    print("== weight stats ==", out["weight_distribution"]["stats"])
    print("== quantiles ==", out["weight_distribution"]["quantiles"])
    print("== role strata ==", json.dumps(out["role_strata"], ensure_ascii=False, indent=1))
    print("== seat ==", json.dumps(out["seat"], ensure_ascii=False))
    print("== criterion A ==", json.dumps(out["weighted_connectivity"]["criterion_A_significant_graph"],
                                        ensure_ascii=False)[:800])
    print("== criterion B ==", json.dumps({k: v for k, v in
                                          out["weighted_connectivity"]["criterion_B_point_estimate_graph"].items()
                                          if k != "top_triangles"}, ensure_ascii=False)[:1500])
    print("== near cycles (corrected) ==",
          json.dumps(out["weighted_connectivity"]["near_cycles_corrected"],
                     ensure_ascii=False)[:1500])
    print("== top weighted occupancy ==")
    for r in weighted_rank[:10]:
        print(f"  {r['sha'][:10]} wocc={r['weighted_occupancy']:.3f} cov={r['weighted_coverage']} "
              f"out={r['out_deg']} in={r['in_deg']} binrank={r['binary_rank_by_outdeg']} "
              f"delta={r['rank_delta']}")
    return out


if __name__ == "__main__":
    main()
