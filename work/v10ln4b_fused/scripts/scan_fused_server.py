#!/usr/bin/env python3
"""V10Ln4-B融 step 1: read-only scan of collector.db for the top-4 future-item
nemesis models (B融 path: MULTIPLE models, ALL their matches).

Reads collector.db strictly `file:...?mode=ro`. For each of the 4 members
(pre-registered order, task-book-locked):

  * find EVERY match where the member sha is on either side
    (home_model_sha256 / away_model_sha256)
  * record the member's SIDE (via home_side mapping) so we can later take
    THAT side's last_action
  * apply the static gates on the MEMBER side:
        status == completed
        member-side rating_before >= 1400
        member-side guard_rate <= 0.5
        member-side shots >= 1
        member-side objective > 0 (base_capture > 0 or koth_ticks > 0)
  * apply the per-opponent <= 30% cap (ticks fixed-point shrink, same algorithm
    as train/export_bc_data.apply_opponent_cap)
  * subsample to CAP_SAMPLES per member (seed=42) so 969e (4,706 matches)
    cannot drown out the other three

NO WINNER FILTER -- that is the deliberate difference vs the A path.

Also records, for every match, whether the OPPONENT side is the future-item
model (sha12 75d79f980cc2) so the report can state the "win-future-item match
share" of the mixed pool.

Outputs (to stdout as one JSON):
  meta/fused_scan.json
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import sys
from collections import Counter

DB = os.path.expanduser("~/tankgo/collector/collector.db")
REPLAY_DIR = os.path.expanduser("~/tankgo/collector/replays")
HERE = os.path.dirname(os.path.abspath(__file__))
META = os.path.join(os.path.dirname(HERE), "meta")

CAP_SAMPLES = 60000
TOTAL_SAMPLES = 250000
MAX_OPP_SHARE = 0.30
MIN_STRONG_RATING = 1400.0
MAX_GUARD_RATE = 0.5
MIN_SHOTS = 1.0
SEED = 42

FUTURE_SHA12 = "75d79f980cc2"

# Pre-registered top-4 members, in task-book order (win-future-item count desc).
MEMBERS = [
    "969e53215969",
    "19ce75dc7ad2",
    "ab3f71d94118",
    "f29bcc219fcd",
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


def member_side(m, sha12):
    """Which side (0/1) is the member on? Uses home_model_sha256/away_model_sha256
    + the home_side mapping, exactly like work/distill_ab3f/scripts/funnel.py."""
    h = m.get("home_model_sha256") or ""
    a = m.get("away_model_sha256") or ""
    hs = m.get("home_side")
    if hs is None:
        return None
    if h.startswith(sha12):
        return hs
    if a.startswith(sha12):
        return 1 - hs
    return None


def rating_of(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    return to_float(m.get("home_rating_before") if side == hs else m.get("away_rating_before"))


def opp_team_id(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    return m.get("home_team_id") if side != hs else m.get("away_team_id")


def opp_sha12(m, side):
    hs = m.get("home_side")
    if hs is None:
        return ""
    h = (m.get("home_model_sha256") or "")[:12]
    a = (m.get("away_model_sha256") or "")[:12]
    return h if side != hs else a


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
    """ticks fixed-point shrink, <=30% per opponent team (same algorithm as
    work/distill_ab3f/scripts/funnel.py)."""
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
        per = Counter({opp_team_id(kept[0], side_of(kept[0])) or "?": match_ticks(kept[0])})
    return kept, per


def main():
    os.makedirs(META, exist_ok=True)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rng = random.Random(SEED)

    summary = []
    rows_out = []
    pull_ids = []
    total_samples = 0
    total_future_matches = 0

    for sha12 in MEMBERS:
        # resolve full sha(s) first -- a sha12 prefix may match several
        q_full = """
        SELECT DISTINCT json_extract(m.match_json,'$.home_model_sha256'),
                          json_extract(m.match_json,'$.away_model_sha256')
        FROM matches m
        WHERE json_extract(m.match_json,'$.home_model_sha256') LIKE ?
           OR json_extract(m.match_json,'$.away_model_sha256') LIKE ?
        """
        fulls = set()
        for h, a in con.execute(q_full, (sha12 + "%", sha12 + "%")):
            for s in (h, a):
                if s and s.startswith(sha12):
                    fulls.add(s)
        fulls = sorted(fulls)
        if not fulls:
            summary.append({"sha12": sha12, "full_shas": [], "error": "sha not found"})
            continue

        q = """
        SELECT m.match_json
        FROM matches m JOIN replays r ON m.match_id = r.match_id
        WHERE json_extract(m.match_json,'$.home_model_sha256') IN (%s)
           OR json_extract(m.match_json,'$.away_model_sha256') IN (%s)
        """ % (",".join("?" * len(fulls)), ",".join("?" * len(fulls)))
        qrows = con.execute(q, tuple(fulls) + tuple(fulls)).fetchall()

        rej = Counter()
        gated = []
        seen_mid = set()
        raw_n = 0
        raw_future = 0
        for (mj,) in qrows:
            try:
                m = json.loads(mj)
            except Exception:
                rej["bad_json"] += 1
                continue
            mid = m.get("id")
            if mid in seen_mid:
                continue
            seen_mid.add(mid)
            raw_n += 1
            side = member_side(m, sha12)
            if side is None:
                rej["no_member_side"] += 1
                continue
            if opp_sha12(m, side) == FUTURE_SHA12:
                raw_future += 1
            if m.get("status") != "completed":
                rej["status"] += 1
                continue
            ok, why = static_gate(m, side)
            if not ok:
                rej[why] += 1
                continue
            gated.append(m)

        kept, per = apply_opponent_cap(gated, lambda m: member_side(m, sha12))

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

        member_future_matches = 0
        for m in sel:
            side = member_side(m, sha12)
            hs = m.get("home_side")
            osha = opp_sha12(m, side)
            is_future = osha == FUTURE_SHA12
            if is_future:
                member_future_matches += 1
            rows_out.append({
                "match_id": m.get("id"),
                "sha12": sha12,
                "side": int(side),
                "home_side": int(hs),
                "opp_team_id": opp_team_id(m, side) or "?",
                "opp_sha12": osha,
                "vs_future": bool(is_future),
                "teacher_game": bool(
                    (m.get("away_is_teacher") or m.get("away_team_id") == "teacher-squad")
                    if side == 0 else
                    (m.get("home_is_teacher") or m.get("home_team_id") == "teacher-squad")),
                "ticks": match_ticks(m),
                "started_at": m.get("started_at"),
            })
            pull_ids.append(m.get("id"))

        total_samples += acc
        total_future_matches += member_future_matches
        summary.append({
            "sha12": sha12,
            "full_shas": fulls,
            "raw_matches_with_replay": raw_n,
            "raw_matches_vs_future": raw_future,
            "after_static_gates": len(gated),
            "static_rejections": dict(rej.most_common()),
            "after_opponent_cap": len(kept),
            "n_opponent_teams": len(per),
            "opponent_tick_share": {k: [v, round(v / max(1, sum(per.values())), 4)]
                                    for k, v in per.most_common(12)},
            "selected_matches": len(sel),
            "selected_samples_est": acc,
            "selected_matches_vs_future": member_future_matches,
        })
        sys.stderr.write(
            f"[fused-scan] {sha12} raw={raw_n} gated={len(gated)} cap={len(kept)} "
            f"sel={len(sel)} samples~{acc} future_sel={member_future_matches} "
            f"total~{total_samples}\n")
        sys.stderr.flush()
        if total_samples >= TOTAL_SAMPLES:
            sys.stderr.write("[fused-scan] total sample cap reached, stopping\n")
            break

    out = {
        "source": "collector.db mode=ro (live scan this run)",
        "members": MEMBERS,
        "future_sha12": FUTURE_SHA12,
        "cap_samples_per_member": CAP_SAMPLES,
        "total_samples_cap": TOTAL_SAMPLES,
        "min_strong_rating": MIN_STRONG_RATING,
        "max_guard_rate": MAX_GUARD_RATE,
        "min_shots": MIN_SHOTS,
        "max_opponent_share": MAX_OPP_SHARE,
        "seed": SEED,
        "winner_filter": False,
        "summary": summary,
        "total_samples_est": total_samples,
        "total_selected_matches": len(rows_out),
        "total_selected_matches_vs_future": total_future_matches,
        "rows": rows_out,
        "pull_match_ids": pull_ids,
    }
    with open(os.path.join(META, "fused_scan.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    # also emit a compact report without the rows (for stdout / quick read)
    compact = {k: v for k, v in out.items() if k not in ("rows", "pull_match_ids")}
    json.dump(compact, sys.stdout, ensure_ascii=False, indent=1)
    con.close()


if __name__ == "__main__":
    main()
