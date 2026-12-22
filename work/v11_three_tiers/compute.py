#!/usr/bin/env python3
# V11L8-2 three-tier strength audit -- compute facts into work/v11_three_tiers/*.json
# Read-only. Reuses work/v10ln2_stage2{,b}/all.jsonl + v10ln2_stage2c graph/analysis.
# Criteria (unchanged): n>=20, Wilson z=1.96 on DECIDED (=W+L), edge iff wilson_lo>0.5.
import json, math, pathlib, collections
import numpy as np
import networkx as nx

ROOT = pathlib.Path(__file__).resolve().parents[2]
W = ROOT / "work"
OUT = W / "v11_three_tiers"
OUT.mkdir(parents=True, exist_ok=True)
GRAPH = json.loads((W / "v10ln2_stage2c/weighted_graph.json").read_text(encoding="utf-8"))
ANALYSIS = json.loads((W / "v10ln2_stage2c/weighted_analysis.json").read_text(encoding="utf-8"))
V = ANALYSIS["v95_decided"]
Z = 1.96
N_GATE = 20
ALIAS = ("mixed_bc", "tg__bc_best__68af96")


def wilson(w, n, z=Z):
    if n <= 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def load_pairs():
    pairs = []
    for rel in ["v10ln2_stage2/all.jsonl", "v10ln2_stage2b/all.jsonl"]:
        p = W / rel
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                r["_source"] = rel
                pairs.append(r)
    return pairs


PAIRS = load_pairs()
MODELS = list(V["meta"]["models"])
MSET = set(MODELS)
IDX = {m: i for i, m in enumerate(MODELS)}
MODINFO = {m["model"]: m for m in V["models"]}
BIG_SCC = set(V["meta"]["big_scc_members"][0]) if V["meta"].get("big_scc_members") else set()

# ---- build directed decisive matrix (recover per-cell W/L with decided denominator) ----
# cell[a][b] = {'w','l','d','n','decided','wr'(a beats b),'lo','hi','source'}
CELL = {}
for r in PAIRS:
    a, b = r["a"], r["b"]
    assert a in MSET and b in MSET, (a, b)
    assert r["n"] >= N_GATE, ("n<20", r)
    wa, wb, d, n = r["wins_a"], r["wins_b"], r["draws"], r["n"]
    decided = wa + wb
    if decided == 0:
        continue  # 22 all-draw pairs: no decisive comparison
    lo_a, hi_a = wilson(wa, decided)
    lo_b, hi_b = wilson(wb, decided)
    CELL[(a, b)] = {"w": wa, "l": wb, "d": d, "n": n, "decided": decided,
                    "wr": wa / decided, "lo": lo_a, "hi": hi_a, "source": r["_source"]}
    CELL[(b, a)] = {"w": wb, "l": wa, "d": d, "n": n, "decided": decided,
                    "wr": wb / decided, "lo": lo_b, "hi": hi_b, "source": r["_source"]}

# ---- cross-check against weighted_graph edges ----
EDGESET = {(e["winner"], e["loser"]): e for e in GRAPH["edges"]}
mismatch = 0
for (w, l), e in EDGESET.items():
    c = CELL.get((w, l))
    if not c or c["n"] != e["n"] or abs(c["wr"] - e["win_rate"]) > 1e-12 or abs(c["lo"] - e["wilson_lo"]) > 1e-12:
        mismatch += 1
assert mismatch == 0, f"graph/cell mismatch count={mismatch}"

# ---- pool-average ranks (as given by stage2c analysis) ----
TOP20 = V["ranked_by_weighted_occupancy"]
RANK_OCC = {m: i + 1 for i, m in enumerate(TOP20)}
# full-pool rank by weighted_occupancy from models[] (all 95, tie-free in practice)
_by_occ = sorted(MODINFO.values(), key=lambda x: -x["weighted_occupancy"])
OCC_RANK_ALL = {m["model"]: i + 1 for i, m in enumerate(_by_occ)}
_by_cop = sorted(MODINFO.values(), key=lambda x: -x["weighted_copeland"])
COP_RANK_ALL = {m["model"]: i + 1 for i, m in enumerate(_by_cop)}

