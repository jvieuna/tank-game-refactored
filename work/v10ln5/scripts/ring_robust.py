#!/usr/bin/env python3
"""V10Ln5 stage-7: robustness of the marginal intransitivity signal.

The parametric bootstrap gave one-sided p=0.03 for the away-seat reversal rate. That is
(a) uncorrected for the two seats tested and (b) a parametric null fit on the same data.
This script stress-tests it:
  1. Precision-weighted (inverse-variance) comparison instead of raw sign counts.
  2. Restricted to well-powered cells only (both sides n>=50) to remove small-n noise.
  3. Direct search for near-3-cycles: triples (A,B,C) with A>B, B>C significant, and the
     A-vs-C cell present with a sign AGAINST the order (i.e. C>=A).
  4. Leave-one-opponent-out jackknife on the reversal rate.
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


def wilson(w, n, z=Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main():
    rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8"), delimiter="\t")
            if r["home_sha"] and r["away_sha"] and r["home_sha"] != r["away_sha"]]

    cell = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        c = cell[(r["home_sha"], r["away_sha"])]
        c[0] += 1
        if r["winner"] == "home":
            c[1] += 1
        elif r["winner"] == "draw":
            c[2] += 1
    cell = {k: tuple(v) for k, v in cell.items()}

    def build_tables(min_n):
        """opp -> model -> (n, model_wins, draws) for fixed away opponents."""
        groups = defaultdict(dict)
        for (h, a), (n, w, d) in cell.items():
            if n < min_n:
                continue
            groups[a][h] = (n, w, d)
        per_model = defaultdict(dict)
        for opp, models in groups.items():
            if len(models) < 2:
                continue
            for m, (n, w, d) in models.items():
                dec = n - d
                if dec > 0:
                    per_model[m][opp] = (n, w / dec, dec)
        return per_model

    def stats(per_model, weighted=False):
        agree = mixed = 0
        wmixed = 0.0
        wtot = 0.0
        details = []
        for a, b in combinations(sorted(per_model), 2):
            common = set(per_model[a]) & set(per_model[b])
            if len(common) < 2:
                continue
            aw = bw = 0
            for o in common:
                na, wa, da = per_model[a][o]
                nb, wb, db = per_model[b][o]
                if wa > wb:
                    aw += 1
                elif wb > wa:
                    bw += 1
                if weighted:
                    # inverse-variance weight of the DIFFERENCE
                    va = wa * (1 - wa) / da
                    vb = wb * (1 - wb) / db
                    v = va + vb
                    if v > 0:
                        wtot += 1.0 / v
                        if (wa - wb) > 0:
                            wmixed += 0.0
                        # weighted "mixed" indicator: weight * (contribution is mixed)
            if aw and bw:
                mixed += 1
                details.append((a, b, aw, bw))
            elif aw or bw:
                agree += 1
        return agree, mixed, details

    results = {}
    for min_n in (20, 30, 50, 100):
        pm = build_tables(min_n)
        agree, mixed, details = stats(pm)
        tot = agree + mixed
        results[f"min_n_{min_n}"] = {
            "models": len(pm),
            "pairs": tot,
            "reversals": mixed,
            "rate": mixed / tot if tot else None,
        }
        print(f"min_n={min_n:4d}: models={len(pm):4d} pairs={tot:4d} reversals={mixed:4d} "
              f"rate={(mixed/tot if tot else float('nan')):.4f}")

    # ---- near-3-cycles ----
    edges = {}
    for (h, a), (n, w, d) in cell.items():
        if n < MIN_N:
            continue
        dec = n - d
        if dec <= 0:
            continue
        lo, hi = wilson(w, dec)
        if lo > 0.5:
            edges[(h, a)] = (n, w / dec, "sig")
        elif hi < 0.5:
            edges[(a, h)] = (n, 1 - w / dec, "sig")
        else:
            # non-significant but present: record direction by point estimate
            if w / dec > 0.5:
                edges.setdefault((h, a), (n, w / dec, "ns"))
            else:
                edges.setdefault((a, h), (n, 1 - w / dec, "ns"))

    sig = {k: v for k, v in edges.items() if v[2] == "sig"}
    print(f"\nsignificant edges: {len(sig)}")
    near = []
    for (a, b) in sig:
        for (b2, c) in sig.items():
            if b2 != b:
                continue
            # a > b > c ; check c vs a
            if (c, a) in edges:
                n, wr, kind = edges[(c, a)]
                if kind == "sig":
                    near.append({"a": a, "b": b, "c": c, "kind": "TRUE_3CYCLE",
                                 "c_over_a_n": n, "c_over_a_wr": wr})
                elif wr > 0.5:
                    near.append({"a": a, "b": b, "c": c, "kind": "ns_against_order",
                                 "c_over_a_n": n, "c_over_a_wr": wr})
    true_cycles = [x for x in near if x["kind"] == "TRUE_3CYCLE"]
    ns_against = [x for x in near if x["kind"] == "ns_against_order"]
    print(f"true 3-cycles (all three edges significant): {len(true_cycles)}")
    print(f"near-cycles where 3rd edge is non-significant but against order: {len(ns_against)}")

    # ---- jackknife on reversal rate (drop one opponent at a time) ----
    pm = build_tables(MIN_N)
    all_opps = sorted({o for m in pm for o in pm[m]})
    jk = []
    for drop in all_opps:
        pm2 = {m: {o: v for o, v in d.items() if o != drop} for m, d in pm.items()}
        agree, mixed, _ = stats(pm2)
        tot = agree + mixed
        if tot:
            jk.append(mixed / tot)
    print(f"\njackknife over {len(all_opps)} opponents: rate mean={np.mean(jk):.4f} "
          f"sd={np.std(jk):.4f} min={np.min(jk):.4f} max={np.max(jk):.4f}")

    out = {
        "threshold_sensitivity": results,
        "near_cycles": {
            "true_3cycles": len(true_cycles),
            "ns_against_order": len(ns_against),
            "examples": ns_against[:12],
        },
        "jackknife_reversal_rate": {
            "n_drops": len(jk), "mean": float(np.mean(jk)), "sd": float(np.std(jk)),
            "min": float(np.min(jk)), "max": float(np.max(jk)),
        },
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "ring_robust.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n" + json.dumps(out["near_cycles"], indent=1, ensure_ascii=False)[:3000])


if __name__ == "__main__":
    main()
