#!/usr/bin/env python3
"""V10Ln5 stage-10: (a) how well is the seat effect identified? (b) the future-item
home-seat natural experiment, (c) binomial tests for the Ln4 reconciliation.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "work" / "v10ln5" / "out" / "pairs.tsv"
MIN_N = 20


def binom_p(k, n, p0):
    """Two-sided exact binomial test."""
    if n == 0:
        return 1.0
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

    # ---- (a) seat identification strength ----
    st = defaultdict(lambda: [0, 0])
    for r in rows:
        st[r["home_sha"]][0] += 1
        st[r["away_sha"]][1] += 1
    n_both50 = sum(1 for h, a in st.values() if h >= 50 and a >= 50)
    n_both20 = sum(1 for h, a in st.values() if h >= MIN_N and a >= MIN_N)
    n_both1 = sum(1 for h, a in st.values() if h > 0 and a > 0)
    # how much volume sits in both-seat shas
    vol_both = sum(h + a for h, a in st.values() if h > 0 and a > 0)
    vol_all = sum(h + a for h, a in st.values())

    print("=== (a) seat-effect identification ===")
    print(f"shas with >=1 game in both seats: {n_both1}")
    print(f"shas with >={MIN_N} games in both seats: {n_both20}")
    print(f"shas with >=50 games in both seats: {n_both50}")
    print(f"volume in both-seat shas: {vol_both}/{vol_all} = {vol_both/vol_all:.1%}")
    print("=> the seat coefficient is identified only by the small both-seat subset;")
    print("   for the other {:.1%} of volume seat and model are collinear.".format(
        1 - vol_both / vol_all))

    # ---- (b) future-item home natural experiment ----
    TARGET = [s for s in st if s.startswith("75d79f980cc2")][0]
    home_g = [r for r in rows if r["home_sha"] == TARGET]
    hw = sum(1 for r in home_g if r["winner"] == "home")
    hd = sum(1 for r in home_g if r["winner"] == "draw")
    hdec = len(home_g) - hd
    print(f"\n=== (b) future-item {TARGET[:12]} as HOME (natural experiment) ===")
    print(f"n={len(home_g)} W={hw} D={hd} L={hdec-hw}  home_wr={hw/hdec:.3f}")
    base_home = None
    # baseline: home win rate among all decided matches
    allhw = sum(1 for r in rows if r["winner"] == "home")
    allaw = sum(1 for r in rows if r["winner"] == "away")
    base_home = allhw / (allhw + allaw)
    print(f"dataset-wide home win rate: {base_home:.3f}")
    p_vs_base = binom_p(hw, hdec, base_home)
    print(f"binomial test vs dataset home rate {base_home:.3f}: p={p_vs_base:.3e}")
    for r in sorted(home_g, key=lambda r: r["started_at"]):
        print(f"   {r['started_at']} away={r['away_sha'][:12]} winner={r['winner']:5s} "
              f"score home={r['home_score']} away={r['away_score']} ranked={r['ranked']}")

    # ---- (c) Ln4 claim: no universal predator for future-item ----
    opp = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        if r["away_sha"] == TARGET:
            d = opp[r["home_sha"]]
            d[0] += 1
            if r["winner"] == "home":
                d[1] += 1
            elif r["winner"] == "draw":
                d[2] += 1
    ge = [(h, n, w, d) for h, (n, w, d) in opp.items() if n >= MIN_N]
    rates = [(h, w / (n - d)) for h, n, w, d in ge if n - d > 0]
    rates.sort(key=lambda x: -x[1])
    print(f"\n=== (c) Ln4 reconciliation: opponents of future-item with n>={MIN_N} ===")
    print(f"opponents: {len(rates)}")
    print(f"opponents with WR>=20%: {sum(1 for _, r in rates if r >= 0.2)}")
    print(f"max opponent WR: {rates[0][1]:.3f} ({rates[0][0][:12]})")
    print(f"opponents with WR>=50%: {sum(1 for _, r in rates if r >= 0.5)}")

    out = {
        "seat_identification": {
            "shas_both_seats_any": n_both1,
            "shas_both_seats_ge20": n_both20,
            "shas_both_seats_ge50": n_both50,
            "volume_share_both_seat": vol_both / vol_all,
            "note": "seat coefficient identified only by both-seat subset; rest is collinear",
        },
        "future_item_home_experiment": {
            "sha": TARGET, "n": len(home_g), "w": hw, "d": hd, "decided": hdec,
            "home_wr": hw / hdec if hdec else None,
            "dataset_home_rate": base_home,
            "binom_p_vs_dataset_home_rate": p_vs_base,
            "games": [{k: r[k] for k in ("started_at", "away_sha", "winner",
                                         "home_score", "away_score", "ranked")}
                      for r in sorted(home_g, key=lambda r: r["started_at"])],
        },
        "ln4_reconciliation": {
            "sha": TARGET,
            "opponents_n_ge_20": len(rates),
            "opponents_wr_ge_20pct": sum(1 for _, r in rates if r >= 0.2),
            "opponents_wr_ge_50pct": sum(1 for _, r in rates if r >= 0.5),
            "max_opponent_wr": rates[0][1] if rates else None,
            "max_opponent_sha": rates[0][0] if rates else None,
            "detail": [{"opponent": h, "wr": r} for h, r in rates],
        },
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "ln4_test.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
