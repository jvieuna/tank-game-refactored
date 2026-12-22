#!/usr/bin/env python3
"""V10Ln1 step 3a: server-side (read-only) dump of the MIXED candidate distillation pool.

For each candidate sha (list given below, order = Wilson-CI-lower-bound descending
among candidates that passed the availability bar):
  1. pull every match where that sha is one side's model_sha256 (DB mode=ro),
  2. determine the candidate SIDE (home_side mapping, same contract as
     work/distill_ab3f/scripts/funnel.py),
  3. apply the static gates on the CANDIDATE side (rating>=1400, guard_rate<=0.5,
     shots>=1, objective>0),
  4. apply the per-opponent <=30% cap (ticks fixed-point shrink, same algorithm),
  5. subsample matches with seed=42 so that the candidate contributes at most
     CAP_SAMPLES samples (2 * ticks estimate),
  6. emit one JSON line per kept match with everything the local exporter needs,
     plus a global list of match_ids whose replay gz must be pulled.

Nothing is written on the server; output goes to stdout only.
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import sys
from collections import Counter

DB = os.path.expanduser("~/tankgo/collector/collector.db")
CAP_SAMPLES = 60000
TOTAL_SAMPLES = 250000
MAX_OPP_SHARE = 0.30
MIN_STRONG_RATING = 1400.0
MAX_GUARD_RATE = 0.5
MIN_SHOTS = 1.0
SEED = 42

# (sha, sha12) in Wilson-CI-lower-bound descending order (scan_result.json),
# excluding 69597231b61e (= our own ab3f_distill_bc.onnx, self-distillation).
CANDIDATES = [
    ("19ce75dc7ad250ba6848dcfee1a35d92f9fb8815afd8ba101dd0d3201463fbac", "19ce75dc7ad2"),
    ("ab3f71d94118c42351227d8d6b4e5ebbe1533c06540d42598733fbe6ad3a60bd", "ab3f71d94118"),
    ("f29bcc219fcdf1fb22faa61d467f6580ec871180251beac5a1155b24f44357b9", "f29bcc219fcd"),
    ("401c97d5833027510d44e409f181ffabc389ff819a31fd652f81e0a07c7258d6", "401c97d58330"),
    ("8b56c71f0e3650ad66a215fd6c18908c269f40a665af726c5b676404468613b0", "8b56c71f0e36"),
    ("6ca639fb14b154a909c0a9e97d02b24717946d3bbc5eff8beab001b495645f31", "6ca639fb14b1"),
    ("b8604e12032767814adefbc9e645aef884e688c2cf418b2361f72c67eb37ce9d", "b8604e120327"),
    ("9504501a20041b058662650bfefa42a3e6a622d57e00f235741e9c0ebc357087", "9504501a2004"),
    ("775ab60926ad20f865f701a407e4d1fe9f9c0b3b25384e3fde829a64be0bec9f", "775ab60926ad"),
    ("bdf19681be1a869e8a2efe644dbcddf6114bbb7f6c0140e95b8a13f9b15e68d6", "bdf19681be1a"),
    ("eac3207e51ab28cedf7f78f54e7b12f235b2f1ccbb7a2d7818d2f56b2961881d", "eac3207e51ab"),
    ("60a3d4e8cf32cf4dab90892a703f9fd5d34f97cd44a88b29ae51c375eee3e25f", "60a3d4e8cf32"),
    ("8e45f62f344289995e69c74a393a5fdaa40a7d4861bbed73ea3d59130c6de4b4", "8e45f62f3442"),
    ("5aa35c36edb2fb99055aab6eb5e67f3be7690f254d1acd83811e8d7201158a81", "5aa35c36edb2"),
    ("8af553d20f49514360b7a60cc46821639acc43bab278ae59a614e0bc72b46afe", "8af553d20f49"),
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


def candidate_side(m, sha):
    hs = m.get("home_side")
    if hs is None:
        return None
    if (m.get("home_model_sha256") or "") == sha:
        return hs
    if (m.get("away_model_sha256") or "") == sha:
        return 1 - hs
    return None


def rating_of(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    r = to_float(m.get("home_rating_before") if side == hs else m.get("away_rating_before"))
    return r


def opp_team_id(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    return m.get("away_team_id") if side == hs else m.get("home_team_id")


def match_ticks(m):
    t = to_float(m.get("ticks"))
    if t is None:
        ms = m.get("match_stats")
        if isinstance(ms, dict):
            t = to_float(ms.get("ticks"))
    return int(t or 0)


def static_gate(m, side):
    r = rating_of(m, side)
    if r is None or r < MIN_STRONG_RATING:
        return False, "rating<1400"
    st = side_stats(m, side)
    if not isinstance(st, dict):
        return False, "no_stats"
    g = to_float(st.get("guard_rate"))
    if g is None or g > MAX_GUARD_RATE:
        return False, "guard_rate"
    shots = to_float(st.get("shots"))
    if shots is None or shots < MIN_SHOTS:
        return False, "shots"
    bc = to_float(st.get("base_capture")) or 0.0
    koth = to_float(st.get("koth_ticks")) or 0.0
    if not (bc > 0 or koth > 0):
        return False, "no_objective"
    return True, "ok"


def apply_opponent_cap(matches, side_of):
    if not matches:
        return [], Counter()
    ordered = sorted(matches, key=lambda m: m.get("started_at") or "", reverse=True)
    total = sum(match_ticks(m) for m in ordered)
    kept, per = [], Counter()
    while total > 0:
        cap = MAX_OPP_SHARE * total
        new_kept, new_per = [], Counter()
        for m in ordered:
            o = opp_team_id(m, side_of(m)) or "?"
            t = match_ticks(m)
            if new_per[o] + t <= cap + 1e-9:
                new_kept.append(m)
                new_per[o] += t
        new_total = sum(match_ticks(m) for m in new_kept)
        kept, per = new_kept, new_per
        if new_total >= total - 1e-9 or new_total == 0:
            break
        total = new_total
    if not kept and ordered:
        kept = ordered[:1]
        per = Counter({opp_team_id(kept[0], side_of(kept[0])) or "?":
                       match_ticks(kept[0])})
    return kept, per


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rng = random.Random(SEED)
    out_rows = []
    pull_ids = []
    total_samples = 0
    summary = []
    for sha, sha12 in CANDIDATES:
        q = """
        SELECT m.match_json
        FROM matches m JOIN replays r ON m.match_id = r.match_id
        WHERE json_extract(m.match_json,'$.home_model_sha256')=?
           OR json_extract(m.match_json,'$.away_model_sha256')=?
        """
        rows = con.execute(q, (sha, sha)).fetchall()
        rej = Counter()
        gated = []
        seen_mid = set()
        for (mj,) in rows:
            try:
                m = json.loads(mj)
            except Exception:
                rej["bad_json"] += 1
                continue
            mid = m.get("id")
            if mid in seen_mid:
                continue
            seen_mid.add(mid)
            if m.get("status") != "completed":
                rej["status"] += 1
                continue
            side = candidate_side(m, sha)
            if side is None:
                rej["no_candidate_side"] += 1
                continue
            ok, why = static_gate(m, side)
            if not ok:
                rej[why] += 1
                continue
            gated.append(m)
        kept, per = apply_opponent_cap(gated, lambda m: candidate_side(m, sha))
        # subsample to CAP_SAMPLES (2 * ticks estimate), deterministic seed
        kept_sorted = sorted(kept, key=lambda m: m.get("id") or "")
        rng.shuffle(kept_sorted)
        sel, acc = [], 0
        for m in kept_sorted:
            t = match_ticks(m)
            if acc + 2 * t > CAP_SAMPLES and sel:
                continue
            sel.append(m)
            acc += 2 * t
            if acc >= CAP_SAMPLES:
                break
        rows_out = []
        for m in sel:
            side = candidate_side(m, sha)
            hs = m.get("home_side")
            opp = opp_team_id(m, side) or "?"
            osha = (m.get("away_model_sha256") if side == hs else m.get("home_model_sha256")) or ""
            hT = bool(m.get("home_is_teacher")) or m.get("home_team_id") == "teacher-squad"
            aT = bool(m.get("away_is_teacher")) or m.get("away_team_id") == "teacher-squad"
            rows_out.append({
                "match_id": m.get("id"),
                "sha12": sha12,
                "side": int(side),
                "home_side": int(hs),
                "opp_team_id": opp,
                "opp_sha12": osha[:12],
                "teacher_game": bool((aT if side == 0 else hT)),
                "ticks": match_ticks(m),
                "started_at": m.get("started_at"),
            })
            pull_ids.append(m.get("id"))
        out_rows.extend(rows_out)
        total_samples += acc
        summary.append({
            "sha12": sha12, "sha": sha,
            "raw_matches_with_replay": len(rows),
            "after_static_gates": len(gated),
            "static_rejections": dict(rej),
            "after_opponent_cap": len(kept),
            "opponent_tick_share": {k: [v, round(v / max(1, sum(per.values())), 4)]
                                    for k, v in per.most_common()},
            "selected_matches": len(sel),
            "selected_samples_est": acc,
        })
        sys.stderr.write(f"[dump] {sha12} raw={len(rows)} gated={len(gated)} "
                         f"cap={len(kept)} selected={len(sel)} samples~{acc} "
                         f"total~{total_samples}\n")
        sys.stderr.flush()
        if total_samples >= TOTAL_SAMPLES:
            sys.stderr.write("[dump] total sample cap reached, stopping\n")
            break
    json.dump({"summary": summary, "rows": out_rows,
               "pull_match_ids": pull_ids,
               "cap_samples_per_candidate": CAP_SAMPLES,
               "total_samples_cap": TOTAL_SAMPLES,
               "total_samples_est": total_samples},
              sys.stdout, ensure_ascii=False)
    con.close()


if __name__ == "__main__":
    main()
