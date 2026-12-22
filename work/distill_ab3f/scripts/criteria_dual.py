#!/usr/bin/env python3
"""Dual-reading focus analysis + final verdict table.

The task text lists focus=教师代理 and constraints=(faithful / GooDd / 同分段),
which implies 教师代理 != faithful. Project convention (round-3 issue, V8 cards)
uses 教师代理(组) for the 3-proxy trio combined/crit_sniper/home_camp, while
'faithful' = teacher_faithful. PREREGISTER locked teacher_faithful as focus
before eval; this script reports BOTH readings transparently -- no cherry pick.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from scipy.stats import fisher_exact

HERE = Path(__file__).resolve().parent
E = HERE.parent / "eval"


def wilson(w, n, z=1.96):
    p = w / n; d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return [round(max(0,c-h)*100,1), round(min(1,c+h)*100,1)]


def get(tag, key, folder="eval100"):
    return json.loads((E/folder/f"{tag}_vs_{key}.json").read_text(encoding="utf-8"))


def one(tag, key, folder="eval100"):
    d = get(tag, key, folder)
    n = d["wins_a"]+d["draws"]+d["wins_b"]
    return d["wins_a"], n, d["win_rate_a"]*100


def fisher(wc, nc, wb, nb):
    t = [[wc, nc-wc], [wb, nb-wb]]
    odds, p = fisher_exact(t)
    return round(float(p), 6), round((wc/nc-wb/nb)*100, 1)


KEYS = ["base_rusher", "rule_defend", "self_mirror", "rule_sniper",
        "koth_aggressive", "teacher_faithful", "goodd"]
GROUP = ["teacher_combined", "teacher_crit_sniper", "teacher_home_camp"]

out = {"note": "dual reading of 教师代理; PREREGISTER locked teacher_faithful before eval",
       "rows_7": {}, "focus_reading_A_locked": None, "focus_reading_B_group": None,
       "constraints_sig_down": []}

for k in KEYS:
    wc, nc, rc = one("cand", k); wb, nb, rb = one("base", k)
    p, dp = fisher(wc, nc, wb, nb)
    out["rows_7"][k] = {"base": f"{wb}/{nb-wb}", "cand": f"{wc}/{nc-wc}",
        "base_wr": round(rb,1), "cand_wr": round(rc,1), "delta_pp": dp,
        "base_wilson": wilson(wb,nb), "cand_wilson": wilson(wc,nc),
        "fisher_p": p, "dir": "pos" if (p<0.05 and dp>0) else "neg" if (p<0.05 and dp<0) else "ns"}

# Reading A (locked): focus = teacher_faithful
f = out["rows_7"]["teacher_faithful"]
out["focus_reading_A_locked"] = {"opponent": "teacher_faithful", **f,
    "hit": f["dir"] == "pos"}

# Reading B (literal task text): focus = teacher-proxy GROUP, pooled over 3x100
wc = nc = wb = nb = 0
per = {}
for k in GROUP:
    a, an, _ = one("cand", k, "eval_diag"); b, bn, _ = one("base", k, "eval_diag")
    wc += a; nc += an; wb += b; nb += bn
    p, dp = fisher(a, an, b, bn)
    per[k] = {"base": f"{b}/{bn-b}", "cand": f"{a}/{an-a}",
              "delta_pp": dp, "fisher_p": p, "dir": "pos" if (p<0.05 and dp>0) else "neg" if (p<0.05 and dp<0) else "ns"}
p, dp = fisher(wc, nc, wb, nb)
out["focus_reading_B_group"] = {
    "opponents": GROUP, "per_proxy": per,
    "pooled": {"base": f"{wb}/{nb-wb}", "cand": f"{wc}/{nc-wc}",
               "base_wr": round(wb/nb*100,1), "cand_wr": round(wc/nc*100,1),
               "delta_pp": dp, "base_wilson": wilson(wb,nb), "cand_wilson": wilson(wc,nc),
               "fisher_p": p, "dir": "pos" if (p<0.05 and dp>0) else "neg" if (p<0.05 and dp<0) else "ns"},
    "hit_pooled": (p < 0.05 and dp > 0),
    "n_proxies_sig_pos": sum(1 for v in per.values() if v["dir"] == "pos")}

CONSTRAINT = ["goodd", "base_rusher", "rule_defend", "rule_sniper", "koth_aggressive", "self_mirror"]
out["constraints_sig_down"] = [k for k in CONSTRAINT if out["rows_7"][k]["dir"] == "neg"]
out["no_sig_down"] = not out["constraints_sig_down"]
out["verdict_A_locked"] = "a" if (out["focus_reading_A_locked"]["hit"] and out["no_sig_down"]) else "b"
out["verdict_B_group_pooled"] = "a" if (out["focus_reading_B_group"]["hit_pooled"] and out["no_sig_down"]) else "b"

(HERE.parent/"meta"/"criteria_dual_reading.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

print("=== 7 gauntlet ===")
for k, r in out["rows_7"].items():
    print(f"{k:18s} {r['base_wr']:>5}% -> {r['cand_wr']:>5}%  d={r['delta_pp']:+5.1f}pp  p={r['fisher_p']:<10} {r['dir']}")
print("\n=== focus reading A (LOCKED, teacher_faithful) ===")
print(" hit=", out["focus_reading_A_locked"]["hit"], "verdict=", out["verdict_A_locked"])
print("=== focus reading B (literal 教师代理组, pooled 3x100) ===")
print(" pooled:", out["focus_reading_B_group"]["pooled"])
print(" per-proxy sig-pos count=", out["focus_reading_B_group"]["n_proxies_sig_pos"], "/3")
print(" hit_pooled=", out["focus_reading_B_group"]["hit_pooled"], "verdict=", out["verdict_B_group_pooled"])
print("\nconstraints sig_down=", out["constraints_sig_down"], "no_sig_down=", out["no_sig_down"])
