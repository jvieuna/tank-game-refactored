#!/usr/bin/env python3
"""V10Ln1 criteria: Wilson CI + Fisher exact on the 100-match gauntlet rows.

Reads the eval json files (local and/or server), computes:
  - per-opponent base vs cand (locked focus) rows with Fisher p and Wilson CI
  - constraint check (zero significant drops)
  - focus reading A (locked teacher_faithful) and reading B (teacher-proxy group,
    reported but NOT the delivered verdict)
  - extra read: cand vs prev (ab3f BC) on the focus opponent
Outputs meta/criteria_fisher.json and prints a table.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL_DIRS = [HERE.parent / "eval"]
KEYS = ["base_rusher", "rule_defend", "self_mirror", "rule_sniper",
        "koth_aggressive", "teacher_faithful", "goodd"]
GROUP = ["teacher_combined", "teacher_crit_sniper", "teacher_home_camp"]


def wilson(w, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 0.0]
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h) * 100, 1), round(min(1.0, c + h) * 100, 1)]


def fisher_two_sided(a, b, c, d):
    """Exact two-sided Fisher test on [[a,b],[c,d]] (no scipy dependency)."""
    from math import comb
    row1, row2 = a + b, c + d
    col1, col2 = a + c, b + d
    n = row1 + row2
    lo = max(0, col1 - row2)
    hi = min(row1, col1)
    def prob(x):
        return comb(col1, x) * comb(col2, row1 - x) / comb(n, row1)
    p_obs = prob(a)
    total = 0.0
    for x in range(lo, hi + 1):
        p = prob(x)
        if p <= p_obs + 1e-12:
            total += p
    return min(1.0, total)


def load(tag, key, folder="eval100"):
    for d in EVAL_DIRS:
        p = d / folder / f"{tag}_vs_{key}.json"
        if p.exists() and p.stat().st_size > 0:
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            n = j["wins_a"] + j["draws"] + j["wins_b"]
            return j["wins_a"], n, j["wins_b"], j["draws"]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", default=None)
    ap.add_argument("--out", default=str(HERE.parent / "meta" / "criteria_fisher.json"))
    args = ap.parse_args()
    if args.eval_dir:
        EVAL_DIRS[:] = [Path(args.eval_dir)]

    out = {"protocol": "mirrored-bo2 seed0 practice, 100 matches/opponent",
           "base": "outputs/residual_fusion_ppo.onnx (定版 rerun)",
           "cand": "work/v10ln1/runs/mixed_bc/bc_best.onnx",
           "prev": "work/distill_ab3f/runs/ab3f_bc/bc_best.onnx",
           "rows": {}, "missing": []}

    for k in KEYS:
        b = load("base", k)
        c = load("cand", k)
        p = load("prev", k)
        if not b or not c:
            out["missing"].append(k)
            continue
        wb, nb, lb, db = b
        wc, nc, lc, dc = c
        pv = fisher_two_sided(wc, nc - wc, wb, nb - wb)
        dp = (wc / nc - wb / nb) * 100
        row = {"base": f"{wb}/{db}/{lb}", "cand": f"{wc}/{dc}/{lc}",
               "base_wr": round(wb / nb * 100, 1), "cand_wr": round(wc / nc * 100, 1),
               "delta_pp": round(dp, 1),
               "base_wilson": wilson(wb, nb), "cand_wilson": wilson(wc, nc),
               "fisher_p": pv,
               "dir": "pos" if (pv < 0.05 and dp > 0) else ("neg" if (pv < 0.05 and dp < 0) else "ns")}
        if p:
            wp, np_, lp, dpp = p
            ppv = fisher_two_sided(wc, nc - wc, wp, np_ - wp)
            row["prev"] = f"{wp}/{dpp}/{lp}"
            row["prev_wr"] = round(wp / np_ * 100, 1)
            row["cand_vs_prev_fisher_p"] = ppv
            row["cand_vs_prev_delta_pp"] = round((wc / nc - wp / np_) * 100, 1)
            row["cand_vs_prev_dir"] = ("pos" if (ppv < 0.05 and wc / nc > wp / np_)
                                      else ("neg" if (ppv < 0.05 and wc / nc < wp / np_) else "ns"))
        out["rows"][k] = row

    # focus reading A (locked): teacher_faithful
    f = out["rows"].get("teacher_faithful")
    out["focus_reading_A_locked"] = (
        {"opponent": "teacher_faithful", **f, "hit": f["dir"] == "pos"} if f else None)

    # focus reading B (teacher-proxy group, pooled) -- reported only
    per = {}
    wc = nc = wb = nb = 0
    ok = True
    for k in GROUP:
        b = load("base", k, "eval_diag")
        c = load("cand", k, "eval_diag")
        if not b or not c:
            ok = False
            break
        wb += b[0]; nb += b[1]
        wc += c[0]; nc += c[1]
        per[k] = {"base": f"{b[0]}/{b[3]}/{b[2]}", "cand": f"{c[0]}/{c[3]}/{c[2]}"}
    if ok and per:
        pv = fisher_two_sided(wc, nc - wc, wb, nb - wb)
        out["focus_reading_B_group"] = {
            "opponents": GROUP, "per_proxy": per,
            "pooled": {"base": f"{wb}/{nb-wb}", "cand": f"{wc}/{nc-wc}",
                       "base_wr": round(wb / nb * 100, 1),
                       "cand_wr": round(wc / nc * 100, 1),
                       "delta_pp": round((wc / nc - wb / nb) * 100, 1),
                       "base_wilson": wilson(wb, nb), "cand_wilson": wilson(wc, nc),
                       "fisher_p": pv},
            "note": "事后换口径读法，不作为交付结论"}

    # constraint verdict
    down = [k for k, r in out["rows"].items()
            if r["dir"] == "neg" and k != "teacher_faithful"]
    out["constraints_sig_down"] = down
    focus_hit = bool(f and f["dir"] == "pos")
    out["verdict"] = {
        "focus_hit": focus_hit,
        "constraints_zero_sig_down": not down,
        "verdict": "PASS (判据成立)" if (focus_hit and not down) else "FAIL (负结果)",
        "criteria": "focus Fisher p<0.05 & delta>0 on teacher_faithful; "
                    "constraints zero significant drop",
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'opp':22s} {'base':>14s} {'cand':>14s} {'dpp':>7s} {'p':>12s} dir")
    for k, r in out["rows"].items():
        print(f"{k:22s} {r['base']:>14s} {r['cand']:>14s} {r['delta_pp']:>7.1f} "
              f"{r['fisher_p']:>12.2e} {r['dir']}")
    print("VERDICT:", json.dumps(out["verdict"], ensure_ascii=False))
    if out.get("focus_reading_B_group"):
        print("reading B pooled:", json.dumps(out["focus_reading_B_group"]["pooled"],
                                              ensure_ascii=False))


if __name__ == "__main__":
    main()