# ---- targets: mixed_bc + ab3f + ring-top5 (big_scc by weighted_occupancy_in_ring) ----
_ring_sorted = sorted([m for m in V["models"] if m["in_ring"]],
                      key=lambda x: -x["weighted_occupancy_in_ring"])
RING_TOP5 = [m["model"] for m in _ring_sorted[:5]]
TARGETS = ["mixed_bc", "ab3f_distill_bc"] + RING_TOP5
# extra: pool-average top models that are NOT in ring (candidates for "pool-strong but exploitable")
EXTRA = ["tg__bc_best__68af96", "tg__cand_best", "tg__cand_e9",
         "tg__cand_e3", "ab3f_distill_bc__d00d1c", "tg__bc_best__299285"]

# restrict "pool" opponents to the 94 other real models; alias of target counts separately but flagged
BR_CACHE = {}


def brs(target):
    """All opponents O with decisive cell O-vs-target; each wr = wins_O/(wins_O+wins_target)."""
    if target in BR_CACHE:
        return BR_CACHE[target]
    out = []
    for o in MODELS:
        if o == target:
            continue
        c = CELL.get((o, target))
        if c is None:
            continue  # all-draw pair (no decisive games) or self
        out.append({
            "model": o, "n": c["n"], "decided": c["decided"], "w": c["w"], "l": c["l"],
            "wr": c["wr"], "lo": c["lo"], "hi": c["hi"],
            "in_ring": MODINFO[o]["in_ring"],
            "same_sha_as_target": (o in ALIAS and target in ALIAS),
            "significant_br": c["lo"] > 0.5,  # wilson_lo>0.5 on decided
            "source": c["source"],
        })
    out.sort(key=lambda x: -x["wr"])
    BR_CACHE[target] = out
    return out


def target_report(t):
    br = brs(t)
    sig = [b for b in br if b["significant_br"] and not b["same_sha_as_target"]]
    nonsig = [b for b in br if not b["significant_br"] and b["wr"] > 0.5 and not b["same_sha_as_target"]]
    ring_sig = [b for b in sig if b["in_ring"]]
    outring_sig = [b for b in sig if not b["in_ring"]]
    best = sig[0] if sig else None
    best_nonsig = nonsig[0] if nonsig else None
    return {
        "target": t,
        "in_ring": MODINFO[t]["in_ring"],
        "pool_avg": {
            "rank_weighted_occupancy": OCC_RANK_ALL.get(t),
            "rank_weighted_copeland": COP_RANK_ALL.get(t),
            "weighted_occupancy": MODINFO[t]["weighted_occupancy"],
            "weighted_copeland": MODINFO[t]["weighted_copeland"],
            "weighted_ind": MODINFO[t]["weighted_ind"],  # significant in-edges = #sig BR (graph edges)
            "binary_rank": MODINFO[t]["binary_rank"],
        },
        "n_opponents_decisive": len(br),
        "n_significant_br": len(sig),
        "n_nonsig_above50": len(nonsig),
        "best_significant_br": best,
        "best_nonsig_above50": best_nonsig,
        "best_ring_significant_br": ring_sig[0] if ring_sig else None,
        "best_outring_significant_br": outring_sig[0] if outring_sig else None,
        "n_significant_br_in_ring": len(ring_sig),
        "n_significant_br_out_ring": len(outring_sig),
        "population_exploitability": {
            "PE_sig_winrate": (best["wr"] - 0.5) if best else 0.0,   # excess over 0.5 at best significant BR
            "PE_all_winrate": max([b["wr"] - 0.5 for b in br if not b["same_sha_as_target"]], default=0.0),
            "mean_excess_all": sum(max(0.0, b["wr"] - 0.5) for b in br if not b["same_sha_as_target"]) / max(1, len([b for b in br if not b["same_sha_as_target"]])),
        },
        "top5_br": sig[:5],
    }


