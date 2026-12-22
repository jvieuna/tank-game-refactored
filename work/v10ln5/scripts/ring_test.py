#!/usr/bin/env python3
"""V10Ln5 stage-6: decisive ring test that controls for BOTH seat and sampling noise.

Why this is needed
------------------
The significant-edge graph came out a DAG (no SCC >= 2), i.e. no ring. But 2064/2072
unordered pairs are observed in only ONE seating, so each pair contributes at most one
directed edge and cycles can only arise from 3+ distinct pairs. A DAG is therefore the
*expected* shape unless real 3-cycles exist. Separately, the common-opponent reversal
rate is only meaningful against a NOISE baseline, not against 0.5.

Test
----
1. Triangle census on the significant-edge graph (real 3-cycles).
2. Parametric bootstrap: fit a total-order (Bradley-Terry, seat-adjusted) model to the
   real data, simulate outcomes with the REAL per-cell n, then recompute the
   common-opponent reversal rate. If the observed reversal rate sits inside the
   simulated distribution, the intransitivity is explainable by sampling noise alone
   (=> no ring evidence). If it is far outside, there is genuine intransitivity.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/ring_test.json
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "work" / "v10ln5" / "out" / "pairs.tsv"
MIN_N = 20
Z = 1.959963984540054
RNG = np.random.default_rng(20261222)


def wilson(w, n, z=Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def fit_bt(games, n_m, lam=1.0, iters=80):
    """games: list of (home_idx, away_idx, outcome) outcome 1=home won."""
    n_p = n_m + 1
    theta = np.zeros(n_p)
    for _ in range(iters):
        X = np.zeros((len(games), n_p))
        y = np.zeros(len(games))
        for i, (h, a, w) in enumerate(games):
            X[i, h] += 1.0
            X[i, a] -= 1.0
            X[i, n_m] = 1.0
            y[i] = w
        eta = np.clip(X @ theta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        W = p * (1 - p)
        R = np.eye(n_p) * lam
        R[n_m, n_m] = 0.0
        H = X.T @ (X * W[:, None]) + R
        g = X.T @ (y - p) - lam * np.concatenate([theta[:n_m], [0.0]])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        theta = theta + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return theta[:n_m], theta[n_m]


def reversal_stats(cell_outcomes, min_n=MIN_N):
    """cell_outcomes: dict (home_sha, away_sha) -> (n, home_wins, draws).
    Returns per-seat common-opponent reversal counts."""
    # build per fixed-opponent tables
    def table(seat_fixed):
        groups = defaultdict(dict)  # opp -> model -> (n,w,d)
        for (h, a), (n, w, d) in cell_outcomes.items():
            if seat_fixed == "away":
                opp, model, mw = a, h, w
            else:
                opp, model, mw = h, a, (n - w - d)
            if n < min_n:
                continue
            groups[opp][model] = (n, mw, d)
        return groups

    res = {}
    for seat_fixed in ("away", "home"):
        groups = table(seat_fixed)
        per_model = defaultdict(dict)
        for opp, models in groups.items():
            if len(models) < 2:
                continue
            for m, (n, w, d) in models.items():
                dec = n - d
                if dec > 0:
                    per_model[m][opp] = w / dec
        agree = mixed = 0
        for a, b in combinations(sorted(per_model), 2):
            common = set(per_model[a]) & set(per_model[b])
            if len(common) < 2:
                continue
            aw = sum(1 for o in common if per_model[a][o] > per_model[b][o])
            bw = sum(1 for o in common if per_model[b][o] > per_model[a][o])
            if aw and bw:
                mixed += 1
            elif aw or bw:
                agree += 1
        res[seat_fixed] = {"pairs": agree + mixed, "reversals": mixed,
                           "rate": mixed / (agree + mixed) if (agree + mixed) else None}
    return res


def main():
    rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8"), delimiter="\t")
            if r["home_sha"] and r["away_sha"] and r["home_sha"] != r["away_sha"]]

    # ---------- observed cells ----------
    cell = defaultdict(lambda: [0, 0, 0])  # n, home_w, draws
    for r in rows:
        c = cell[(r["home_sha"], r["away_sha"])]
        c[0] += 1
        if r["winner"] == "home":
            c[1] += 1
        elif r["winner"] == "draw":
            c[2] += 1
    cell = {k: tuple(v) for k, v in cell.items()}

    observed = reversal_stats(cell)

    # ---------- triangle census on significant edges ----------
    shas = sorted({r["home_sha"] for r in rows} | {r["away_sha"] for r in rows})
    idx = {s: i for i, s in enumerate(shas)}
    games = [(idx[r["home_sha"]], idx[r["away_sha"]], 1.0 if r["winner"] == "home" else 0.0)
             for r in rows if r["winner"] != "draw"]
    strengths, beta = fit_bt(games, len(shas))
    strengths = strengths - strengths.mean()
    print(f"BT: {len(shas)} models, {len(games)} decided games, seat beta={beta:.4f}")

    edges = set()
    for (h, a), (n, w, d) in cell.items():
        if n < MIN_N:
            continue
        dec = n - d
        if dec <= 0:
            continue
        lo, hi = wilson(w, dec)
        if lo > 0.5:
            edges.add((h, a))
        elif hi < 0.5:
            edges.add((a, h))

    adj = defaultdict(set)
    for u, v in edges:
        adj[u].add(v)
    triangles = []
    tri_set = set()
    for u in list(adj):
        for v in list(adj.get(u, ())):
            for w2 in list(adj.get(v, ())):
                if u in adj.get(w2, ()):
                    tri_set.add(tuple(sorted((u, v, w2))))
    triangles = sorted(tri_set)
    # also check reverse edges (2-cycles)
    twocycles = [(u, v) for (u, v) in edges if (v, u) in edges]
    print(f"edges={len(edges)} triangles={len(triangles)} two_cycles={len(twocycles)}")

    # ---------- parametric bootstrap under total order ----------
    # predicted home-win prob for each observed cell from the fitted BT
    keys = [k for k in cell if cell[k][0] > 0]
    probs = np.array([1.0 / (1.0 + math.exp(-(strengths[idx[h]] - strengths[idx[a]] + beta)))
                      for h, a in keys])
    ns = np.array([cell[k][0] for k in keys])
    draws_obs = np.array([cell[k][2] for k in keys])

    # keep the empirical draw rate per cell (draws are rare, ~1.5%)
    draw_frac = draws_obs / np.maximum(ns, 1)

    B = 200
    sim_rates = {"away": [], "home": []}
    for b in range(B):
        sim_cell = {}
        # simulate draws first, then decide rest
        nd = RNG.binomial(ns, draw_frac)
        for i, k in enumerate(keys):
            n = int(ns[i])
            d = int(nd[i])
            dec = n - d
            hw = int(RNG.binomial(dec, probs[i])) if dec > 0 else 0
            sim_cell[k] = (n, hw, d)
        r = reversal_stats(sim_cell)
        for seat in ("away", "home"):
            if r[seat]["rate"] is not None:
                sim_rates[seat].append(r[seat]["rate"])
        if (b + 1) % 50 == 0:
            print(f"  bootstrap {b+1}/{B}")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z, "bootstrap_B": B, "seed": 20261222},
        "graph": {
            "nodes": len(shas),
            "significant_edges": len(edges),
            "triangles_3cycle": len(triangles),
            "two_cycles": len(twocycles),
            "triangle_examples": [[x[:12] for x in t] for t in triangles[:10]],
        },
        "bt_fit": {"seat_beta_logit": float(beta),
                   "seat_home_prob_at_equal_strength": float(1 / (1 + math.exp(-beta)))},
        "observed_reversals": observed,
        "bootstrap_null_reversal_rate": {
            seat: {
                "mean": float(np.mean(v)) if v else None,
                "sd": float(np.std(v)) if v else None,
                "p05": float(np.percentile(v, 5)) if v else None,
                "p95": float(np.percentile(v, 95)) if v else None,
                "n_sims": len(v),
            } for seat, v in sim_rates.items()
        },
    }
    for seat in ("away", "home"):
        obs = observed[seat]["rate"]
        nul = sim_rates[seat]
        if obs is not None and nul:
            arr = np.array(nul)
            out["bootstrap_null_reversal_rate"][seat]["observed"] = obs
            out["bootstrap_null_reversal_rate"][seat]["z_vs_null"] = float(
                (obs - arr.mean()) / arr.std()) if arr.std() > 0 else None
            out["bootstrap_null_reversal_rate"][seat]["p_upper"] = float(
                np.mean(arr >= obs))
            out["bootstrap_null_reversal_rate"][seat]["verdict"] = (
                "observed intransitivity NOT explainable by noise"
                if np.mean(arr >= obs) < 0.05 else
                "observed intransitivity consistent with sampling noise under a total order")

    p = ROOT / "work" / "v10ln5" / "out" / "ring_test.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n=== RESULT ===")
    print(json.dumps({k: out[k] for k in ("graph", "observed_reversals",
                                          "bootstrap_null_reversal_rate")},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
