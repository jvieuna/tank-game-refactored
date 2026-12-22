#!/usr/bin/env python3
"""V10Ln5 stage-12: account-level vs sha-level reconciliation.

Discovered while reconciling Ln4: the account 未来道具研究所 (team id in REPORT) rotated
through 10 different model sha256 values with win rates from 1.6% to 96.5%. This makes
"ab3f beats 未来道具 10.1%" ambiguous unless the statistical unit is stated.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/account_rotation.json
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
ACCT = "team-51e0e3a79c"
AB3F = "ab3f71d94118"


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

    acc = [r for r in rows if r["home_team_id"] == ACCT or r["away_team_id"] == ACCT]

    per_sha = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "first": None, "last": None})
    for r in acc:
        is_home = r["home_team_id"] == ACCT
        s = r["home_sha"] if is_home else r["away_sha"]
        d = per_sha[s]
        d["n"] += 1
        won = (r["winner"] == "home") if is_home else (r["winner"] == "away")
        if won:
            d["w"] += 1
        elif r["winner"] == "draw":
            d["d"] += 1
        ts = r["started_at"]
        if d["first"] is None or ts < d["first"]:
            d["first"] = ts
        if d["last"] is None or ts > d["last"]:
            d["last"] = ts

    rotation = []
    for s, d in sorted(per_sha.items(), key=lambda kv: -kv[1]["n"]):
        dec = d["n"] - d["d"]
        lo, hi = wilson(d["w"], dec)
        rotation.append({"sha": s, "n": d["n"], "w": d["w"], "d": d["d"],
                         "wr": d["w"] / dec if dec else None, "ci": [lo, hi],
                         "first": d["first"], "last": d["last"]})

    # ab3f vs account (account level) and vs each account sha
    ab = [r for r in acc if r["home_sha"].startswith(AB3F) or r["away_sha"].startswith(AB3F)]
    abw = 0
    abd = 0
    per_sha_ab = defaultdict(lambda: [0, 0, 0])
    for r in ab:
        is_home = r["home_team_id"] == ACCT
        acct_sha = r["home_sha"] if is_home else r["away_sha"]
        d = per_sha_ab[acct_sha]
        d[0] += 1
        # ab3f won means the non-account side won
        ab3f_won = (r["winner"] == "away") if is_home else (r["winner"] == "home")
        if ab3f_won:
            d[1] += 1
            abw += 1
        elif r["winner"] == "draw":
            d[2] += 1
            abd += 1
    ab_dec = len(ab) - abd
    ab_lo, ab_hi = wilson(abw, ab_dec)

    per_sha_ab_out = []
    for s, (n, w, d) in sorted(per_sha_ab.items(), key=lambda kv: -kv[1][0]):
        dec = n - d
        lo, hi = wilson(w, dec)
        per_sha_ab_out.append({"account_sha": s, "n": n, "ab3f_w": w, "d": d,
                               "ab3f_wr": w / dec if dec else None, "ci": [lo, hi]})

    print(f"account {ACCT}: {len(acc)} games across {len(per_sha)} distinct sha")
    print(f"{'sha':18}{'n':>7}{'wr':>8}  {'first':26}{'last':26}")
    for x in rotation:
        print(f"{x['sha'][:18]:18}{x['n']:7d}{(x['wr'] or 0):8.4f}  "
              f"{x['first']:26}{x['last']:26}")
    print(f"\nwin rate spread across sha: {min(x['wr'] for x in rotation if x['wr'] is not None):.4f}"
          f" .. {max(x['wr'] for x in rotation if x['wr'] is not None):.4f}")
    print(f"\nab3f vs ACCOUNT (account level): n={len(ab)} W={abw} D={abd} "
          f"wr={abw/ab_dec:.4f} CI[{ab_lo:.4f},{ab_hi:.4f}]")
    print("  Ln4 reported 10.1%")
    print("\nab3f vs each account sha:")
    for x in per_sha_ab_out:
        print(f"  {x['account_sha'][:14]:14} n={x['n']:5d} ab3f_wr={x['ab3f_wr']:.4f} "
              f"CI[{x['ci'][0]:.4f},{x['ci'][1]:.4f}]")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "account": ACCT,
        "account_total_games": len(acc),
        "distinct_sha_on_account": len(per_sha),
        "sha_rotation": rotation,
        "ab3f_vs_account": {"n": len(ab), "w": abw, "d": abd,
                            "wr": abw / ab_dec if ab_dec else None,
                            "ci": [ab_lo, ab_hi], "ln4_reported": 0.101},
        "ab3f_vs_each_account_sha": per_sha_ab_out,
    }
    json.dump(out, open(ROOT / "work" / "v10ln5" / "out" / "account_rotation.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