EXPLOIT = {t: target_report(t) for t in TARGETS + EXTRA}
(OUT / "exploitability.json").write_text(
    json.dumps({"criteria": {"n_gate": N_GATE, "wilson_z": Z, "denominator": "decided",
                             "significant_br": "wilson_lo>0.5 (winner direction)"},
                "ring_top5": RING_TOP5, "targets": TARGETS, "extra": EXTRA,
                "alias_pair": list(ALIAS),
                "reports": EXPLOIT}, ensure_ascii=False, indent=2), encoding="utf-8")

# ---- Stage 2: simplified Markov stationary (NOT full alpha-rank) ----
# A[i][j] = mass transferred FROM i TO j = strength with which j beats i (empirical win rate, decided denom).
# Rationale (verified experimentally): normalizing by rowsum = how much i is beaten, then
# P[loser][winner] proportional to winner's win_rate => stationary mass accumulates at models
# that are hard to beat AND beat many others (PageRank/alpha-rank direction). We first tried the
# opposite direction (rowsum = dominance over others) and got rho=-0.91 with weak models on top:
# that was a construction error, discarded. raw_wr is the literal "transition prob normalized by
# win_rate" required by the task; no extra non-linear transform is applied to the main result.
A = np.zeros((len(MODELS), len(MODELS)), dtype=float)
for (a, b), c in CELL.items():
    # CELL[(a,b)].wr = wa/(wa+wb) = rate at which a beats b; so (1-wr) = rate b beats a.
    i, j = IDX[a], IDX[b]
    A[i, j] += (1.0 - c["wr"])   # flow a -> b, weighted by b beating a
# CELL stores both directions; A[i,j] ends up = rate j beats i (row i = how much i is beaten).
EPS = 0.05
rowsum = A.sum(axis=1)
dangling = rowsum <= 0
rs_safe = np.where(dangling, 1.0, rowsum)
P = A / rs_safe[:, None]
P[dangling, :] = 1.0 / len(MODELS)
P = (1 - EPS) * P + EPS / len(MODELS)
pi = np.full(len(MODELS), 1.0 / len(MODELS))
for it in range(200000):
    new = pi @ P
    delta = np.abs(new - pi).max()
    pi = new
    if delta < 1e-14:
        break
STAT = {m: float(pi[IDX[m]]) for m in MODELS}
stat_rank = {m: i + 1 for i, m in enumerate(sorted(MODELS, key=lambda m: -STAT[m]))}

def stationary_with_weight(fn, eps=0.05, damping=0.0):
    M = np.zeros((len(MODELS), len(MODELS)), dtype=float)
    for (a, b), c in CELL.items():
        # weight of edge a->b = fn(rate b beats a); same direction as main
        M[IDX[a], IDX[b]] += fn(1.0 - c["wr"])
    rs = M.sum(axis=1)
    dg = rs <= 0
    rs2 = np.where(dg, 1.0, rs)
    Pp = M / rs2[:, None]
    Pp[dg, :] = 1.0 / len(MODELS)
    Pp = (1 - eps) * Pp + eps / len(MODELS)
    if damping:
        Pp = (1 - damping) * Pp + damping * np.eye(len(MODELS))
    v = np.full(len(MODELS), 1.0 / len(MODELS))
    for _ in range(200000):
        nv = v @ Pp
        if np.abs(nv - v).max() < 1e-14:
            v = nv
            break
        v = nv
    return {m: float(v[IDX[m]]) for m in MODELS}

# robustness: self-loop damping + alternative win-rate transforms (all keep winner-directed mass)
STAT_SELFLOOP = stationary_with_weight(lambda w: w, damping=0.15)
STAT_WR2 = stationary_with_weight(lambda w: w * w)
STAT_SIG = stationary_with_weight(lambda w: 1.0 if w > 0.7368 else 0.0)  # n=20 wilson_lo>0.5 threshold

# ---- rankdata + spearman (no scipy) ----
def rankdata(xs):
    n = len(xs)
    order = sorted(range(n), key=lambda i: xs[i])
    ranks = [0.0] * n
    k = 0
    while k < n:
        j = k
        while j + 1 < n and xs[order[j + 1]] == xs[order[k]]:
            j += 1
        avg = (k + j) / 2.0 + 1.0
        for t in range(k, j + 1):
            ranks[order[t]] = avg
        k = j + 1
    return ranks

def pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    dx = math.sqrt(sum((a - mx) ** 2 for a in x))
    dy = math.sqrt(sum((b - my) ** 2 for b in y))
    return num / (dx * dy) if dx > 0 and dy > 0 else float("nan")

def spearman(keys, va, vb):
    ra, rb = rankdata([va[k] for k in keys]), rankdata([vb[k] for k in keys])
    return pearson(ra, rb)

rho_stat_vs_occ = spearman(MODELS, {m: STAT[m] for m in MODELS}, {m: MODINFO[m]["weighted_occupancy"] for m in MODELS})
rho_stat_vs_cop = spearman(MODELS, {m: STAT[m] for m in MODELS}, {m: MODINFO[m]["weighted_copeland"] for m in MODELS})
rho_stat_vs_bin = spearman(MODELS, {m: STAT[m] for m in MODELS}, {m: MODINFO[m]["binary_copeland"] for m in MODELS})
rho_stat2_vs_occ = spearman(MODELS, {m: STAT_SELFLOOP[m] for m in MODELS}, {m: MODINFO[m]["weighted_occupancy"] for m in MODELS})
rho_wr2_vs_occ = spearman(MODELS, {m: STAT_WR2[m] for m in MODELS}, {m: MODINFO[m]["weighted_occupancy"] for m in MODELS})
rho_sig_vs_occ = spearman(MODELS, {m: STAT_SIG[m] for m in MODELS}, {m: MODINFO[m]["weighted_occupancy"] for m in MODELS})

# ---- Top Cycle / Smith set = source SCCs of the decisive-dominance digraph ----
G = nx.DiGraph()
G.add_nodes_from(MODELS)
G.add_edges_from((w, l) for w, l in EDGESET)
cond = nx.condensation(G)
sources = [n for n in cond.nodes() if cond.in_degree(n) == 0]
TOP_CYCLE = sorted({m for s in sources for m in cond.nodes[s]["members"]})
sink = [n for n in cond.nodes() if cond.out_degree(n) == 0]
BOTTOM = sorted({m for s in sink for m in cond.nodes[s]["members"]})
cond_members = {m: cond.nodes[n]["members"] for n in cond.nodes() for m in cond.nodes[n]["members"]}
cond_size = {m: len(cond_members[m]) for m in MODELS}

LONGTERM = {
    "method": "simplified Markov stationary (NOT full alpha-rank). Edge i->j weighted by empirical win-rate with which j beats i (decided denom); rowsum = how much i is beaten; P=row-normalize(weights); teleport P=(1-eps)P+eps/N, eps=0.05; pi=pi@P power-iteration to 1e-14. Direction chosen so stationary mass accumulates where it is hard to be beaten and beats many (PageRank/alpha-rank direction). Robustness: extra self-loop damping 0.15, weight=wr^2, weight=significant-edge-indicator (wr>0.7368).",
    "eps": EPS, "iterations_main": it,
    "stationary": STAT, "stationary_rank": stat_rank,
    "stationary_selfloop": STAT_SELFLOOP, "stationary_wr2": STAT_WR2, "stationary_sig": STAT_SIG,
    "top10": [{"rank": i + 1, "model": m, "pi": STAT[m], "pi_pct": round(STAT[m] * 100, 4),
               "occ_rank": OCC_RANK_ALL.get(m), "cop_rank": COP_RANK_ALL.get(m)} for i, m in enumerate(sorted(MODELS, key=lambda m: -STAT[m])[:10])],
    "top_cycle_source_sccs": TOP_CYCLE,
    "n_source_sccs": len(sources), "source_scc_sizes": sorted([len(cond.nodes[s]["members"]) for s in sources], reverse=True),
    "n_scc": cond.number_of_nodes(),
    "bottom_sink_set": BOTTOM,
    "spearman_pi_vs_weighted_occupancy": rho_stat_vs_occ,
    "spearman_pi_vs_weighted_copeland": rho_stat_vs_cop,
    "spearman_pi_vs_binary_copeland": rho_stat_vs_bin,
    "spearman_pi_selfloop_vs_weighted_occupancy": rho_stat2_vs_occ,
    "spearman_pi_wr2_vs_weighted_occupancy": rho_wr2_vs_occ,
    "spearman_pi_sig_vs_weighted_occupancy": rho_sig_vs_occ,
    "condensation_scc_size_of": {m: cond_size[m] for m in MODELS},
}
(OUT / "longterm.json").write_text(json.dumps(LONGTERM, ensure_ascii=False, indent=2), encoding="utf-8")

