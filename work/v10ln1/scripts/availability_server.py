#!/usr/bin/env python3
"""V10Ln1 step 2: replay/last_action availability check per candidate sha (read-only).

Runs ON the collector server via ssh stdin. DB mode=ro; replay files only read.
For each candidate sha:
  - all matches where that sha is either side's model_sha256
  - read its replay gz and count candidate-side ticks whose next-frame tank
    record has a valid `last_action` (exact export_bc_ab3f.py sample notion)
  - static gates replicated from export_bc_ab3f/funnel: candidate rating>=1400,
    guard_rate<=0.5, shots>=1, objective(base_capture>0 or koth_ticks>0)
  - accounts / opponents / time span / teacher overlap
"""
from __future__ import annotations

import gzip
import json
import os
import sqlite3
import sys
from collections import Counter

DB = os.path.expanduser("~/tankgo/collector/collector.db")
REPLAY_DIR = os.path.expanduser("~/tankgo/collector/replays")
VALID = {"up", "down", "left", "right", "shoot_assault", "shoot_sniper", "guard"}

CAND_SHAS = [
    "19ce75dc7ad250ba6848dcfee1a35d92f9fb8815afd8ba101dd0d3201463fbac",
    "ab3f71d94118c42351227d8d6b4e5ebbe1533c06540d42598733fbe6ad3a60bd",
    "f29bcc219fcdf1fb22faa61d467f6580ec871180251beac5a1155b24f44357b9",
    "401c97d5833027510d44e409f181ffabc389ff819a31fd652f81e0a07c7258d6",
    "8b56c71f0e3650ad66a215fd6c18908c269f40a665af726c5b676404468613b0",
    "6ca639fb14b154a909c0a9e97d02b24717946d3bbc5eff8beab001b495645f31",
    "b8604e12032767814adefbc9e645aef884e688c2cf418b2361f72c67eb37ce9d",
    "69597231b61e5db4c2c6d0cfdf9dda35f869fd7805e4615e0257657f0bb7e383",
    "9504501a20041b058662650bfefa42a3e6a622d57e00f235741e9c0ebc357087",
    "775ab60926ad20f865f701a407e4d1fe9f9c0b3b25384e3fde829a64be0bec9f",
    "28d45fc53fa8f36f2907efbbaa28adf98133b3c66e5b0680b705d02843c82248",
    "bdf19681be1a869e8a2efe644dbcddf6114bbb7f6c0140e95b8a13f9b15e68d6",
    "eac3207e51ab28cedf7f78f54e7b12f235b2f1ccbb7a2d7818d2f56b2961881d",
    "deb55135f3501fcf8e7dad6d7c2fb118aeb095ad86cf9cedb5bbc71ec853b293",
    "60a3d4e8cf32cf4dab90892a703f9fd5d34f97cd44a88b29ae51c375eee3e25f",
    "4bed598dca8a845f953f47d610bd9a448727327567179db4382ffe4704719a9c",
    "8e45f62f344289995e69c74a393a5fdaa40a7d4861bbed73ea3d59130c6de4b4",
    "5aa35c36edb2fb99055aab6eb5e67f3be7690f254d1acd83811e8d7201158a81",
    "8af553d20f49514360b7a60cc46821639acc43bab278ae59a614e0bc72b46afe",
    "ec36f1b902ffb9ae55c03712540cc3b73812d5c3e457af64d2a8825d00827c33",
]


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


def static_gate(m, side):
    hs = m.get("home_side")
    if hs is None:
        return False, "no_home_side"
    r = None
    try:
        r = float(m.get("home_rating_before") if side == hs else m.get("away_rating_before"))
    except (TypeError, ValueError):
        r = None
    if r is None or r < 1400.0:
        return False, "rating<1400"
    st = side_stats(m, side)
    if not isinstance(st, dict):
        return False, "no_stats"
    g = to_float(st.get("guard_rate"))
    if g is None or g > 0.5:
        return False, "guard_rate"
    shots = to_float(st.get("shots"))
    if shots is None or shots < 1:
        return False, "shots"
    bc = to_float(st.get("base_capture")) or 0.0
    koth = to_float(st.get("koth_ticks")) or 0.0
    if not (bc > 0 or koth > 0):
        return False, "no_objective"
    return True, "ok"


