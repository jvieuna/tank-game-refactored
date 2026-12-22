#!/usr/bin/env python3
"""V10Ln5 stage-9: the decisive seat-vs-model test on both-seating pairs.

For each unordered pair observed in BOTH seatings, there are two competing explanations
for who wins:

  (M) MODEL-determined: the same model wins regardless of which seat it occupies.
  (S) SEAT-determined:   the away model wins regardless of which model occupies it.

Only (M) supports a skill/ring interpretation. (S) means the pairing result is a seat
artifact and cannot be used as a "a beats b" edge at all.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/seat_vs_model.json
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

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

    # per unordered pair: seating1 (k0 home) and seating2 (k1 home)
    # track away-wins and home-wins for each seating
    un = defaultdict(lambda: {})
    for r in rows:
        h, a = r["home_sha"], r["away_sha"]
        k = (h, a) if h < a else (a, h)
        seat = 0 if h == k[0] else 1
        s = un[k].setdefault(seat, {"n": 0, "home_w": 0, "away_w": 0, "d": 0})
        s["n"] += 1
        if r["winner"] == "home":
            s["home_w"] += 1
        elif r["winner"] == "away":
            s["away_w"] += 1
        else:
            s["d"] += 1

    both = []
    for k, seats in un.items():
        if 0 not in seats or 1 not in seats:
            continue
        s0, s1 = seats[0], seats[1]
        dec0, dec1 = s0["n"] - s0["d"], s1["n"] - s1["d"]
        if dec0 <= 0 or dec1 <= 0:
            continue
        # seating 0: k0 home, k1 away
        away_wr_0 = s0["away_w"] / dec0          # k1 wins
        # seating 1: k1 home, k0 away
        away_wr_1 = s1["away_w"] / dec1          # k0 wins
        # model-determined: same model wins both => (k1 wins in seat0) AND (k1 wins in seat1)
        #   k1 wins in seat1 == k1 home wins == s1.home_w
        k1_home_wr_1 = s1["home_w"] / dec1
        k0_away_wr_1 = s1["away_w"] / dec1
        model_k0 = (s0["home_w"] / dec0 > 0.5) and (k0_away_wr_1 > 0.5)   # k0 wins both
        model_k1 = (away_wr_0 > 0.5) and (k1_home_wr_1 > 0.5)             # k1 wins both
        seat_away = (away_wr_0 > 0.5) and (away_wr_1 > 0.5)               # away wins both
        seat_home = (s0["home_w"] / dec0 > 0.5) and (k1_home_wr_1 > 0.5)  # home wins both

        lo_aw0, hi_aw0 = wilson(s0["away_w"], dec0)
        lo_aw1, hi_aw1 = wilson(s1["away_w"], dec1)

        both.append({
            "k0": k[0], "k1": k[1],
            "seat0_k0_home": {"n": s0["n"], "away_wr": away_wr_0,
                              "away_ci": [lo_aw0, hi_aw0]},
            "seat1_k1_home": {"n": s1["n"], "away_wr": away_wr_1,
                              "away_ci": [lo_aw1, hi_aw1]},
            "model_determined_k0": model_k0,
            "model_determined_k1": model_k1,
            "seat_determined_away": seat_away,
            "seat_determined_home": seat_home,
            "verdict": ("model" if (model_k0 or model_k1) else
                        "seat" if (seat_away or seat_home) else "ambiguous"),
            "min_arm_n": min(s0["n"], s1["n"]),
        })

    both.sort(key=lambda x: -x["min_arm_n"])

    # Only pairs where BOTH arms are large enough to say anything
    powered = [x for x in both if x["min_arm_n"] >= MIN_N]
    print(f"both-seating unordered pairs: {len(both)}")
    print(f"  with BOTH arms n>={MIN_N}: {len(powered)}")
    print()
    for x in both:
        print(f"  {x['k0'][:10]} vs {x['k1'][:10]}  min_arm_n={x['min_arm_n']:5d}  "
              f"away_wr[seat0]={x['seat0_k0_home']['away_wr']:.3f} "
              f"away_wr[seat1]={x['seat1_k1_home']['away_wr']:.3f}  -> {x['verdict']}")

    # Aggregate: across ALL 254 directed cells with n>=20, how often does the AWAY model win?
    cell = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        c = cell[(r["home_sha"], r["away_sha"])]
        c[0] += 1
        if r["winner"] == "away":
            c[1] += 1
        elif r["winner"] == "draw":
            c[2] += 1
    ge = [v for v in cell.values() if v[0] >= MIN_N]
    away_rates = [w / (n - d) for (n, w, d) in ge if n - d > 0]
    n_away_above_50 = sum(1 for x in away_rates if x > 0.5)
    n_away_sig_above = 0
    for (n, w, d) in ge:
        dec = n - d
        if dec > 0:
            lo, _ = wilson(w, dec)
            if lo > 0.5:
                n_away_sig_above += 1

    print(f"\nacross {len(ge)} directed cells with n>={MIN_N}:")
    print(f"  away model wins >50% in {n_away_above_50}/{len(ge)} cells "
          f"({n_away_above_50/len(ge):.1%})")
    print(f"  away model wins SIGNIFICANTLY (CI lo>0.5) in {n_away_sig_above}/{len(ge)} cells "
          f"({n_away_sig_above/len(ge):.1%})")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "both_seating_pairs": len(both),
        "powered_both_arms": len(powered),
        "verdict_counts": {
            "model_determined": sum(1 for x in both if x["verdict"] == "model"),
            "seat_determined": sum(1 for x in both if x["verdict"] == "seat"),
            "ambiguous": sum(1 for x in both if x["verdict"] == "ambiguous"),
        },
        "away_wins_across_cells": {
            "cells_n_ge_20": len(ge),
            "away_above_50pct": n_away_above_50,
            "away_above_50pct_share": n_away_above_50 / len(ge) if ge else None,
            "away_significantly_above_50pct": n_away_sig_above,
            "away_significantly_share": n_away_sig_above / len(ge) if ge else None,
        },
        "detail": both,
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "seat_vs_model.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
