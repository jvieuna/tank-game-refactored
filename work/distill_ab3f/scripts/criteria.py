#!/usr/bin/env python3
"""distill-ab3f criteria: 100-match Fisher exact (two-sided) cand vs base rerun.

Predeclared in reports/PREREGISTER.md (locked before eval):
  FOCUS    = teacher_faithful significant positive (p<0.05, delta>0)
  CONSTRAINT= no significant decline (p<0.05, delta<0) on
              goodd/base_rusher/rule_defend/rule_sniper/koth_aggressive/self_mirror
  verdict  = focus_hit AND no_sig_down -> 成立(a), else 负结果(b)
Also reports Wilson CI on each 100-match win_rate and teacher-proxy-group diagnostics.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from scipy.stats import fisher_exact

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent / "eval"
FOCUS = "teacher_faithful"
CONSTRAINT = ["goodd", "base_rusher", "rule_defend", "rule_sniper", "koth_aggressive", "self_mirror"]
DIAG = ["teacher_combined", "teacher_crit_sniper", "teacher_home_camp"]


def load(tag, key, folder="eval100"):
    p = EVAL / folder / f"{tag}_vs_{key}.json"
    return json.loads(p.read_text(encoding="utf-8"))


def wilson(w, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = w / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (max(0.0, c-h), min(1.0, c+h))


def row(key, folder="eval100"):
    b = load("base", key, folder); c = load("cand", key, folder)
    nb = b["wins_a"] + b["draws"] + b["wins_b"]
    nc = c["wins_a"] + c["draws"] + c["wins_b"]
    # Fisher on W vs (D+L), two-sided
    table = [[c["wins_a"], c["draws"] + c["wins_b"]],
             [b["wins_a"], b["draws"] + b["wins_b"]]]
    odds, p = fisher_exact(table)
    dp = (c["win_rate_a"] - b["win_rate_a"]) * 100
    bl, bu = wilson(b["wins_a"], nb); cl, cu = wilson(c["wins_a"], nc)
    return {
        "key": key,
        "base_WDL": f"{b['wins_a']}/{b['draws']}/{b['wins_b']}",
        "cand_WDL": f"{c['wins_a']}/{c['draws']}/{c['wins_b']}",
        "base_wr": round(float(b["win_rate_a"])*100, 1),
        "cand_wr": round(float(c["win_rate_a"])*100, 1),
        "delta_pp": round(dp, 1),
        "base_wilson": [round(bl*100,1), round(bu*100,1)],
        "cand_wilson": [round(cl*100,1), round(cu*100,1)],
        "odds_ratio": (round(float(odds), 4) if odds == odds else None),
        "fisher_p": (f"{float(p):.4g}"),
        "sig": bool(p < 0.05),
        "dir": ("pos" if (p < 0.05 and dp > 0) else "neg" if (p < 0.05 and dp < 0) else "ns"),
    }


def main():
    focus = row(FOCUS)
    const = [row(k) for k in CONSTRAINT]
    diag = []
    for k in DIAG:
        try:
            diag.append(row(k, "eval_diag"))
        except FileNotFoundError:
            pass
    focus_hit = focus["dir"] == "pos"
    sig_down = [r["key"] for r in const if r["dir"] == "neg"]
    no_sig_down = not sig_down
    verdict = "a" if (focus_hit and no_sig_down) else "b"
    result = {
        "preregister": "work/distill_ab3f/reports/PREREGISTER.md (locked before eval)",
        "baseline": "定版 residual_fusion_ppo 同协议重跑 (100场 mirrored-bo2 seed0)",
        "focus": focus, "constraint": const, "diagnostics_not_in_criteria": diag,
        "focus_hit": focus_hit, "sig_down": sig_down, "no_sig_down": no_sig_down,
        "verdict": verdict,
        "verdict_text": ("成立(a): 教师代理显著正且约束零显著下降" if verdict == "a"
                         else f"负结果(b): focus_hit={focus_hit}, sig_down={sig_down}"),
        "note": "Fisher 双侧 W vs (D+L); Wilson 95% CI on win_rate; 双目标L0不派(代理≠真教师H13)",
    }
    (HERE.parent / "meta" / "criteria_100.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"FOCUS  {FOCUS}: base {focus['base_WDL']} ({focus['base_wr']}%, CI {focus['base_wilson']}) "
          f"cand {focus['cand_WDL']} ({focus['cand_wr']}%, CI {focus['cand_wilson']}) "
          f"d={focus['delta_pp']:+.1f}pp p={focus['fisher_p']} dir={focus['dir']}")
    for r in const:
        print(f"CONST  {r['key']:18s}: {r['base_wr']}% -> {r['cand_wr']}% "
              f"d={r['delta_pp']:+.1f}pp p={r['fisher_p']} dir={r['dir']}")
    for r in diag:
        print(f"DIAG   {r['key']:18s}: {r['base_wr']}% -> {r['cand_wr']}% "
              f"d={r['delta_pp']:+.1f}pp p={r['fisher_p']} dir={r['dir']}")
    print(f"\nsig_down={sig_down} focus_hit={focus_hit} no_sig_down={no_sig_down} "
          f"VERDICT=({verdict}) {result['verdict_text']}")


if __name__ == "__main__":
    main()
