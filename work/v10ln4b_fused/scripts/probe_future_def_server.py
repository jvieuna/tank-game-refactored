#!/usr/bin/env python3
"""V10Ln4-B融 probe #2 (read-only): pin down the "future item" definition.

Observed contradiction in probe #1:
  * sha-prefix 75d79f980cc2 -> only 520 matches in OUR collector.db
    (452 win / 66 loss / 2 draw) -- matches the A card's own scan_wins.json.
  * but the task premise says: future item 11,577 games, 1,318 losses,
    and the winner-sha dist 969e(505) > 19ce(363) > ab3f(214) > f29b(44).
  * 969e plays 4,686 of its 4,706 matches against team-51e0e3a79c
    ("未来道具研究所"), yet the OPPONENT MODEL SHA there is
    ddcfc0990d7b / a0a4391602ff -- NOT 75d79f980cc2.

=> the future-item INSTITUTE (a team) switches its model sha; 75d79f980cc2 is
   only one of its shas. So "future item" must be defined at TEAM level for
   the task premise to hold. Measure both and report both.

Also measures the pool-level opponent-cap behaviour (the ≤30% per-opponent
rule applied to the UNION of the 4 members) vs per-member application.

DB opened `mode=ro`. Nothing written.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections import Counter

DB = os.path.expanduser("~/tankgo/collector/collector.db")
FUTURE_TEAM = "team-51e0e3a79c"
FUTURE_SHA_PREFIX = "75d79f980cc2"
MEMBERS = ["969e53215969", "19ce75dc7ad2", "ab3f71d94118", "f29bcc219fcd"]
MAX_OPP_SHARE = 0.30


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def ticks_of(m):
    t = to_float(m.get("ticks"))
    if t is None:
        ms = m.get("match_stats")
        if isinstance(ms, dict):
            t = to_float(ms.get("ticks"))
    return int(t or 0)


def side_stats(m, side):
    ms = m.get("match_stats")
    if not isinstance(ms, dict):
        return None
    for s in ms.get("sides") or []:
        if isinstance(s, dict) and s.get("side") == side:
            return s
    return None


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = {}

    # ---------- 1. TEAM-level future-item stats over the whole DB ----------
    q = """
    SELECT m.match_json FROM matches m JOIN replays r ON m.match_id=r.match_id
    """
    n_team_games = 0
    team_wdl = Counter()
    winner_sha_when_team_lost = Counter()
    winner_team_when_team_lost = Counter()
    team_model_shas = Counter()
    team_games_vs_member = Counter()
    total_games = 0
    for (mj,) in con.execute(q):
        total_games += 1
        try:
            m = json.loads(mj)
        except Exception:
            continue
        hteam = m.get("home_team_id")
        ateam = m.get("away_team_id")
        hsha = m.get("home_model_sha256") or ""
        asha = m.get("away_model_sha256") or ""
        hs = m.get("home_side")
        if hteam == FUTURE_TEAM:
            fs = hs
            osha = asha
        elif ateam == FUTURE_TEAM:
            fs = (1 - hs) if hs is not None else None
            osha = hsha
        else:
            continue
        n_team_games += 1
        team_model_shas[(osha if fs == hs else hsha)[:12] if False else ""] += 0
        fsha = (hsha if hteam == FUTURE_TEAM else asha)[:12]
        team_model_shas[fsha] += 1
        for mem in MEMBERS:
            if osha.startswith(mem):
                team_games_vs_member[mem] += 1
        w = m.get("winner")
        if w == "draw":
            team_wdl["draw"] += 1
            continue
        if hs is None:
            continue
        wside = hs if w == "home" else (1 - hs)
        if wside == fs:
            team_wdl["win"] += 1
        else:
            team_wdl["loss"] += 1
            winner_sha_when_team_lost[osha[:12]] += 1
            winner_team_when_team_lost[
                m.get("away_team_id") if fs == 0 else m.get("home_team_id")] += 1
    out["db_total_matches_with_replay"] = total_games
    out["future_team_id"] = FUTURE_TEAM
    out["future_team_games_with_replay"] = n_team_games
    out["future_team_wdl"] = dict(team_wdl)
    out["future_team_model_shas"] = team_model_shas.most_common(20)
    out["future_team_losses_winner_sha_dist"] = winner_sha_when_team_lost.most_common(20)
    out["future_team_games_vs_each_member"] = dict(team_games_vs_member)

    # ---------- 2. member-side detail: opponent = future TEAM vs future SHA ----------
    per_member = []
    all_gated = []   # (match, member_sha12, side, opp_team, ticks)
    for mem in MEMBERS:
        qm = """
        SELECT m.match_json FROM matches m JOIN replays r ON m.match_id=r.match_id
        WHERE json_extract(m.match_json,'$.home_model_sha256') LIKE ?
           OR json_extract(m.match_json,'$.away_model_sha256') LIKE ?
        """
        rows = con.execute(qm, (mem + "%", mem + "%")).fetchall()
        stat = Counter()
        gated = []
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
            if h.startswith(mem):
                ms, oteam, osha = hs, m.get("away_team_id"), a
            elif a.startswith(mem):
                ms, oteam, osha = (1 - hs), m.get("home_team_id"), h
            else:
                continue
            stat["raw"] += 1
            opp_is_future_team = oteam == FUTURE_TEAM
            opp_is_future_sha = osha.startswith(FUTURE_SHA_PREFIX)
            if opp_is_future_team:
                stat["vs_future_team"] += 1
            if opp_is_future_sha:
                stat["vs_future_sha"] += 1
            if opp_is_future_team and opp_is_future_sha:
                stat["vs_future_team_and_sha"] += 1
            if m.get("status") != "completed":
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
            stat["gated"] += 1
            if opp_is_future_team:
                stat["gated_vs_future_team"] += 1
            if opp_is_future_sha:
                stat["gated_vs_future_sha"] += 1
            gated.append((m, mem, ms, oteam or "?", ticks_of(m)))
            all_gated.append((m, mem, ms, oteam or "?", ticks_of(m)))
        per_member.append({"sha12": mem, **stat})
    out["per_member_future_overlap"] = per_member

    # ---------- 3. opponent-cap: per-member vs pool-level ----------
    def cap_run(items):
        """items: list of (m, team, ticks). Fixed-point shrink to <=30% per team."""
        ordered = sorted(items, key=lambda x: x[0].get("started_at") or "", reverse=True)
        total = sum(t for _, _, t in ordered)
        cur = ordered
        stages = [["initial", len(cur), total]]
        for it in range(1, 12):
            tot = sum(t for _, _, t in cur)
            if tot <= 0:
                break
            cap = MAX_OPP_SHARE * tot
            newp = Counter()
            newk = []
            for m, team, tk in cur:
                if newp[team] + tk <= cap + 1e-9:
                    newk.append((m, team, tk))
                    newp[team] += tk
            nt = sum(t for _, _, t in newk)
            stages.append([f"iter{it}", len(newk), nt])
            if nt >= tot - 1e-9 or nt == 0:
                break
            cur = newk
        per = Counter()
        for _, team, tk in cur:
            per[team] += tk
        ft = max(1, sum(per.values()))
        return cur, stages, [[t, tk, round(tk / ft, 4)] for t, tk in per.most_common(15)]

    per_member_cap = {}
    for mem in MEMBERS:
        items = [x for x in all_gated if x[1] == mem]
        cur, stages, share = cap_run(items)
        per_member_cap[mem] = {
            "gated": len(items),
            "after_cap": len(cur),
            "ticks_after": sum(t for _, _, t in cur),
            "stages": stages,
            "team_share": share,
        }
    out["per_member_opponent_cap"] = per_member_cap

    cur, stages, share = cap_run([(m, t, tk) for m, mem, ms, t, tk in all_gated])
    out["pool_level_opponent_cap"] = {
        "gated_total": len(all_gated),
        "after_cap": len(cur),
        "ticks_after": sum(x[2] for x in cur),
        "stages": stages,
        "team_share": share,
    }

    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    con.close()


if __name__ == "__main__":
    main()
