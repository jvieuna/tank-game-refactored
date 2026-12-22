#!/usr/bin/env python3
"""V10Ln1 step 1: read-only scan of collector.db -> per-model-sha win rate vs teacher.

Runs ON the collector server via ssh stdin (nothing written on server).
DB opened strictly `file:...?mode=ro`.

Teacher match determination (task-specified, literal):
    home_is_teacher=1 OR away_is_teacher=1 OR away_team_id='teacher-squad'
Opponent (candidate) sha = the OTHER side's model_sha256
    (home_model_sha256 / away_model_sha256; NOT grouped by team_id).
Win = opponent side's winner token equals that side.
Win-rate = W / n (draws count as non-win, same as prior 43-game 69.8% figure).
Wilson 95% CI two-sided z=1.96.
Candidate criteria (pre-registered): n>=20 AND win_rate>=0.25 AND ci_lo>0.10.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import sys
from collections import defaultdict

DB = os.path.expanduser("~/tankgo/collector/collector.db")
Z = 1.959963984540054


def wilson(w, n, z=Z):
    if n == 0:
        return (0.0, 0.0)
    p = w / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, cen - half), min(1.0, cen + half))


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    total_m = con.execute("select count(*) from matches").fetchone()[0]
    total_r = con.execute("select count(*) from replays").fetchone()[0]
    joined = con.execute(
        "select count(*) from matches m join replays r on m.match_id=r.match_id"
    ).fetchone()[0]
    rng = con.execute("select min(started_at), max(started_at) from matches").fetchone()

    q = """
    SELECT json_extract(m.match_json,'$.id'),
           json_extract(m.match_json,'$.status'),
           json_extract(m.match_json,'$.home_is_teacher'),
           json_extract(m.match_json,'$.away_is_teacher'),
           json_extract(m.match_json,'$.home_team_id'),
           json_extract(m.match_json,'$.away_team_id'),
           json_extract(m.match_json,'$.home_model_sha256'),
           json_extract(m.match_json,'$.away_model_sha256'),
           json_extract(m.match_json,'$.winner'),
           json_extract(m.match_json,'$.started_at'),
           (r.match_id IS NOT NULL)
    FROM matches m LEFT JOIN replays r ON m.match_id = r.match_id
    """
    per = defaultdict(lambda: {
        "w": 0, "d": 0, "l": 0, "n": 0,
        "accounts": set(), "teacher_shas": set(), "teacher_teams": set(),
        "with_replay": 0, "tmin": None, "tmax": None,
        "by_mode": defaultdict(int), "other_shas": set(),
    })
    teacher_shas = defaultdict(int)
    teacher_teams = defaultdict(int)
    teacher_matches = 0
    tmin = tmax = None
    no_sha = 0
    both_teacher = 0
    status_counter = defaultdict(int)

    cur = con.execute(q)
    for (mid, status, hT, aT, hteam, ateam, hsha, asha, winner, started, has_replay) in cur:
        status_counter[status] += 1
        hT = bool(hT) or (hteam == "teacher-squad")
        aT = bool(aT) or (ateam == "teacher-squad")
        if not (hT or aT):
            continue
        teacher_matches += 1
        if hT and aT:
            both_teacher += 1
            continue
        if hT:
            tsha, osha, oteam, oside, tteam = hsha, asha, ateam, 1, hteam
        else:
            tsha, osha, oteam, oside, tteam = asha, hsha, hteam, 0, ateam
        if not osha:
            no_sha += 1
            continue
        teacher_shas[(tsha or "?")[:12]] += 1
        teacher_teams[tteam or "?"] += 1
        if started:
            if tmin is None or started < tmin:
                tmin = started
            if tmax is None or started > tmax:
                tmax = started
        d = per[osha]
        d["n"] += 1
        tw = "home" if oside == 0 else "away"
        if winner == tw:
            d["w"] += 1
        elif winner == "draw":
            d["d"] += 1
        else:
            d["l"] += 1
        if oteam:
            d["accounts"].add(oteam)
        if tsha:
            d["teacher_shas"].add(tsha)
        if tteam:
            d["teacher_teams"].add(tteam)
        if has_replay:
            d["with_replay"] += 1
        if started:
            if d["tmin"] is None or started < d["tmin"]:
                d["tmin"] = started
            if d["tmax"] is None or started > d["tmax"]:
                d["tmax"] = started

    rows = []
    for sha, d in per.items():
        w, n = d["w"], d["n"]
        wr = w / n if n else 0.0
        lo, hi = wilson(w, n)
        rows.append({
            "sha": sha, "sha12": sha[:12],
            "n": n, "w": w, "d": d["d"], "l": d["l"],
            "win_rate": round(wr, 6),
            "wilson_lo": round(lo, 6), "wilson_hi": round(hi, 6),
            "accounts": len(d["accounts"]), "with_replay": d["with_replay"],
            "teacher_shas": sorted(s[:12] for s in d["teacher_shas"]),
            "tmin": d["tmin"], "tmax": d["tmax"],
        })
    rows.sort(key=lambda r: (-r["wilson_lo"], -r["n"]))
    cands = [r for r in rows if r["n"] >= 20 and r["win_rate"] >= 0.25 and r["wilson_lo"] > 0.10]
    ab3f = next((r for r in rows if r["sha"].startswith("ab3f71d94118")), None)

    out = {
        "db": "~/tankgo/collector/collector.db (mode=ro)",
        "matches_total": total_m, "replays_total": total_r, "matches_with_replay": joined,
        "started_at_min": rng[0], "started_at_max": rng[1],
        "status_counts": dict(status_counter),
        "teacher_matches": teacher_matches,
        "teacher_both_sides": both_teacher,
        "teacher_matches_no_opp_sha": no_sha,
        "teacher_scan_time_min": tmin, "teacher_scan_time_max": tmax,
        "teacher_shas": dict(sorted(teacher_shas.items(), key=lambda kv: -kv[1])),
        "teacher_team_ids": dict(sorted(teacher_teams.items(), key=lambda kv: -kv[1])),
        "n_distinct_opponent_shas": len(rows),
        "criteria": {"min_n": 20, "min_win_rate": 0.25, "min_wilson_lo": 0.10},
        "candidates": cands,
        "ab3f": ab3f,
        "top20_by_wilson_lo": rows[:20],
        "rows": rows,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    con.close()


if __name__ == "__main__":
    main()
