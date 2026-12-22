#!/usr/bin/env python3
"""G3 evaluator self-check for V10Ln1: 定版 20-match rows vs project reference.

Same reference discovery as work/distill_ab3f/scripts/g3_check.py, but reads
work/v10ln1/eval/eval20 (our own base rows).
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

ROOT = Path("tank-game")
EVAL = ROOT / "work" / "v10ln1" / "eval" / "eval20"
FIELDS = ["wins_a", "draws", "wins_b", "win_rate_a", "avg_score_a", "avg_score_b",
          "avg_ticks", "series_wins_a", "series_wins_b"]
KEYS = ["base_rusher", "rule_defend", "self_mirror", "rule_sniper",
        "koth_aggressive", "teacher_faithful", "goodd"]

refs = []
for f in glob.glob(str(ROOT / "kanban_*_scratch" / "eval_summary.json")):
    try:
        d = json.loads(Path(f).read_text(encoding="utf-8"))
    except Exception:
        continue
    rows = d.get("rows", [])
    if rows and isinstance(rows[0], dict) and "base" in rows[0] and rows[0].get("opponent_key") == KEYS[0]:
        refs.append((f, rows))
assert refs, "no reference eval_summary.json"


def check(rb):
    total = matched = 0
    detail = {}
    for key in KEYS:
        got = json.loads((EVAL / f"base_vs_{key}.json").read_text(encoding="utf-8"))
        ref = rb[key]
        bad = []
        for fl in FIELDS:
            gv, rv = got[fl], ref[fl]
            ok = (abs(gv - rv) < 1e-9) if isinstance(gv, float) else (gv == rv)
            total += 1; matched += int(ok)
            if not ok:
                bad.append(f"{fl}:{gv}!={rv}")
        detail[key] = (not bad, bad)
    return matched, total, detail


best = None
for f, rows in refs:
    rb = {r["opponent_key"]: r["base"] for r in rows}
    m, t, detail = check(rb)
    n_ok = sum(1 for v in detail.values() if v[0])
    print(f"ref={Path(f).name}: fields {m}/{t}, opponents {n_ok}/7")
    if best is None or m > best[0]:
        best = (m, t, n_ok, f, detail)
m, t, n_ok, f, detail = best
print(f"BEST ref={Path(f).name}: fields {m}/{t}, opponents {n_ok}/7")
for k, (ok, bad) in detail.items():
    print(f"  {k}: {'OK' if ok else 'MISMATCH ' + ';'.join(bad)}")
out = {"ref": str(f), "fields_matched": m, "fields_total": t,
       "opponents_ok": n_ok, "opponents_total": len(KEYS),
       "pass": bool(m == t and n_ok == len(KEYS)),
       "detail": {k: {"ok": v[0], "bad": v[1]} for k, v in detail.items()}}
(ROOT / "work" / "v10ln1" / "meta" / "g3_selfcheck.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("G3 PASS" if out["pass"] else "G3 FAIL")
