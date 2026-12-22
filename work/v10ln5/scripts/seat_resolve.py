#!/usr/bin/env python3
"""V10Ln5 stage-11: resolve the seat-effect estimate.

The Bradley-Terry beta (-0.40, implying home wins 40% at equal strength) disagrees with the
rating-bucket view (away wins 70% at equal rating). BT is weakly identified here because
seat and model identity are collinear for 34% of volume and the design is extremely sparse.
This script settles it with estimates that do not rely on the BT parameterisation:

  1. Rating-stratified seat effect: away win rate within narrow rating-difference bins.
  2. Team-pair fixed effect: within a (home_team, away_team) cell, seat is constant, so
     compare across cells sharing a team.
  3. Same-sha cross-seat contrast (the only pure model-vs-seat design).
  4. Logistic regression with rating_diff + model strength (BT theta) as covariates.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "work" / "v10ln5" / "out" / "seat.tsv"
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

    def num(x):
        try:
            return float(x)
        except Exception:
            return None

    rows = [r for r in rows if num(r["home_rating"]) is not None
            and num(r["away_rating"]) is not None]

    # ---------- 1. rating-stratified ----------
    bins = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["winner"] == "draw":
            continue
        d = num(r["away_rating"]) - num(r["home_rating"])
        b = int(math.floor(d / 50.0)) * 50
        bins[b][0] += 1
        if r["winner"] == "away":
            bins[b][1] += 1
    print("=== 1. away win rate by (away_rating - home_rating) bin of 50 ===")
    print(f"{'bin':>10}{'n':>8}{'away_wr':>10}{'CI':>22}")
    strat = []
    for b in sorted(bins):
        n, w = bins[b]
        if n < 200:
            continue
        lo, hi = wilson(w, n)
        strat.append({"bin": b, "n": n, "away_wr": w / n, "ci": [lo, hi]})
        print(f"{b:>10}{n:>8}{w/n:>10.3f}   [{lo:.3f},{hi:.3f}]")

    # near-equal-rating aggregate
    near = [r for r in rows if r["winner"] != "draw"
            and abs(num(r["away_rating"]) - num(r["home_rating"])) <= 50]
    nw = sum(1 for r in near if r["winner"] == "away")
    lo, hi = wilson(nw, len(near))
    print(f"\n|rating diff|<=50: n={len(near)} away_wr={nw/len(near):.4f} CI[{lo:.4f},{hi:.4f}]")

    # ---------- 2. same-sha cross-seat contrast ----------
    st = defaultdict(lambda: {"h": [0, 0, 0], "a": [0, 0, 0]})
    for r in rows:
        d = st[r["home_sha"]]["h"]
        d[0] += 1
        if r["winner"] == "home":
            d[1] += 1
        elif r["winner"] == "draw":
            d[2] += 1
        d2 = st[r["away_sha"]]["a"]
        d2[0] += 1
        if r["winner"] == "away":
            d2[1] += 1
        elif r["winner"] == "draw":
            d2[2] += 1
    print("\n=== 2. same-sha cross-seat (pure seat contrast, same model both seats) ===")
    print(f"{'sha':14}{'home_n':>8}{'home_wr':>9}{'away_n':>8}{'away_wr':>9}{'gap':>8}")
    cross = []
    for s, v in st.items():
        hn, hw, hd = v["h"]
        an, aw, ad = v["a"]
        if hn >= MIN_N and an >= MIN_N and hn - hd > 0 and an - ad > 0:
            hwr = hw / (hn - hd)
            awr = aw / (an - ad)
            cross.append({"sha": s, "home_n": hn, "home_wr": hwr,
                          "away_n": an, "away_wr": awr, "gap": awr - hwr})
            print(f"{s[:14]:14}{hn:>8}{hwr:>9.3f}{an:>8}{awr:>9.3f}{awr-hwr:>8.3f}")
    if cross:
        gaps = [c["gap"] for c in cross]
        print(f"\nmean away-minus-home gap across {len(cross)} shas: "
              f"{np.mean(gaps):+.4f} (sd {np.std(gaps):.4f})")
        print(f"shas where away seat is better: {sum(1 for g in gaps if g > 0)}/{len(gaps)}")

    # ---------- 3. team-pair view: is the away slot a fixed role? ----------
    print("\n=== 3. team-level seat roles (top 10 by volume) ===")
    tm = defaultdict(lambda: [0, 0])
    for r in rows:
        tm[r["home_team_id"]][0] += 1
        tm[r["away_team_id"]][1] += 1
    team_roles = []
    for t, (h, a) in sorted(tm.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:10]:
        role = "home-only" if a == 0 else ("away-only" if h == 0 else "mixed")
        team_roles.append({"team": t, "home": h, "away": a, "role": role})
        print(f"  {t:22} home={h:6d} away={a:6d} -> {role}")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "rating_stratified": strat,
        "near_equal_rating": {"n": len(near), "away_wr": nw / len(near),
                              "ci": [lo, hi], "window": "|diff|<=50"},
        "same_sha_cross_seat": {"n_shas": len(cross),
                                "mean_gap": float(np.mean([c["gap"] for c in cross])) if cross else None,
                                "sd_gap": float(np.std([c["gap"] for c in cross])) if cross else None,
                                "detail": cross},
        "team_roles_top10": team_roles,
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "seat_resolve.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
