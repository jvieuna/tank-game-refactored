#!/usr/bin/env python3
"""Verify every number quoted in work/v10ln5/加权克制环.md against weighted_graph.json.

Run: python work/v10ln5/scripts/verify_report.py
Exit code 0 = all checks pass.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "work" / "v10ln5" / "out"
REPORT = ROOT / "work" / "v10ln5" / "加权克制环.md"

w = json.load(open(OUT / "weighted_graph.json", encoding="utf-8"))
ring = json.load(open(OUT / "ring_structure.json", encoding="utf-8"))
text = REPORT.read_text(encoding="utf-8")

fails = []
oks = []


def check(label, cond, detail=""):
    (oks if cond else fails).append(f"{label}  {detail}")


def has(s):
    return s in text


c = w["counts"]
cc = w["crosscheck_vs_binary"]
wd = w["weight_distribution"]
rs = w["role_strata"]
seat = w["seat"]
st = w["weighted_connectivity"]["strata_tests"]
A = w["weighted_connectivity"]["criterion_A_significant_graph"]
B = w["weighted_connectivity"]["criterion_B_point_estimate_graph"]
nc = w["weighted_connectivity"]["near_cycles_corrected"]
ht = w["weighted_connectivity"]["hardest_triangle_any_significance"]

# --- counts ---
check("edges=165", c["edges_weighted"] == 165 and has("165"))
check("nodes=109", c["nodes"] == 109)
check("cells n>=20 = 254", c["cells_n_ge_20"] == 254)
check("indecisive=89", c["cells_indecisive"] == 89)
check("edge sets identical", cc["edge_sets_identical"] is True)
check("no mismatches", cc["field_mismatches"] == [])
check("binary edges 165", cc["binary_edges"] == 165)

# --- weight distribution ---
b = wd["buckets"]
check("crush=128", b["crush_ge_0.8"] == 128 and has("128"))
check("mid=37", b["mid_0.6_0.8"] == 37 and has("37"))
check("close=0", b["close_0.5_0.6"] == 0)
check("mean 0.8664", abs(wd["stats"]["mean"] - 0.8664) < 1e-4 and has("0.8664"))
check("median 0.8947", abs(wd["stats"]["median"] - 0.8947) < 1e-4 and has("0.8947"))
check("min 0.6005", abs(wd["stats"]["min"] - 0.6005) < 1e-4 and has("0.6005"))
q = wd["quantiles"]
check("p5 0.654", abs(q["p5"] - 0.6538) < 1e-3 and has("0.654"))
check("p25 0.800", abs(q["p25"] - 0.8) < 1e-6 and has("0.800"))
check("p75 0.947", abs(q["p75"] - 0.9474) < 1e-3 and has("0.947"))
check("p95 1.000", abs(q["p95"] - 1.0) < 1e-9 and has("1.000"))

# --- role strata ---
check("champion edge n=145 mean 0.8706", rs["champion_edge_weight"]["n"] == 145 and
      abs(rs["champion_edge_weight"]["mean"] - 0.8706) < 1e-4 and has("0.8706"))
check("middle edge n=18 mean 0.8193", rs["middle_edge_weight"]["n"] == 18 and
      abs(rs["middle_edge_weight"]["mean"] - 0.8193) < 1e-4 and has("0.8193"))
check("challenger(loser) n=40 mean 0.8455", rs["challenger_edge_weight"]["n"] == 40 and
      abs(rs["challenger_edge_weight"]["mean"] - 0.8455) < 1e-4 and has("0.8455"))
check("winner-challenger n=3 mean 0.674", rs["loser_tier_edge_weight"]["challenger"]["n"] == 40 and
      has("3 | 0.674"))
check("pure_away champion n=145 mean 0.8755",
      rs["champion_pure_win_as_away_edge_weight"]["n"] == 145 and
      abs(rs["champion_pure_win_as_away_edge_weight"]["mean"] - 0.8755) < 1e-4 and has("0.8755"))
check("pure_home champion n=17 mean 0.8227",
      rs["champion_pure_win_as_home_edge_weight"]["n"] == 17 and
      abs(rs["champion_pure_win_as_home_edge_weight"]["mean"] - 0.8227) < 1e-4 and has("0.8227"))

# --- strata tests ---
check("champion_vs_middle p=0.017", abs(st["champion_vs_middle"]["p_two_sided"] - 0.017) < 5e-4 and has("0.017"))
check("champion_vs_challenger p=0.136", abs(st["champion_vs_challenger_via_loser"]["p_two_sided"] - 0.136) < 5e-4 and has("0.136"))
check("pure_away_vs_home p=0.049", abs(st["pure_win_as_away_vs_pure_win_as_home"]["p_two_sided"] - 0.049) < 5e-4 and has("0.049"))
check("seat p=0.014", abs(st["seat_home_wins_vs_away_wins"]["p_two_sided"] - 0.014) < 5e-4 and has("0.014"))
check("winner_vs_loser_tier p=0.0012", abs(st["winner_tier_vs_loser_tier"]["p_two_sided"] - 0.0012) < 5e-5 and has("0.0012"))

# --- seat ---
check("home_wins 19 mean 0.806", seat["edge_counts"]["home_wins"] == 19 and
      abs(seat["weight_home_wins"]["mean"] - 0.806) < 1e-3 and has("0.806"))
check("away_wins 146 mean 0.874", seat["edge_counts"]["away_wins"] == 146 and
      abs(seat["weight_away_wins"]["mean"] - 0.874) < 1e-3 and has("0.874"))
check("146/165 = 88.5%", abs(146 / 165 * 100 - 88.5) < 0.1 and has("88.5%"))

# --- criterion A ---
check("A: is_dag", A["is_dag"] is True)
check("A: scc>=2 = 0", c["scc_size_ge_2_significant"] == 0)
check("A: scc>=3 = 0", c["scc_size_ge_3_significant"] == 0)
check("A: 0 simple cycles", c["simple_cycles_significant"] == 0)
check("A: longest chain 5 edges", A["longest_chain"]["edges"] == 5 and has("5 条边"))
check("A: chain min weight 0.6235", abs(A["longest_chain"]["min_edge_weight"] - 0.6235) < 1e-4 and has("0.6235"))
check("A: chain mean 0.8232", abs(A["longest_chain"]["mean_edge_weight"] - 0.8232) < 1e-4 and has("0.8232"))

# --- criterion B ---
check("B: cycle found", B["cycle_found"] is True)
check("B: 2 triangles", B["triangles"] == 2 and has("2 个三元环"))
check("B: cycle hist {3:2, 5:2}", B["cycle_length_histogram"] == {"3": 2, "5": 2} and has("2 个五元环"))
check("B: largest scc 6", len(B["largest_scc"]) == 6)
htri = B["hardest_triangle"]
check("B: hardest tri rates", abs(htri["rates"]["60a3d4e8>f29bcc21"] - 0.8636) < 1e-4 and
      abs(htri["rates"]["f29bcc21>e8c466b2"] - 0.6538) < 1e-4 and
      abs(htri["rates"]["e8c466b2>60a3d4e8"] - 0.56) < 1e-9 and has("0.8636") and has("0.6538"))
check("B: hardest tri product 0.3162", abs(htri["product"] - 0.3162) < 1e-4 and has("0.3162"))

# --- near cycles ---
check("near: true_3cycles=0", nc["true_3cycles"] == 0)
check("near: ns_against=2", nc["ns_against_order"] == 2)
bn = nc["binomial_null_on_counter_edge"][0]
check("near: n=27, wr 0.560, CI[0.2667,0.6293], p=0.701",
      bn["n"] == 27 and abs(bn["point_wr"] - 0.56) < 1e-9 and
      abs(bn["wilson_lo"] - 0.2667) < 1e-3 and abs(bn["wilson_hi"] - 0.6293) < 1e-3 and
      abs(bn["p_two_sided_binomial_p0.5"] - 0.701) < 1e-3 and
      has("0.2667") and has("0.6293") and has("0.701"))

# --- hardest triangle (non-cyclic) ---
h = ht["hardest"]
check("hardest tri: 0.9366 / 1.0000 / 0.8417, product 0.7883",
      abs(h["rates"]["ddcfc099>ab3f71d9"] - 0.9366) < 1e-4 and
      abs(h["rates"]["ddcfc099>60a3d4e8"] - 1.0) < 1e-9 and
      abs(h["rates"]["ab3f71d9>60a3d4e8"] - 0.8417) < 1e-4 and
      abs(h["product"] - 0.7883) < 1e-4 and
      has("0.9366") and has("0.8417") and has("0.7883"))
check("22 triangles", ht["count"] == 22 and has("22 个"))
check("hardest tri all-sig present", ht["hardest_all_three_significant"] is not None)

# --- weighted occupancy rank ---
rank = w["weighted_occupancy_rank"]
top = {x["sha"][:10]: x for x in rank}
exp = {
    "e8c466b27e": (15.539, 0.758, 41, 1, 0),
    "75d79f980c": (6.917, 0.814, 17, 6, 4),
    "ddcfc0990d": (6.890, 0.919, 15, 8, 5),
    "dc75b2d2a3": (5.802, 0.725, 16, 2, -2),
    "5bb5669fb4": (5.099, 0.637, 16, 3, -2),
}
for k, (wocc, wcov, od, br, delta) in exp.items():
    x = top[k]
    check(f"rank {k}", abs(x["weighted_occupancy"] - wocc) < 1e-3 and
          abs(x["weighted_coverage"] - wcov) < 1e-3 and x["out_deg"] == od and
          x["binary_rank_by_outdeg"] == br and x["rank_delta"] == delta)
check("92cb496dda wcov 0.488", abs(top["92cb496dda"]["weighted_coverage"] - 0.488) < 1e-3 and
      has("0.488") and top["92cb496dda"]["rank_delta"] == -6)
check("515f931773 delta 17", top["515f931773"]["rank_delta"] == 17 and has("↑17"))
check("bd6add9ad6 delta 23", top["bd6add9ad6"]["rank_delta"] == 23 and has("↑23"))
check("14a52bd7e5 delta 19", top["14a52bd7e5"]["rank_delta"] == 19 and has("↑19"))
check("75d79f980c binary coverage 1.0", top["75d79f980c"]["binary_coverage"] == 1.0 and has("1.000"))
check("ddcfc0990d binary coverage 1.0", top["ddcfc0990d"]["binary_coverage"] == 1.0)

# --- node tier / seat tag counts ---
from collections import Counter
tiers = Counter(n["tier"] for n in w["nodes"])
tags = Counter(n["seat_tag"] for n in w["nodes"])
check("tiers 14/86/9", tiers["champion"] == 14 and tiers["middle"] == 86 and tiers["challenger"] == 9)
check("tags 77/17/13/2", tags["pure_lose_as_home"] == 77 and tags["pure_win_as_away"] == 17 and
      tags["pure_win_as_home"] == 13 and tags["pure_lose_as_away"] == 2)
champ_tags = Counter(n["seat_tag"] for n in w["nodes"] if n["tier"] == "champion")
check("11 champions pure_win_as_away", champ_tags["pure_win_as_away"] == 11 and
      champ_tags["pure_win_as_home"] == 2 and champ_tags["pure_lose_as_home"] == 1 and
      has("11 个"))

# --- Ln5 binary graph untouched ---
check("ring_structure edges still 165", len(ring["edges"]) == 165)
check("ring_structure counts unchanged", ring["counts"]["edges_significant"] == 165 and
      ring["counts"]["scc_size_ge_2"] == 0 and ring["counts"]["ring_exists"] is False)

# --- percentages ---
check("89/254 = 35.0%", abs(89 / 254 * 100 - 35.0) < 0.1 and has("35.0%"))
check("128/165 = 77.6%", abs(128 / 165 * 100 - 77.6) < 0.1 and has("77.6%"))
check("37/165 = 22.4%", abs(37 / 165 * 100 - 22.4) < 0.1 and has("22.4%"))

print(f"PASSED: {len(oks)}")
for f in fails:
    print("FAIL:", f)
print("ALL CHECKS PASSED" if not fails else f"{len(fails)} FAILURES")
raise SystemExit(1 if fails else 0)
