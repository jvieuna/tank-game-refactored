#!/usr/bin/env python3
"""Funnel for distill-ab3f: raw match_json dump -> filtered match set.

Replicates export_bc_data.py static gates, but the DISTILLED side is pinned to
the ab3f71d94118 side (by sha in match_json), not the generic higher-rated side.

Input : meta/ab3f_matches.jsonl  (one match_json per line, dumped read-only from
        collector.db via JOIN replays)
Output: meta/funnel_report.json + meta/kept_match_ids.json

Every gate's rejection count is reported so the funnel is auditable.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
META = HERE.parent / "meta"

SHA12 = "ab3f71d94118"
SHA_FULL = "ab3f71d94118c42351227d8d6b4e5ebbe1533c06540d42598733fbe6ad3a60bd"
# own teams excluded by export_bc_data.py (714a / 714) -- kept as audit field only
EXCLUDED_TEAM_IDS = frozenset()
MIN_STRONG_RATING = 1400.0
MAX_OPPONENT_SHARE = 0.30
MAX_GUARD_RATE = 0.5
MIN_SHOTS = 1.0


def to_float(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_matches():
    out, bad = [], 0
    for ln in (META / "ab3f_matches.jsonl").read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            m = json.loads(ln)
        except Exception:
            bad += 1
            continue
        if isinstance(m, dict) and m.get("id"):
            out.append(m)
    return out, bad


def ab3f_side(m):
    h = m.get("home_model_sha256") or ""
    a = m.get("away_model_sha256") or ""
    hs = m.get("home_side")
    if hs is None:
        return None
    if h.startswith(SHA12):
        return hs
    if a.startswith(SHA12):
        return 1 - hs
    return None


def side_stats(m, side):
    ms = m.get("match_stats")
    if not isinstance(ms, dict):
        return None
    for s in ms.get("sides") or []:
        if isinstance(s, dict) and s.get("side") == side:
            return s
    return None


def rating_of(m, side):
    hs = m.get("home_side")
    hr, ar = to_float(m.get("home_rating_before")), to_float(m.get("away_rating_before"))
    if hr is None or ar is None or hs is None:
        return None
    return hr if side == hs else ar


def opp_team_id(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    return m.get("home_team_id") if side != hs else m.get("away_team_id")


def opp_sha(m, side):
    hs = m.get("home_side")
    if hs is None:
        return None
    a = m.get("away_model_sha256") or ""
    h = m.get("home_model_sha256") or ""
    return h[:12] if side != hs else a[:12]


def match_ticks(m):
    t = m.get("ticks")
    if t is None:
        ms = m.get("match_stats")
        if isinstance(ms, dict):
            t = ms.get("ticks")
    try:
        return int(t or 0)
    except (TypeError, ValueError):
        return 0


def quality(st):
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


def apply_opponent_cap(matches):
    """Same fixed-point shrink as export_bc_data.apply_opponent_cap, on ticks."""
    if not matches:
        return [], collections.Counter()
    ordered = sorted(matches, key=lambda m: m.get("started_at") or "", reverse=True)
    total = sum(match_ticks(m) for m in ordered)
    kept = []
    per = collections.Counter()
    while total > 0:
        cap = MAX_OPPONENT_SHARE * total
        new_kept, new_per = [], collections.Counter()
        for m in ordered:
            o = opp_team_id(m, ab3f_side(m)) or "?"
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
        per = collections.Counter({opp_team_id(kept[0], ab3f_side(kept[0])) or "?": match_ticks(kept[0])})
    return kept, per


def main():
    matches, bad = load_matches()
    R = {"source": "collector.db mode=ro, sha ab3f71d94118 (live dump this run)",
         "raw_replay_matches": len(matches), "bad_lines": bad,
         "note_snapshot": "availability report 12-21 snapshot was 2147 match / 1781 replay; DB grew to 2201/1835 as of this run"}
    reasons = collections.Counter()
    q1 = []
    for m in matches:
        if m.get("status") != "completed":
            reasons["status"] += 1; continue
        side = ab3f_side(m)
        if side is None:
            reasons["no_ab3f_side"] += 1; continue
        if any(t in EXCLUDED_TEAM_IDS for t in (m.get("home_team_id"), m.get("away_team_id")) if t):
            reasons["own_team"] += 1; continue
        r = rating_of(m, side)
        if r is None or r < MIN_STRONG_RATING:
            reasons["ab3f_rating<1400"] += 1; continue
        ok, why = quality(side_stats(m, side))
        if not ok:
            reasons["quality_" + why] += 1; continue
        q1.append(m)
    R["after_static_gates"] = len(q1)
    R["static_rejections"] = dict(reasons.most_common())

    # sensitivity: literal "match max rating >=1400" instead of ab3f rating
    n_maxrating = sum(1 for m in matches if m.get("status") == "completed" and
                      max(to_float(m.get("home_rating_before")) or 0,
                          to_float(m.get("away_rating_before")) or 0) >= MIN_STRONG_RATING)
    R["sensitivity_match_max_rating_ge1400"] = n_maxrating

    kept, per = apply_opponent_cap(q1)
    R["after_opponent_cap"] = len(kept)
    R["kept_ticks"] = sum(match_ticks(m) for m in kept)
    R["kept_samples_est_2x_ticks"] = 2 * R["kept_ticks"]
    R["opponent_tick_share"] = {
        k: [v, round(v / max(1, sum(per.values())), 4)] for k, v in per.most_common()}
    R["n_opponent_teams"] = len(per)
    R["ab3f_side_dist"] = dict(collections.Counter(ab3f_side(m) for m in kept))
    R["teacher_matches_in_kept"] = sum(1 for m in kept if
        (ab3f_side(m) == 0 and m.get("away_is_teacher")) or
        (ab3f_side(m) == 1 and m.get("home_is_teacher")))

    ids = [m["id"] for m in kept]
    (META / "kept_match_ids.json").write_text(json.dumps(ids, indent=2), encoding="utf-8")
    (META / "funnel_report.json").write_text(json.dumps(R, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
