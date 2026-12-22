#!/usr/bin/env python3
"""V10Ln5 stage-5: (a) ranked vs practice consistency, (b) seat-adjusted Bradley-Terry,
(c) significance test of the observed intransitivity rate.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/consistency.json
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "work" / "v10ln5" / "out" / "pairs.tsv"
MIN_N = 20
Z = 1.959963984540054


def wilson(w, n, z=Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def binom_two_sided_p(k, n, p0=0.5):
    """Exact-ish two-sided binomial test via normal approx w/ continuity correction,
    plus exact tail when n small."""
    if n == 0:
        return 1.0
    # exact two-sided by summing probabilities <= P(k)
    from math import comb
    pk = comb(n, k) * (p0 ** k) * ((1 - p0) ** (n - k))
    tot = 0.0
    for i in range(n + 1):
        pi = comb(n, i) * (p0 ** i) * ((1 - p0) ** (n - i))
        if pi <= pk + 1e-12:
            tot += pi
    return min(1.0, tot)


def main():
    rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8"), delimiter="\t")
            if r["home_sha"] and r["away_sha"] and r["home_sha"] != r["away_sha"]]

    # ---------- (a) ranked vs practice consistency per directed cell ----------
    cell = defaultdict(lambda: {"rk": [0, 0, 0], "pr": [0, 0, 0]})  # [n,w,d]
    for r in rows:
        k = (r["home_sha"], r["away_sha"])
        is_rk = r["ranked"] == "1"
        key = "rk" if is_rk else "pr"
        d = cell[k][key]
        d[0] += 1
        if r["winner"] == "home":
            d[1] += 1
        elif r["winner"] == "draw":
            d[2] += 1

    comp = []
    for k, v in cell.items():
        rn, rw, rd = v["rk"]
        pn, pw, pd = v["pr"]
        if rn >= MIN_N and pn >= MIN_N:
            rdec, pdec = rn - rd, pn - pd
            if rdec <= 0 or pdec <= 0:
                continue
            comp.append({"home": k[0], "away": k[1],
                         "ranked_n": rn, "ranked_wr": rw / rdec,
                         "practice_n": pn, "practice_wr": pw / pdec,
                         "delta": (rw / rdec) - (pw / pdec),
                         "same_side_of_50": (rw / rdec - 0.5) * (pw / pdec - 0.5) > 0})

    # ---------- (b) seat-adjusted Bradley-Terry ----------
    # logit P(home beats away) = theta_home - theta_away + beta  (beta = seat effect)
    # Fit by IRLS on non-draw games. Regularize lightly for stability.
    shas = sorted({r["home_sha"] for r in rows} | {r["away_sha"] for r in rows})
    idx = {s: i for i, s in enumerate(shas)}
    n_m = len(shas)
    games = [(idx[r["home_sha"]], idx[r["away_sha"]], 1.0 if r["winner"] == "home" else 0.0)
             for r in rows if r["winner"] != "draw"]
    print(f"BT fit: {n_m} models, {len(games)} decided games")

    # design: params [theta_0..theta_{m-1}, beta]; sum-to-zero via ridge on theta
    lam = 1.0
    n_p = n_m + 1
    theta = np.zeros(n_p)
    for it in range(60):
        X = np.zeros((len(games), n_p))
        y = np.zeros(len(games))
        for i, (h, a, w) in enumerate(games):
            X[i, h] += 1.0
            X[i, a] -= 1.0
            X[i, n_m] = 1.0
            y[i] = w
        eta = X @ theta
        eta = np.clip(eta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        W = p * (1 - p)
        # Newton step with ridge on theta only
        R = np.eye(n_p) * lam
        R[n_m, n_m] = 0.0
        H = X.T @ (X * W[:, None]) + R
        g = X.T @ (y - p) - lam * np.concatenate([theta[:n_m], [0.0]])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        theta = theta + step
        if np.max(np.abs(step)) < 1e-8:
            print(f"  converged at iter {it}, max|step|={np.max(np.abs(step)):.2e}")
            break
    beta = theta[n_m]
    strengths = theta[:n_m]
    # center
    strengths = strengths - strengths.mean()

    order = np.argsort(-strengths)
    bt_rank = [{"sha": shas[i], "theta": float(strengths[i])} for i in order]

    # ---------- (c) intransitivity significance ----------
    conf = json.load(open(ROOT / "work" / "v10ln5" / "out" / "confound.json", encoding="utf-8"))
    sig = {}
    for key in ("opponent_away", "opponent_home"):
        r = conf["intransitivity"][key]
        tot = r["model_pairs_with_ge2_common_opponents"]
        rev = r["pairs_with_reversal"]
        p = binom_two_sided_p(rev, tot, 0.5) if tot else None
        sig[key] = {"pairs": tot, "reversals": rev,
                    "rate": rev / tot if tot else None,
                    "binom_p_vs_0.5": p,
                    "note": "a reversal here means two models swap rank across common opponents"}

    # ---------- (a2) SECONDARY (not a locked criterion): sha-level ranked vs practice ----------
    # Pair-level ranked volume is too thin (only 8 cells reach ranked n>=20), so the locked
    # pair-level criterion returns 0 comparable cells. This secondary view aggregates per sha
    # to at least say whether the ranked and practice sub-populations rank models similarly.
    sha_mode = defaultdict(lambda: {"rk": [0, 0, 0], "pr": [0, 0, 0]})
    for r in rows:
        is_rk = r["ranked"] == "1"
        key = "rk" if is_rk else "pr"
        for s, side, opp_side in ((r["home_sha"], "home", "away"), (r["away_sha"], "away", "home")):
            d = sha_mode[s][key]
            d[0] += 1
            if r["winner"] == side:
                d[1] += 1
            elif r["winner"] == "draw":
                d[2] += 1
    sha_comp = []
    for s, v in sha_mode.items():
        rn, rw, rd = v["rk"]
        pn, pw, pd = v["pr"]
        if rn >= MIN_N and pn >= MIN_N and (rn - rd) > 0 and (pn - pd) > 0:
            rwr = rw / (rn - rd)
            pwr = pw / (pn - pd)
            sha_comp.append({"sha": s, "ranked_n": rn, "ranked_wr": rwr,
                             "practice_n": pn, "practice_wr": pwr,
                             "delta": rwr - pwr,
                             "same_side_of_50": (rwr - 0.5) * (pwr - 0.5) > 0})
    # correlation
    if len(sha_comp) >= 3:
        a = np.array([c["ranked_wr"] for c in sha_comp])
        b = np.array([c["practice_wr"] for c in sha_comp])
        corr = float(np.corrcoef(a, b)[0, 1])
    else:
        corr = None

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "ranked_vs_practice": {
            "cells_compared": len(comp),
            "cells_same_side_of_50pct": sum(1 for c in comp if c["same_side_of_50"]) if comp else None,
            "agreement_rate": (sum(1 for c in comp if c["same_side_of_50"]) / len(comp)) if comp else None,
            "mean_abs_delta": float(np.mean([abs(c["delta"]) for c in comp])) if comp else None,
            "max_abs_delta": float(np.max([abs(c["delta"]) for c in comp])) if comp else None,
            "note": "pair-level locked criterion needs BOTH ranked n>=20 and practice n>=20 per cell; "
                    "ranked volume is too thin to satisfy it (see ranked_cell_availability)",
            "ranked_cell_availability": {
                "ranked_matches_total": sum(1 for r in rows if r["ranked"] == "1"),
                "cells_ranked_ge_20": sum(1 for v in cell.values() if v["rk"][0] >= MIN_N),
                "cells_practice_ge_20": sum(1 for v in cell.values() if v["pr"][0] >= MIN_N),
                "max_ranked_per_cell": max(v["rk"][0] for v in cell.values()),
            },
            "detail": sorted(comp, key=lambda c: -abs(c["delta"]))[:20],
        },
        "ranked_vs_practice_sha_level_SECONDARY": {
            "label": "SECONDARY, not a locked criterion; pair-level ranked volume insufficient",
            "shas_compared": len(sha_comp),
            "same_side_of_50pct": sum(1 for c in sha_comp if c["same_side_of_50"]),
            "agreement_rate": (sum(1 for c in sha_comp if c["same_side_of_50"]) / len(sha_comp)) if sha_comp else None,
            "pearson_r": corr,
            "mean_abs_delta": float(np.mean([abs(c["delta"]) for c in sha_comp])) if sha_comp else None,
            "detail": sorted(sha_comp, key=lambda c: -abs(c["delta"])),
        },
        "bradley_terry_seat_adjusted": {
            "n_models": n_m,
            "n_decided_games": len(games),
            "seat_effect_beta_logit": float(beta),
            "seat_effect_home_prob": float(1 / (1 + math.exp(-beta))),
            "interpretation": "P(home wins) implied by pure seat effect at equal strength",
            "top20": bt_rank[:20],
            "bottom10": bt_rank[-10:],
        },
        "intransitivity_significance": sig,
    }
    p = ROOT / "work" / "v10ln5" / "out" / "consistency.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    rp = out["ranked_vs_practice"]
    print(f"\nranked vs practice (pair-level locked criterion): cells={rp['cells_compared']} "
          f"(needs ranked n>=20 AND practice n>=20 in same cell)")
    print(f"  ranked cell availability: {rp['ranked_cell_availability']}")
    sp = out["ranked_vs_practice_sha_level_SECONDARY"]
    print(f"\nSECONDARY sha-level ranked vs practice: shas={sp['shas_compared']} "
          f"same_side={sp['same_side_of_50pct']} rate={sp['agreement_rate']} "
          f"pearson_r={sp['pearson_r']} mean|delta|={sp['mean_abs_delta']}")
    print(f"\nBT seat effect beta={beta:.4f} -> P(home wins)={1/(1+math.exp(-beta)):.4f}")
    print("\nBT top 15:")
    for x in bt_rank[:15]:
        print(f"  {x['sha'][:12]} theta={x['theta']:+.3f}")
    print("\nBT bottom 8:")
    for x in bt_rank[-8:]:
        print(f"  {x['sha'][:12]} theta={x['theta']:+.3f}")
    print("\nintransitivity significance:")
    for k, v in sig.items():
        print(f"  {k}: {v['reversals']}/{v['pairs']} rate={v['rate']:.3f} p={v['binom_p_vs_0.5']:.3e}")


if __name__ == "__main__":
    main()
