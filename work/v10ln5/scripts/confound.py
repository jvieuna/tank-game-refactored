#!/usr/bin/env python3
"""V10Ln5 stage-3: seat-confound quantification + intransitivity (ring) test that
controls for seating via the common-opponent design.

The dataset is near-totally confounded: for 2064/2072 unordered pairs only ONE seating
is ever observed, so a directed "a beats b" edge cannot be separated from "home beats away".
The only seat-neutral evidence available is the COMMON-OPPONENT design:
for a fixed opponent O in a fixed seat, many models in the other seat are compared
against the identical opponent under identical conditions -> a valid relative ranking.

Intransitivity test: if model A beats O1 but loses to O2, while model B loses to O1 but
beats O2, no total order can explain it -> rock-paper-scissors (ring) evidence.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/confound.json
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from itertools import combinations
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

    # ---------- 1. seating observability ----------
    seat_obs = defaultdict(lambda: {"home": 0, "away": 0})
    for r in rows:
        seat_obs[r["home_sha"]]["home"] += 1
        seat_obs[r["away_sha"]]["away"] += 1
    n_home_only = sum(1 for v in seat_obs.values() if v["home"] and not v["away"])
    n_away_only = sum(1 for v in seat_obs.values() if v["away"] and not v["home"])
    n_both = sum(1 for v in seat_obs.values() if v["home"] and v["away"])

    # unordered pairs and their seating coverage
    un = defaultdict(lambda: {"ab": 0, "ba": 0})
    for r in rows:
        h, a = r["home_sha"], r["away_sha"]
        k = (h, a) if h < a else (a, h)
        un[k]["ab" if h == k[0] else "ba"] += 1
    un_both = sum(1 for v in un.values() if v["ab"] and v["ba"])
    un_one = len(un) - un_both
    # weighted: how much of the *volume* is in single-seating pairs
    vol_one = sum(v["ab"] + v["ba"] for v in un.values() if not (v["ab"] and v["ba"]))
    vol_all = sum(v["ab"] + v["ba"] for v in un.values())

    # ---------- 2. common-opponent rankings ----------
    # group by fixed opponent sha in fixed seat
    def rankings(seat_fixed):
        """seat_fixed='away' -> opponent is away, home models are compared."""
        groups = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))  # opp -> model -> [n,w,d]
        for r in rows:
            if seat_fixed == "away":
                opp, model, win = r["away_sha"], r["home_sha"], r["winner"] == "home"
            else:
                opp, model, win = r["home_sha"], r["away_sha"], r["winner"] == "away"
            g = groups[opp][model]
            g[0] += 1
            if win:
                g[1] += 1
            elif r["winner"] == "draw":
                g[2] += 1
        out = {}
        for opp, models in groups.items():
            ent = {}
            for m, (n, w, d) in models.items():
                if n < MIN_N:
                    continue
                dec = n - d
                if dec <= 0:
                    continue
                wr = w / dec
                lo, hi = wilson(w, dec)
                ent[m] = {"n": n, "w": w, "d": d, "decided": dec,
                          "wr": wr, "lo": lo, "hi": hi}
            if len(ent) >= 2:
                out[opp] = ent
        return out

    rank_away = rankings("away")   # opponent in away seat
    rank_home = rankings("home")   # opponent in home seat

    # ---------- 3. intransitivity test (common-opponent) ----------
    def find_reversals(rank, seat_name):
        """For each model pair (A,B) both measured vs >=2 common opponents,
        count opponents where A>B and where B>A."""
        # model -> opp -> wr
        per_model = defaultdict(dict)
        for opp, ent in rank.items():
            for m, d in ent.items():
                per_model[m][opp] = d
        models = sorted(per_model)
        reversals = []
        pair_agree = 0
        pair_mixed = 0
        for a, b in combinations(models, 2):
            common = set(per_model[a]) & set(per_model[b])
            if len(common) < 2:
                continue
            a_wins = 0
            b_wins = 0
            detail = []
            for opp in sorted(common):
                wa = per_model[a][opp]["wr"]
                wb = per_model[b][opp]["wr"]
                detail.append({"opp": opp, "wr_a": wa, "wr_b": wb,
                               "n_a": per_model[a][opp]["n"], "n_b": per_model[b][opp]["n"]})
                if wa > wb:
                    a_wins += 1
                elif wb > wa:
                    b_wins += 1
            if a_wins and b_wins:
                pair_mixed += 1
                reversals.append({"a": a, "b": b, "a_better_on": a_wins,
                                  "b_better_on": b_wins, "n_common": len(common),
                                  "detail": detail})
            elif a_wins or b_wins:
                pair_agree += 1
        return {"seat_of_compared_models": seat_name,
                "models_compared": len(models),
                "model_pairs_with_ge2_common_opponents": pair_agree + pair_mixed,
                "pairs_consistent": pair_agree,
                "pairs_with_reversal": pair_mixed,
                "reversal_rate": (pair_mixed / (pair_agree + pair_mixed)) if (pair_agree + pair_mixed) else None,
                "reversals": sorted(reversals, key=lambda x: -(x["a_better_on"] * x["b_better_on"]))[:15]}

    rev_away = find_reversals(rank_away, "opponent_away_models_home")
    rev_home = find_reversals(rank_home, "opponent_home_models_away")

    out = {
        "criteria": {"min_n": MIN_N, "wilson_z": Z},
        "confound": {
            "mirror_matches": len(rows),
            "shas_home_only": n_home_only,
            "shas_away_only": n_away_only,
            "shas_both_seats": n_both,
            "unordered_pairs": len(un),
            "pairs_both_seatings": un_both,
            "pairs_single_seating": un_one,
            "volume_in_single_seating_pairs": vol_one,
            "volume_total": vol_all,
            "volume_single_seating_share": vol_one / vol_all if vol_all else None,
        },
        "common_opponent": {
            "n_fixed_away_opponents_with_ge2_models": len(rank_away),
            "n_fixed_home_opponents_with_ge2_models": len(rank_home),
            "away_opponent_rankings": {o: {m: d["wr"] for m, d in e.items()}
                                       for o, e in sorted(rank_away.items(),
                                                          key=lambda kv: -sum(x["n"] for x in kv[1].values()))[:8]},
            "home_opponent_rankings": {o: {m: d["wr"] for m, d in e.items()}
                                       for o, e in sorted(rank_home.items(),
                                                          key=lambda kv: -sum(x["n"] for x in kv[1].values()))[:8]},
        },
        "intransitivity": {"opponent_away": rev_away, "opponent_home": rev_home},
    }
    p = ROOT / "work" / "v10ln5" / "out" / "confound.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(json.dumps(out["confound"], indent=1))
    for k in ("opponent_away", "opponent_home"):
        r = out["intransitivity"][k]
        print(f"\n=== {k} ({r['seat_of_compared_models']}) ===")
        print(f" models={r['models_compared']} pairs>=2common={r['model_pairs_with_ge2_common_opponents']} "
              f"consistent={r['pairs_consistent']} reversal={r['pairs_with_reversal']} "
              f"rate={r['reversal_rate']}")
        for rv in r["reversals"][:6]:
            print(f"   {rv['a'][:8]} vs {rv['b'][:8]}: A better on {rv['a_better_on']}, B better on {rv['b_better_on']} (of {rv['n_common']})")
            for d in rv["detail"]:
                print(f"      opp {d['opp'][:8]} nA={d['n_a']:4d} nB={d['n_b']:4d} wrA={d['wr_a']:.3f} wrB={d['wr_b']:.3f}")


if __name__ == "__main__":
    main()
