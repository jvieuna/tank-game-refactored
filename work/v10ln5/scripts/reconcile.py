#!/usr/bin/env python3
"""V10Ln5 stage-4: seat-controlled reconciliation with Ln4 + named-sha placement.

Because almost every sha occupies ONE seat only, a raw win rate is confounded with seat.
The controlled statistic: for a home-seated model M, compare its win rate against a
specific away opponent O with its win rate against ALL OTHER away opponents (same seat,
same population, only the opponent changes). The ratio/difference isolates opponent
strength from seat.

Reads: work/v10ln5/out/pairs.tsv
Writes: work/v10ln5/out/reconcile.json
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

TARGETS = {
    "e8c466b27e36": "teacher (教师)",
    "75d79f980cc2": "future-item (未来道具)",
    "ab3f71d94118": "ab3f",
    "969e53215969": "969e",
}


def wilson(w, n, z=Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def load():
    return [r for r in csv.DictReader(open(SRC, encoding="utf-8"), delimiter="\t")
            if r["home_sha"] and r["away_sha"] and r["home_sha"] != r["away_sha"]]


def seat_ctrl_vs(rows, opp_sha, opp_seat="away"):
    """For each model in the opposite seat, its WR vs opp_sha and vs all other opponents
    in that same seat."""
    res = {}
    if opp_seat == "away":
        models = defaultdict(lambda: {"n": 0, "w": 0, "d": 0})
        base = defaultdict(lambda: {"n": 0, "w": 0, "d": 0})
        for r in rows:
            m = r["home_sha"]
            if r["away_sha"] == opp_sha:
                d = models[m]
                d["n"] += 1
                if r["winner"] == "home":
                    d["w"] += 1
                elif r["winner"] == "draw":
                    d["d"] += 1
            else:
                d = base[m]
                d["n"] += 1
                if r["winner"] == "home":
                    d["w"] += 1
                elif r["winner"] == "draw":
                    d["d"] += 1
    else:
        models = defaultdict(lambda: {"n": 0, "w": 0, "d": 0})
        base = defaultdict(lambda: {"n": 0, "w": 0, "d": 0})
        for r in rows:
            m = r["away_sha"]
            if r["home_sha"] == opp_sha:
                d = models[m]
                d["n"] += 1
                if r["winner"] == "away":
                    d["w"] += 1
                elif r["winner"] == "draw":
                    d["d"] += 1
            else:
                d = base[m]
                d["n"] += 1
                if r["winner"] == "away":
                    d["w"] += 1
                elif r["winner"] == "draw":
                    d["d"] += 1

    for m, d in models.items():
        if d["n"] < MIN_N:
            continue
        dec = d["n"] - d["d"]
        if dec <= 0:
            continue
        wr = d["w"] / dec
        lo, hi = wilson(d["w"], dec)
        b = base[m]
        bdec = b["n"] - b["d"]
        bwr = b["w"] / bdec if bdec > 0 else None
        res[m] = {
            "n": d["n"], "w": d["w"], "d": d["d"], "decided": dec,
            "wr_vs_target": wr, "wilson_lo": lo, "wilson_hi": hi,
            "n_vs_others": b["n"], "wr_vs_others": bwr,
            "delta": (wr - bwr) if bwr is not None else None,
        }
    return res


def main():
    rows = load()
    allsha = {r["home_sha"] for r in rows} | {r["away_sha"] for r in rows}

    named = {}
    for pref, label in TARGETS.items():
        hits = [s for s in allsha if s.startswith(pref)]
        named[pref] = {"label": label, "shas": hits}

    # seat occupancy of each named sha
    for pref, info in named.items():
        for s in info["shas"]:
            h = [r for r in rows if r["home_sha"] == s]
            a = [r for r in rows if r["away_sha"] == s]
            hd = sum(1 for r in h if r["winner"] == "draw")
            hw = sum(1 for r in h if r["winner"] == "home")
            ad = sum(1 for r in a if r["winner"] == "draw")
            aw = sum(1 for r in a if r["winner"] == "away")
            info.setdefault("seat", {})[s] = {
                "home_n": len(h), "home_w": hw, "home_d": hd,
                "home_wr": hw / (len(h) - hd) if len(h) - hd else None,
                "away_n": len(a), "away_w": aw, "away_d": ad,
                "away_wr": aw / (len(a) - ad) if len(a) - ad else None,
                "teachers": sorted({(r["home_is_teacher"], r["away_is_teacher"])
                                    for r in h + a}),
            }

    out = {"criteria": {"min_n": MIN_N, "wilson_z": Z}, "named": named,
           "seat_controlled": {}}

    # seat-controlled: for each named sha used as the FIXED opponent
    for pref, info in named.items():
        for s in info["shas"]:
            h = [r for r in rows if r["home_sha"] == s]
            a = [r for r in rows if r["away_sha"] == s]
            entry = {}
            if len(a) >= MIN_N:
                entry["as_away_opponent"] = seat_ctrl_vs(rows, s, "away")
            if len(h) >= MIN_N:
                entry["as_home_opponent"] = seat_ctrl_vs(rows, s, "home")
            out["seat_controlled"][s] = entry

    p = ROOT / "work" / "v10ln5" / "out" / "reconcile.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # print seat-controlled tables
    for s, entry in out["seat_controlled"].items():
        label = next(v["label"] for k, v in named.items() if s.startswith(k))
        print(f"\n{'='*100}\nFIXED OPPONENT: {s[:16]}  ({label})")
        for mode, tbl in entry.items():
            print(f"\n  -- {mode} : comparing models in the OTHER seat --")
            items = sorted(tbl.items(), key=lambda kv: kv[1]["wr_vs_target"])
            print(f"    {'model':16}{'n':>6}{'WR_vs':>8}{'CI_lo':>8}{'CI_hi':>8}"
                  f"{'WR_vs_others':>14}{'n_others':>10}{'delta':>9}")
            for m, d in items:
                print(f"    {m[:16]:16}{d['n']:6d}{d['wr_vs_target']:8.3f}"
                      f"{d['wilson_lo']:8.3f}{d['wilson_hi']:8.3f}"
                      f"{(d['wr_vs_others'] if d['wr_vs_others'] is not None else float('nan')):14.3f}"
                      f"{d['n_vs_others']:10d}"
                      f"{(d['delta'] if d['delta'] is not None else float('nan')):9.3f}")


if __name__ == "__main__":
    main()