def inspect_replay(path, side):
    """Return (ok, n_ticks, n_samples, has_last_action)."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            rp = json.load(f)
    except Exception:
        return False, 0, 0, False
    frames = rp.get("frames") or []
    if len(frames) < 2:
        return True, 0, 0, False
    ticks = 0
    samples = 0
    for t in range(len(frames) - 1):
        st = frames[t]
        stn = frames[t + 1]
        tanks = [tk for tk in (st.get("tanks") or []) if int(tk.get("side", -1)) == side]
        if not tanks:
            continue
        nxt = {tk.get("id"): tk for tk in (stn.get("tanks") or [])}
        ticks += 1
        for tk in tanks:
            nx = nxt.get(tk.get("id"))
            if nx is None:
                continue
            if nx.get("last_action") in VALID:
                samples += 1
    return True, ticks, samples, samples > 0


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    result = []
    for idx, sha in enumerate(CAND_SHAS):
        q = """
        SELECT m.match_json, (r.match_id IS NOT NULL), r.path
        FROM matches m LEFT JOIN replays r ON m.match_id = r.match_id
        WHERE json_extract(m.match_json,'$.home_model_sha256')=?
           OR json_extract(m.match_json,'$.away_model_sha256')=?
        """
        rows = con.execute(q, (sha, sha)).fetchall()
        agg = {
            "sha": sha, "sha12": sha[:12],
            "matches_all": len(rows),
            "matches_with_replay_row": sum(1 for _, hr, _ in rows if hr),
            "replay_files_found": 0, "replays_with_last_action": 0,
            "samples_total": 0, "ticks_candidate_total": 0,
            "gated_matches": 0, "gated_replays_with_la": 0, "gated_samples": 0,
            "gate_reject": Counter(),
            "accounts": set(), "opponents": set(), "opp_shas": set(),
            "teacher_matches": 0, "teacher_samples": 0,
            "tmin": None, "tmax": None,
            "side_dist": Counter(),
        }
        for mj, has_rep, rpath in rows:
            try:
                m = json.loads(mj)
            except Exception:
                continue
            hsha = m.get("home_model_sha256") or ""
            asha = m.get("away_model_sha256") or ""
            sides = []
            if hsha == sha:
                sides.append(0)
            if asha == sha:
                sides.append(1)
            started = m.get("started_at")
            for side in sides:
                team = m.get("home_team_id") if side == 0 else m.get("away_team_id")
                oteam = m.get("away_team_id") if side == 0 else m.get("home_team_id")
                osha = (asha if side == 0 else hsha)[:12]
                hT = bool(m.get("home_is_teacher")) or m.get("home_team_id") == "teacher-squad"
                aT = bool(m.get("away_is_teacher")) or m.get("away_team_id") == "teacher-squad"
                is_teacher_game = (aT if side == 0 else hT)
                if team:
                    agg["accounts"].add(team)
                if oteam:
                    agg["opponents"].add(oteam)
                if osha:
                    agg["opp_shas"].add(osha)
                if started:
                    if agg["tmin"] is None or started < agg["tmin"]:
                        agg["tmin"] = started
                    if agg["tmax"] is None or started > agg["tmax"]:
                        agg["tmax"] = started
                agg["side_dist"][side] += 1
                gok, why = static_gate(m, side)
                if gok:
                    agg["gated_matches"] += 1
                else:
                    agg["gate_reject"][why] += 1
                mid = m.get("id")
                path = os.path.join(REPLAY_DIR, f"{mid}.json.gz")
                if not os.path.isfile(path) and rpath:
                    path = rpath
                if not os.path.isfile(path):
                    continue
                ok, ticks, samples, has_la = inspect_replay(path, side)
                if not ok:
                    continue
                agg["replay_files_found"] += 1
                agg["ticks_candidate_total"] += ticks
                agg["samples_total"] += samples
                if has_la:
                    agg["replays_with_last_action"] += 1
                    if gok:
                        agg["gated_replays_with_la"] += 1
                if is_teacher_game:
                    agg["teacher_matches"] += 1
                    agg["teacher_samples"] += samples
                if gok:
                    agg["gated_samples"] += samples
        out = dict(agg)
        out["accounts"] = len(agg["accounts"])
        out["opponents"] = len(agg["opponents"])
        out["opp_shas"] = len(agg["opp_shas"])
        out["gate_reject"] = dict(agg["gate_reject"])
        out["side_dist"] = dict(agg["side_dist"])
        # 2 tanks per tick roughly; samples already counts both tanks
        result.append(out)
        sys.stderr.write(
            f"[{idx+1}/{len(CAND_SHAS)}] {sha[:12]} matches={agg['matches_all']} "
            f"la_replays={agg['replays_with_last_action']} samples={agg['samples_total']} "
            f"gated={agg['gated_matches']} gated_samples={agg['gated_samples']}\n")
        sys.stderr.flush()
    # summary ordering same as CAND_SHAS (already Wilson-lo order from scan)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    con.close()


if __name__ == "__main__":
    main()
