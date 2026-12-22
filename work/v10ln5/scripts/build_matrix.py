#!/usr/bin/env python3
"""V10Ln5 stage-1: build sha pair matrix + sha overall stats from pairs.tsv.

Reads: work/v10ln5/out/pairs.tsv (exported read-only from server collector.db)
Writes: data/sha_pair_matrix.json, data/sha_overall.json, work/v10ln5/out/seat_diag.json

Locked judgement constants (do not tune after seeing results):
  MIN_N = 20           per-pair sample threshold
  WILSON_Z = 1.959964  95% CI
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "work" / "v10ln5" / "out" / "pairs.tsv"
MIN_N = 20
Z = 1.959963984540054


def wilson(w: int, n: int, z: float = Z):
    if n <= 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def load():
    rows = []
    with open(SRC, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if not r["home_sha"] or not r["away_sha"]:
                continue
            rows.append(r)
    return rows


def main():
    rows = load()
    total = len(rows)
    mirror = [r for r in rows if r["home_sha"] != r["away_sha"]]
    same_sha = total - len(mirror)

    # ---------- cell accumulation ----------
    # cell key (a,b) means a was home, b was away -> a's win rate vs b in that seating
    cell = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "l": 0,
                                "n_ranked": 0, "w_ranked": 0, "d_ranked": 0,
                                "n_practice": 0, "w_practice": 0, "d_practice": 0,
                                "first": None, "last": None})
    seat = defaultdict(lambda: {"home_n": 0, "home_w": 0, "home_d": 0,
                                "away_n": 0, "away_w": 0, "away_d": 0})

    for r in mirror:
        h, a, w = r["home_sha"], r["away_sha"], r["winner"]
        c = cell[(h, a)]
        c["n"] += 1
        if w == "home":
            c["w"] += 1
        elif w == "away":
            c["l"] += 1
        else:
            c["d"] += 1
        rk = r["ranked"] == "1"
        if rk:
            c["n_ranked"] += 1
            if w == "home":
                c["w_ranked"] += 1
            elif w == "draw":
                c["d_ranked"] += 1
        else:
            c["n_practice"] += 1
            if w == "home":
                c["w_practice"] += 1
            elif w == "draw":
                c["d_practice"] += 1
        ts = r["started_at"]
        if c["first"] is None or ts < c["first"]:
            c["first"] = ts
        if c["last"] is None or ts > c["last"]:
            c["last"] = ts

        sh = seat[h]
        sh["home_n"] += 1
        if w == "home":
            sh["home_w"] += 1
        elif w == "draw":
            sh["home_d"] += 1
        sa = seat[a]
        sa["away_n"] += 1
        if w == "away":
            sa["away_w"] += 1
        elif w == "draw":
            sa["away_d"] += 1

    # ---------- sha overall ----------
    overall = defaultdict(lambda: {"games": 0, "w": 0, "d": 0, "l": 0,
                                   "opponents_all": set(), "opponents_n20": set(),
                                   "teams": set()})
    for r in mirror:
        h, a, w = r["home_sha"], r["away_sha"], r["winner"]
        oh = overall[h]
        oh["games"] += 1
        oh["teams"].add(r["home_team_id"])
        oh["opponents_all"].add(a)
        if w == "home":
            oh["w"] += 1
        elif w == "draw":
            oh["d"] += 1
        else:
            oh["l"] += 1
        oa = overall[a]
        oa["games"] += 1
        oa["teams"].add(r["away_team_id"])
        oa["opponents_all"].add(h)
        if w == "away":
            oa["w"] += 1
        elif w == "draw":
            oa["d"] += 1
        else:
            oa["l"] += 1

    # ---------- pair matrix (undirected head-to-head view + directed seating view) ----------
    # undirected: combine both seatings for the same unordered pair
    und = defaultdict(lambda: {"n": 0, "w_a": 0, "d": 0, "cells": []})
    for (h, a), c in cell.items():
        k = (h, a) if h < a else (a, h)
        # a-side (k[0]) wins
        if h == k[0]:
            und[k]["w_a"] += c["w"]
        else:
            und[k]["w_a"] += c["l"]
        und[k]["n"] += c["n"]
        und[k]["d"] += c["d"]

    pair_matrix = []
    n_ge20 = 0
    for (h, a), c in sorted(cell.items(), key=lambda kv: -kv[1]["n"]):
        dec = c["n"] - c["d"]
        wr = c["w"] / dec if dec else None
        lo, hi = wilson(c["w"], dec)
        rec = {
            "home_sha": h,
            "away_sha": a,
            "n": c["n"],
            "w": c["w"],
            "d": c["d"],
            "l": c["l"],
            "decided": dec,
            "win_rate_home": wr,
            "wilson_lo": lo,
            "wilson_hi": hi,
            "n_ranked": c["n_ranked"],
            "w_ranked": c["w_ranked"],
            "d_ranked": c["d_ranked"],
            "n_practice": c["n_practice"],
            "w_practice": c["w_practice"],
            "d_practice": c["d_practice"],
            "first": c["first"],
            "last": c["last"],
            "meets_min_n": c["n"] >= MIN_N,
        }
        if c["n"] >= MIN_N:
            n_ge20 += 1
        pair_matrix.append(rec)

    undirected = []
    n_und_ge20 = 0
    for (x, y), u in sorted(und.items(), key=lambda kv: -kv[1]["n"]):
        dec = u["n"] - u["d"]
        wr = u["w_a"] / dec if dec else None
        lo, hi = wilson(u["w_a"], dec)
        if u["n"] >= MIN_N:
            n_und_ge20 += 1
        undirected.append({
            "sha_x": x, "sha_y": y, "n": u["n"], "w_x": u["w_a"], "d": u["d"],
            "l_x": dec - u["w_a"], "decided": dec, "win_rate_x": wr,
            "wilson_lo": lo, "wilson_hi": hi, "meets_min_n": u["n"] >= MIN_N,
        })

    # ---------- opponents with n>=20 (for ring graph) ----------
    for (h, a), c in cell.items():
        if c["n"] >= MIN_N:
            overall[h]["opponents_n20"].add(a)
            overall[a]["opponents_n20"].add(h)

    sha_overall = []
    for s, o in sorted(overall.items(), key=lambda kv: -kv[1]["games"]):
        dec = o["games"] - o["d"]
        wr = o["w"] / dec if dec else None
        lo, hi = wilson(o["w"], dec)
        sha_overall.append({
            "sha": s,
            "games": o["games"],
            "w": o["w"], "d": o["d"], "l": o["l"], "decided": dec,
            "win_rate": wr, "wilson_lo": lo, "wilson_hi": hi,
            "opponents_all": len(o["opponents_all"]),
            "opponents_n20": len(o["opponents_n20"]),
            "teams": sorted(o["teams"]),
            "n_teams": len(o["teams"]),
            "seat": {
                "home_n": seat[s]["home_n"], "home_w": seat[s]["home_w"],
                "home_d": seat[s]["home_d"],
                "away_n": seat[s]["away_n"], "away_w": seat[s]["away_w"],
                "away_d": seat[s]["away_d"],
            },
        })

    # ---------- seat diagnostics ----------
    hw = sum(1 for r in mirror if r["winner"] == "home")
    aw = sum(1 for r in mirror if r["winner"] == "away")
    dr = sum(1 for r in mirror if r["winner"] == "draw")
    seat_diag = {
        "matches_total": total,
        "matches_same_sha_excluded": same_sha,
        "matches_mirror": len(mirror),
        "home_wins": hw, "away_wins": aw, "draws": dr,
        "home_win_rate_decided": hw / (hw + aw) if hw + aw else None,
        "away_win_rate_decided": aw / (hw + aw) if hw + aw else None,
        "wilson_home": wilson(hw, hw + aw),
        "ranked": {}, "practice": {},
    }
    for rk, name in ((True, "ranked"), (False, "practice")):
        sub = [r for r in mirror if (r["ranked"] == "1") == rk]
        h2 = sum(1 for r in sub if r["winner"] == "home")
        a2 = sum(1 for r in sub if r["winner"] == "away")
        d2 = sum(1 for r in sub if r["winner"] == "draw")
        seat_diag[name] = {
            "n": len(sub), "home": h2, "away": a2, "draw": d2,
            "home_win_rate_decided": h2 / (h2 + a2) if h2 + a2 else None,
        }

    out_dir = ROOT / "data"
    out_dir.mkdir(exist_ok=True)
    meta = {
        "source": "server ~/tankgo/collector/collector.db (read-only, mode=ro) via json_extract",
        "source_rows": total,
        "min_n": MIN_N,
        "wilson_z": Z,
        "distinct_sha": len(overall),
        "ordered_cells": len(cell),
        "ordered_cells_n_ge_20": n_ge20,
        "unordered_pairs": len(und),
        "unordered_pairs_n_ge_20": n_und_ge20,
    }
    with open(out_dir / "sha_pair_matrix.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "directed": pair_matrix, "undirected": undirected}, f,
                  ensure_ascii=False, indent=1)
    with open(out_dir / "sha_overall.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "shas": sha_overall}, f, ensure_ascii=False, indent=1)
    with open(ROOT / "work" / "v10ln5" / "out" / "seat_diag.json", "w", encoding="utf-8") as f:
        json.dump(seat_diag, f, ensure_ascii=False, indent=1)

    print(json.dumps(meta, indent=1))
    print("seat:", json.dumps(seat_diag, indent=1))


if __name__ == "__main__":
    main()
