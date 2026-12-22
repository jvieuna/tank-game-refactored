#!/usr/bin/env python3
"""V10Ln4-B融 diagnostic probe (read-only): understand two anomalies from step 1.

A) 969e's opponent-cap shrink 2210 -> 13 matches. Is it a real ticks
   concentration on one opponent team, or a bug?
B) 969e shows vs_future == 0 even though the task premise says 969e beat the
   future-item model 505 times. What are the ACTUAL opponent shas of 969e,
   and what shas sit opposite 75d79f980cc2?

Prints a JSON report to stdout. DB opened `mode=ro`.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections import Counter

DB = os.path.expanduser("~/tankgo/collector/collector.db")
FUTURE = "75d79f980cc2"
S969 = "969e53215969"


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def side_stats(m, side):
    ms = m.get("match_stats")
    if not isinstance(ms, dict):
        return None
    for s in ms.get("sides") or []:
        if isinstance(s, dict) and s.get("side") == side:
            return s
    return None


def ticks_of(m):
    t = to_float(m.get("ticks"))
    if t is None:
        ms = m.get("match_stats")
        if isinstance(ms, dict):
            t = to_float(ms.get("ticks"))
    return int(t or 0)


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = {}

    # --- B1: what shas sit opposite the future model, and how often ---
    qf = """
    SELECT m.match_json FROM matches m JOIN replays r ON m.match_id=r.match_id
    WHERE json_extract(m.match_json,'$.home_model_sha256') LIKE ?
       OR json_extract(m.match_json,'$.away_model_sha256') LIKE ?
    """
    rows = con.execute(qf, (FUTURE + "%", FUTURE + "%")).fetchall()
    opp_counter = Counter()
    winner_of_future_loss = Counter()
    n_future = 0
    future_full = set()
    for (mj,) in rows:
        try:
            m = json.loads(mj)
        except Exception:
            continue
        h = m.get("home_model_sha256") or ""
        a = m.get("away_model_sha256") or ""
        hs = m.get("home_side")
        if hs is None:
            continue
        if h.startswith(FUTURE):
            fs, osha = hs, a
            future_full.add(h)
        elif a.startswith(FUTURE):
            fs, osha = (1 - hs), h
            future_full.add(h)
        else:
            continue
        n_future += 1
        opp_counter[osha[:12]] += 1
        w = m.get("winner")
        if w == "draw":
            continue
        wside = hs if w == "home" else (1 - hs)
        if wside != fs:
            winner_of_future_loss[osha[:12]] += 1
    out["future_side_full_shas"] = sorted(future_full)
    out["future_matches_with_replay"] = n_future
    out["top_opp_shas_against_future"] = opp_counter.most_common(20)
    out["winner_sha_dist_where_future_lost"] = winner_of_future_loss.most_common(20)

    # --- B2: what are 969e's actual opponent shas? ---
    q9 = """
    SELECT m.match_json FROM matches m JOIN replays r ON m.match_id=r.match_id
    WHERE json_extract(m.match_json,'$.home_model_sha256') LIKE ?
       OR json_extract(m.match_json,'$.away_model_sha256') LIKE ?
    """
    rows9 = con.execute(q9, (S969 + "%", S969 + "%")).fetchall()
    opp9 = Counter()
    opp9_team = Counter()
    ticks_by_team = Counter()
    team_names = {}
    n9 = 0
    for (mj,) in rows9:
        try:
            m = json.loads(mj)
        except Exception:
            continue
        h = m.get("home_model_sha256") or ""
        a = m.get("away_model_sha256") or ""
        hs = m.get("home_side")
        if hs is None:
            continue
        if h.startswith(S969):
            ms, osha, oteam = hs, a, m.get("away_team_id")
            oname = m.get("away_name")
        elif a.startswith(S969):
            ms, osha, oteam = (1 - hs), h, m.get("home_team_id")
            oname = m.get("home_name")
        else:
            continue
        n9 += 1
        opp9[osha[:12]] += 1
        opp9_team[oteam or "?"] += 1
        team_names[oteam or "?"] = oname
        ticks_by_team[oteam or "?"] += ticks_of(m)
    out["n_969e_matches"] = n9
    out["top_opp_shas_against_969e"] = opp9.most_common(20)
    out["top_opp_teams_against_969e"] = [
        [t, c, team_names.get(t), ticks_by_team[t],
         round(ticks_by_team[t] / max(1, sum(ticks_by_team.values())), 4)]
        for t, c in opp9_team.most_common(20)]

    # --- A: the per-opponent cap simulation on 969e, stage by stage ---
    gated = []
    for (mj,) in rows9:
        try:
            m = json.loads(mj)
        except Exception:
            continue
        if m.get("status") != "completed":
            continue
        h = m.get("home_model_sha256") or ""
        a = m.get("away_model_sha256") or ""
        hs = m.get("home_side")
        if hs is None:
            continue
        if h.startswith(S969):
            ms, oteam = hs, m.get("away_team_id")
        elif a.startswith(S969):
            ms, oteam = (1 - hs), m.get("home_team_id")
        else:
            continue
        r = to_float(m.get("home_rating_before") if ms == hs else m.get("away_rating_before"))
        if r is None or r < 1400.0:
            continue
        st = side_stats(m, ms)
        if not isinstance(st, dict):
            continue
        g = to_float(st.get("guard_rate"))
        shots = to_float(st.get("shots"))
        bc = to_float(st.get("base_capture")) or 0.0
        koth = to_float(st.get("koth_ticks")) or 0.0
        if g is None or g > 0.5 or shots is None or shots < 1:
            continue
        if not (bc > 0 or koth > 0):
            continue
        gated.append((m, oteam or "?", ticks_of(m)))

    total_ticks = sum(t for _, _, t in gated)
    per_team_ticks = Counter()
    for _, t, tk in gated:
        per_team_ticks[t] += tk
    out["969e_gated_matches"] = len(gated)
    out["969e_gated_total_ticks"] = total_ticks
    out["969e_gated_ticks_by_team"] = per_team_ticks.most_common(20)
    out["969e_gated_team_tick_share"] = [
        [t, tk, round(tk / max(1, total_ticks), 4)]
        for t, tk in per_team_ticks.most_common(20)]

    # stage-by-stage fixed point
    stage = [("initial", len(gated), total_ticks)]
    ordered = sorted(gated, key=lambda x: (x[0].get("started_at") or ""), reverse=True)
    cur = ordered
    for it in range(1, 8):
        tot = sum(t for _, _, t in cur)
        if tot <= 0:
            break
        cap = 0.30 * tot
        newp = Counter()
        newk = []
        for m, team, tk in cur:
            if newp[team] + tk <= cap + 1e-9:
                newk.append((m, team, tk))
                newp[team] += tk
        nt = sum(t for _, _, t in newk)
        stage.append((f"iter{it}", len(newk), nt))
        if nt >= tot - 1e-9 or nt == 0:
            break
        cur = newk
    out["969e_cap_fixedpoint_stages"] = stage
    out["969e_cap_final_team_share"] = [
        [t, tk, round(tk / max(1, sum(t for _, _, t in cur)), 4)]
        for t, tk in Counter({}).most_common(0)]
    final_per = Counter()
    for _, team, tk in cur:
        final_per[team] += tk
    ft = max(1, sum(final_per.values()))
    out["969e_cap_final_team_share"] = [
        [t, tk, round(tk / ft, 4)] for t, tk in final_per.most_common(20)]

    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    con.close()


if __name__ == "__main__":
    main()
