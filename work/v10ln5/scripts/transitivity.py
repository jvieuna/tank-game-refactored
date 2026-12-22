#!/usr/bin/env python3
"""V10Ln5 stage-8: the decisive transitivity test using both-seating pairs.

A ring (A>B>C>A) requires that no total order fits. The only seat-neutral evidence in this
dataset is the handful of unordered pairs observed in BOTH seatings: for such a pair, if the
same model wins regardless of seat, that pair is a CONSISTENT order (no seat artifact, no
reversal). If the winner flips with seat, the pair is seat-determined.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/transitivity.json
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

    # per (unordered pair) x seating -> counts of each side winning
    un = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))  # pair -> seating -> [n, k0_wins, draws]
    for r in rows:
        h, a = r["home_sha"], r["away_sha"]
        k = (h, a) if h < a else (a, h)
        seat = "k0_home" if h == k[0] else "k1_home"
        d = un[k][seat]
        d[0] += 1
        if r["winner"] == "draw":
            d[2] += 1
        elif (r["winner"] == "home") == (seat == "k0_home"):
            d[1] += 1  # k[0] won

    both = []
    for k, seats in un.items():
        if "k0_home" not in seats or "k1_home" not in seats:
            continue
        n0, w0, d0 = seats["k0_home"]
        n1, w1, d1 = seats["k1_home"]
        dec0, dec1 = n0 - d0, n1 - d1
        if dec0 <= 0 or dec1 <= 0:
            continue
        wr0 = w0 / dec0   # k0 win rate when k0 is home
        wr1 = w1 / dec1   # k0 win rate when k1 is home
        # consistent order => k0 wins in both seatings (both >0.5) or loses in both (<0.5)
        both_above = wr0 > 0.5 and wr1 > 0.5
        both_below = wr0 < 0.5 and wr1 < 0.5
        consistent = both_above or both_below
        lo0, hi0 = wilson(w0, dec0)
        lo1, hi1 = wilson(w1, dec1)
        # both significant in the same direction?
        sig_consistent = (lo0 > 0.5 and lo1 > 0.5) or (hi0 < 0.5 and hi1 < 0.5)
        both.append({
            "k0": k[0], "k1": k[1],
            "k0_home": {"n": n0, "k0_wr": wr0, "ci": [lo0, hi0]},
            "k1_home": {"n": n1, "k0_wr": wr1, "ci": [lo1, hi1]},
            "consistent_order": consistent,
            "significant_consistent": sig_consistent,
            "winner": (k[0] if (wr0 + wr1) / 2 > 0.5 else k[1]),
        })

    both.sort(key=lambda x: -(x["k0_home"]["n"] + x["k1_home"]["n"]))

    n_pairs = len(both)
    n_cons = sum(1 for x in both if x["consistent_order"])
    n_sigcons = sum(1 for x in both if x["significant_consistent"])

    print(f"unordered pairs observed in BOTH seatings: {n_pairs}")
    print(f"  consistent order (same model wins regardless of seat): {n_cons}/{n_pairs}")
    print(f"  significantly consistent (both CIs same side of 0.5): {n_sigcons}/{n_pairs}")
    print()
    for x in both:
        flag = "CONSISTENT" if x["consistent_order"] else "SEAT-FLIP"
        sigf = " [SIG]" if x["significant_consistent"] else ""
        print(f"  {x['k0'][:10]} vs {x['k1'][:10]}  {flag}{sigf}")
        print(f"     {x['k0'][:8]}=home n={x['k0_home']['n']:5d} k0wr={x['k0_home']['k0_wr']:.3f} "
              f"CI[{x['k0_home']['ci'][0]:.3f},{x['k0_home']['ci'][1]:.3f}]")
        print(f"     {x['k1'][:8]}=home n={x['k1_home']['n']:5d} k0wr={x['k1_home']['k0_wr']:.3f} "
              f"CI[{x['k1_home']['ci'][0]:.3f},{x['k1_home']['ci'][1]:.3f}]")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "both_seating_pairs": n_pairs,
        "consistent_order": n_cons,
        "significant_consistent": n_sigcons,
        "seat_flip": n_pairs - n_cons,
        "detail": both,
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "transitivity.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