# ---- combined three-tier table ----
TIERS = []
for t in TARGETS + EXTRA:
    r = EXPLOIT[t]
    b = r["best_significant_br"]
    TIERS.append({
        "model": t, "in_ring": r["in_ring"],
        "tier_pool_avg_occ_rank": OCC_RANK_ALL.get(t),
        "tier_pool_avg_cop_rank": COP_RANK_ALL.get(t),
        "tier_exploit_best_br": (b["model"] + " (" + f"{b['wr']*100:.1f}%, n={b['n']}" + ")") if b else "无显著BR",
        "tier_exploit_n_sig_br": r["n_significant_br"],
        "tier_exploit_PE_sig": round(r["population_exploitability"]["PE_sig_winrate"] * 100, 2),
        "tier_longterm_pi_rank": stat_rank[t],
        "tier_longterm_pi_pct": round(STAT[t] * 100, 4),
        "in_top_cycle": t in TOP_CYCLE,
    })
(OUT / "tiers.json").write_text(json.dumps({"rows": TIERS}, ensure_ascii=False, indent=2), encoding="utf-8")

# ---- console digest (RTK-friendly, compact) ----
print("=== criteria ===", "n>=20, wilson z=1.96 decided, edge lo>0.5; graph/cell mismatch=", mismatch)
print("=== ring_top5 ===", RING_TOP5)
print("=== targets ===", TARGETS)
for t in TARGETS + EXTRA:
    r = EXPLOIT[t]; b = r["best_significant_br"]
    bs = (f"{b['model']} {b['wr']*100:.1f}% n={b['n']} CI[{b['lo']*100:.1f},{b['hi']*100:.1f}] ring={b['in_ring']} src={b['source']}") if b else "NONE"
    print(f"EXP {t:34s} occ#{OCC_RANK_ALL.get(t):>2} sigBR={r['n_significant_br']:>2} best={bs}")
    ns = r["best_nonsig_above50"]
    if ns: print(f"    nonsig_max {ns['model']} {ns['wr']*100:.1f}% n={ns['n']} CI[{ns['lo']*100:.1f},{ns['hi']*100:.1f}]")
print("=== longterm ===", "eps=", EPS, "iters=", it)
for row in LONGTERM["top10"]:
    print(f"PI#{row['rank']:>2} {row['model']:34s} {row['pi_pct']:.4f}% occ#{row['occ_rank']} cop#{row['cop_rank']}")
print("TOP_CYCLE n=", len(TOP_CYCLE), "sources=", LONGTERM["source_scc_sizes"], "members=", TOP_CYCLE)
print("BOTTOM n=", len(BOTTOM))
print("rho pi~occ", round(rho_stat_vs_occ, 4), "rho pi~cop", round(rho_stat_vs_cop, 4),
      "rho pi~bincop", round(rho_stat_vs_bin, 4), "rho selfloop~occ", round(rho_stat2_vs_occ, 4),
      "rho wr2~occ", round(rho_wr2_vs_occ, 4), "rho sig~occ", round(rho_sig_vs_occ, 4))
for t in TARGETS + EXTRA:
    print(f"TIER {t:34s} occ#{OCC_RANK_ALL.get(t)} br={EXPLOIT[t]['n_significant_br']:>2} pi#{stat_rank[t]:>2} ({STAT[t]*100:.4f}%) topcycle={t in TOP_CYCLE}")
print("WROTE", *(str(p.relative_to(ROOT)) for p in sorted(OUT.glob('*.json'))))
