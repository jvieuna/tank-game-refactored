#!/usr/bin/env python3
"""Cross-check Ln5b point-estimate 3-cycles against Ln5 ring_robust.py's near-cycle scan.

Both read the same underlying n>=20 cells, but they build the "non-significant edge"
direction differently. This script re-derives the near-3-cycle set from
work/v10ln5/out/pairs.tsv with ring_robust.py's exact logic and compares.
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
    cell = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        c = cell[(r["home_sha"], r["away_sha"])]
        c[0] += 1
        if r["winner"] == "home":
            c[1] += 1
        elif r["winner"] == "draw":
            c[2] += 1
    cell = {k: tuple(v) for k, v in cell.items()}

    # ---- ring_robust.py near-cycle logic (verbatim structure) ----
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
            if w / dec > 0.5:
                edges.setdefault((h, a), (n, w / dec, "ns"))
            else:
                edges.setdefault((a, h), (n, 1 - w / dec, "ns"))
    sig = {k: v for k, v in edges.items() if v[2] == "sig"}
    near = []
    for (a, b) in sig:
        for (b2, c) in sig.items():
            if b2 != b:
                continue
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
    print("ring_robust-style: sig edges=%d  TRUE_3CYCLE=%d  ns_against_order=%d"
          % (len(sig), len(true_cycles), len(ns_against)))
    for x in ns_against[:10]:
        print("   ns_against:", x["a"][:10], ">", x["b"][:10], ">", x["c"][:10],
              " c>a n=%d wr=%.4f" % (x["c_over_a_n"], x["c_over_a_wr"]))

    # ---- why the difference? inspect the specific Ln5b 3-cycles ----
    mat = json.load(open(ROOT / "data" / "sha_pair_matrix.json", encoding="utf-8"))
    cells_ge = [c for c in mat["directed"] if c["n"] >= MIN_N and c["decided"] > 0]
    print("\nmatrix cells n>=20:", len(cells_ge), " pairs.tsv cells n>=20:",
          sum(1 for k, v in cell.items() if v[0] >= MIN_N))

    # does the pairs.tsv cell dict contain the same keys as the matrix?
    mat_keys = {(c["home_sha"], c["away_sha"]) for c in cells_ge}
    tsv_keys = {k for k, v in cell.items() if v[0] >= MIN_N}
    print("keys only in matrix:", len(mat_keys - tsv_keys), "only in tsv:", len(tsv_keys - mat_keys))
    for k in list(mat_keys - tsv_keys)[:5]:
        print("   only-matrix:", k[0][:10], k[1][:10])
    for k in list(tsv_keys - mat_keys)[:5]:
        print("   only-tsv:", k[0][:10], k[1][:10], cell[k])

    # the two Ln5b 3-cycles
    w = json.load(open(ROOT / "work" / "v10ln5" / "out" / "weighted_graph.json", encoding="utf-8"))
    tris = w["weighted_connectivity"]["criterion_B_point_estimate_graph"]["top_triangles"]
    print("\nLn5b point-estimate 3-cycles:", len(tris))
    for t in tris:
        order = t["cycle_order"]
        print("  cycle:", [x[:10] for x in order], t["rates"])
        for i in range(3):
            x, y = order[i], order[(i + 1) % 3]
            key = (x, y)
            print("     %s>%s in tsv cell: %s" % (x[:10], y[:10],
                                                  cell.get(key, "ABSENT")))
            # the pair may be stored as (y,x)
            print("     %s>%s in tsv cell: %s" % (y[:10], x[:10],
                                                  cell.get((y, x), "ABSENT")))
        # are the 3 edges present in sig?
        for i in range(3):
            x, y = order[i], order[(i + 1) % 3]
            print("     sig edge %s->%s: %s" % (x[:10], y[:10], (x, y) in sig))


if __name__ == "__main__":
    main()
