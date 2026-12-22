#!/usr/bin/env python3
"""V12Ln1-1 step 1: read-only availability/funnel scan of server collector.db.

Runs on the server via SSH (collector.db opened strictly `file:...?mode=ro`).
NO writes on the server, NO DB modification, NO online account interaction.

For each of the 7 task-book target sha12:
  - resolve full sha(s) from matches.match_json
  - count raw matches with replay (JOIN replays), and matches whose replay gz
    actually contains target-side `last_action` (ground truth for distillation)
  - exact sample count under the export_bc_ab3f.py contract:
    label = frame[t+1] target-side tank last_action in ACTION_V2_TO_ID
  - opponent team/sha distribution, time span
  - static quality gate funnel (same constants as work/distill_ab3f/scripts/funnel.py)
  - per-opponent <=30% cap (ticks fixed-point shrink) + >90% specialist exemption
  - keep_match_ids for the local distillation step

Outputs one compact JSON to stdout (no per-match rows).
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import random
import sqlite3
import sys
import time

DB = os.path.expanduser("~/tankgo/collector/collector.db")
REPLAY_DIR = os.path.expanduser("~/tankgo/collector/replays")

TARGETS = [
    ("教师", "e8c466b27e36"),
    ("未来道具A", "75d79f980cc2"),
    ("未来道具B", "ddcfc0990d7b"),
    ("顶层擂主", "dc75b2d2a362"),
    ("顶层擂主", "5bb5669fb483"),
    ("打老师冠军", "19ce75dc7ad2"),
    ("打老师亚军的蒸馏源", "ab3f71d94118"),
]

# copied verbatim from work/distill_ab3f/scripts/funnel.py
MAX_OPPONENT_SHARE = 0.30
MIN_STRONG_RATING = 1400.0
MAX_GUARD_RATE = 0.5
MIN_SHOTS = 1.0
MIN_MATCHES = 20
SPECIALIST_SHARE = 0.90
SEED = 42
CAP_SAMPLES = 60000
TOTAL_SAMPLES = 250000

ACTION_V2_TO_ID = {
    "up": 0, "down": 1, "left": 2, "right": 3,
    "shoot_assault": 4, "shoot_sniper": 5, "guard": 6,
}


def to_float(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def target_side(m, sha12):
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


def opp_sha12(m, side):
    hs = m.get("home_side")
    if hs is None:
        return ""
    h = (m.get("home_model_sha256") or "")[:12]
    a = (m.get("away_model_sha256") or "")[:12]
    return h if side != hs else a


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


def apply_opponent_cap(matches, side_of):
    """Same fixed-point shrink as work/distill_ab3f/scripts/funnel.py, on ticks."""
    if not matches:
        return [], collections.Counter()
    ordered = sorted(matches, key=lambda m: m.get("started_at") or "", reverse=True)
    total = sum(match_ticks(m) for m in ordered)
    kept, per = [], collections.Counter()
    while total > 0:
        cap = MAX_OPPONENT_SHARE * total
        new_kept, new_per = [], collections.Counter()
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
        per = collections.Counter({opp_team_id(kept[0], side_of(kept[0])) or "?": match_ticks(kept[0])})
    return kept, per


def replay_last_action_stats(path, side):
    """Exact export_bc_ab3f.py label contract; returns (has_last_action, n_samples, n_frames)."""
    if not path or not os.path.isfile(path):
        return False, 0, 0
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rp = json.load(f)
    frames = rp.get("frames") or []
    if len(frames) < 2:
        return False, 0, len(frames)
    n_la, n_samples = 0, 0
    for t in range(len(frames) - 1):
        st, stn = frames[t], frames[t + 1]
        nxt = {tk.get("id"): tk for tk in stn.get("tanks", [])}
        for tk in st.get("tanks", []):
            if int(tk.get("side", -1)) != side:
                continue
            nx = nxt.get(tk.get("id"))
            if nx is None:
                continue
            last = nx.get("last_action")
            if last in ACTION_V2_TO_ID:
                n_la += 1
                n_samples += 1
    return n_la > 0, n_samples, len(frames)


def main():
    t0 = time.time()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rng = random.Random(SEED)
    out = {
        "source": "server ~/tankgo/collector/collector.db mode=ro (live scan this run)",
        "method": "JOIN replays; target-side last_action verified by reading replay gz; "
                  "sample contract identical to work/distill_ab3f/scripts/export_bc_ab3f.py",
        "min_matches_with_last_action": MIN_MATCHES,
        "static_gates": {"min_strong_rating": MIN_STRONG_RATING,
                         "max_guard_rate": MAX_GUARD_RATE, "min_shots": MIN_SHOTS,
                         "objective_required": True},
        "cap": {"max_opponent_share": MAX_OPPONENT_SHARE,
                "specialist_exemption_share": SPECIALIST_SHARE,
                "basis": "ticks, opponent team_id (CONVENTIONS §3b)"},
        "seed": SEED, "cap_samples_per_target": CAP_SAMPLES,
        "total_samples_cap": TOTAL_SAMPLES,
        "targets": [],
    }
    total_samples = 0
    for role, sha12 in TARGETS:
        ts = time.time()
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
        row = {"role": role, "sha12": sha12, "full_shas": fulls,
               "canonical_name": f"opponent_{sha12}_bc"}
        if not fulls:
            row.update({"status": "数据不足", "reason": "sha not found in collector.db"})
            out["targets"].append(row)
            continue

        q = """
        SELECT m.match_id, m.match_json, r.path
        FROM matches m JOIN replays r ON m.match_id = r.match_id
        WHERE json_extract(m.match_json,'$.home_model_sha256') IN (%s)
           OR json_extract(m.match_json,'$.away_model_sha256') IN (%s)
        """ % (",".join("?" * len(fulls)), ",".join("?" * len(fulls)))
        qrows = con.execute(q, tuple(fulls) + tuple(fulls)).fetchall()
        seen_mid = set()
        raw_replay = 0
        bad_json = 0
        no_side = 0
        with_la = []
        opp_teams = collections.Counter()
        opp_shas = collections.Counter()
        la_samples = 0
        frames_total = 0
        starts = []
        for mid, mj, path in qrows:
            try:
                m = json.loads(mj)
            except Exception:
                bad_json += 1
                continue
            if mid in seen_mid:
                continue
            seen_mid.add(mid)
            raw_replay += 1
            side = target_side(m, sha12)
            if side is None:
                no_side += 1
                continue
            ok_la, ns, nf = replay_last_action_stats(path, side)
            if not ok_la:
                continue
            la_samples += ns
            frames_total += nf
            m["_path"] = path
            m["_side"] = side
            m["_samples"] = ns
            with_la.append(m)
            opp_teams[opp_team_id(m, side) or "?"] += 1
            opp_shas[opp_sha12(m, side) or "?"] += 1
            if m.get("started_at"):
                starts.append(m["started_at"])

        starts.sort()
        row.update({
            "raw_matches_with_replay": raw_replay,
            "bad_json": bad_json,
            "no_target_side": no_side,
            "replay_matches_with_last_action": len(with_la),
            "samples_with_last_action": la_samples,
            "frames_total": frames_total,
            "time_span": {"first": starts[0] if starts else None,
                          "last": starts[-1] if starts else None},
            "opponent_team_dist": dict(opp_teams.most_common(12)),
            "opponent_sha_dist": dict(opp_shas.most_common(12)),
            "n_opponent_teams": len(opp_teams),
            "n_opponent_shas": len(opp_shas),
        })
        row["availability"] = "达标" if len(with_la) >= MIN_MATCHES else "数据不足"
        row["availability_note"] = ("n>=20 matches with target-side last_action" if row["availability"] == "达标"
                                    else f"only {len(with_la)} matches with last_action (<20); skip, no padding")
        if row["availability"] != "达标":
            out["targets"].append(row)
            continue

        # static quality gates (same as funnel.py)
        rej = collections.Counter()
        gated = []
        for m in with_la:
            if m.get("status") != "completed":
                rej["status"] += 1; continue
            side = m["_side"]
            r = rating_of(m, side)
            if r is None or r < MIN_STRONG_RATING:
                rej["rating<1400"] += 1; continue
            ok, why = quality(side_stats(m, side))
            if not ok:
                rej["quality_" + why] += 1; continue
            gated.append(m)
        row["after_static_gates"] = len(gated)
        row["static_rejections"] = dict(rej.most_common())

        # specialist check (CONVENTIONS §3b): single opponent >90% by team_id or sha
        n_g = max(1, len(gated))
        tc_g = collections.Counter(opp_team_id(m, m["_side"]) or "?" for m in gated)
        sc_g = collections.Counter(opp_sha12(m, m["_side"]) or "?" for m in gated)
        top_team, top_team_n = tc_g.most_common(1)[0]
        top_sha, top_sha_n = sc_g.most_common(1)[0]
        team_share = top_team_n / n_g
        sha_share = top_sha_n / n_g
        specialist = team_share > SPECIALIST_SHARE or sha_share > SPECIALIST_SHARE
        row["gated_opponent_team_share"] = {
            k: [v, round(v / n_g, 4)] for k, v in tc_g.most_common(8)}
        row["gated_opponent_sha_share"] = {
            k: [v, round(v / n_g, 4)] for k, v in sc_g.most_common(8)}
        row["specialist_check"] = {
            "top_team": top_team, "top_team_share": round(team_share, 4),
            "top_sha": top_sha, "top_sha_share": round(sha_share, 4),
            "is_specialist": bool(specialist)}

        if specialist:
            kept = gated
            per = tc_g
            row["training_set"] = "quality_gated_no_opponent_cap"
            row["cap_decision"] = "豁免（专精>90%）"
            row["cap_decision_reason"] = (
                f"按 team_id 单一对手 {top_team} 占比 {team_share:.4f}"
                + (f"，按 sha 单一对手 {top_sha} 占比 {sha_share:.4f}" if sha_share > SPECIALIST_SHARE else "")
                + f" > {SPECIALIST_SHARE}；按 CONVENTIONS §3b 判为生态位专精，每对手≤30% cap 豁免，不删样本")
        else:
            kept, per = apply_opponent_cap(gated, lambda m: m["_side"])
            row["training_set"] = "quality_gated_with_opponent_cap"
            row["cap_decision"] = "应用≤30% cap"
            row["cap_decision_reason"] = (
                f"按 team_id 最大对手占比 {team_share:.4f}、按 sha 最大对手占比 {sha_share:.4f} "
                f"均≤{SPECIALIST_SHARE}；按 CONVENTIONS §3b 应用每对手≤30% ticks 定点收缩")
        sum_per = sum(per.values()) or 1
        row["after_opponent_cap"] = len(kept)
        row["kept_ticks"] = sum(match_ticks(m) for m in kept)
        row["kept_samples_est_2x_ticks"] = 2 * row["kept_ticks"]
        row["opponent_tick_share"] = {k: [v, round(v / sum_per, 4)] for k, v in per.most_common(12)}

        # deterministic subsample to CAP_SAMPLES (2 * ticks estimate)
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
        row["selected_matches"] = len(sel)
        row["selected_samples_est"] = acc
        row["selected_exact_samples"] = sum(m["_samples"] for m in sel)
        row["selected_max_opponent_team_share"] = round(
            max(collections.Counter(opp_team_id(m, m["_side"]) or "?" for m in sel).values()) / max(1, len(sel)), 4)
        row["pull_match_ids"] = [m["id"] for m in sel]
        row["elapsed_sec"] = round(time.time() - ts, 1)
        total_samples += acc
        sys.stderr.write(f"[avail] {sha12} raw={raw_replay} la={len(with_la)} "
                         f"samples={la_samples} gated={len(gated)} cap={len(kept)} "
                         f"sel={len(sel)} ({acc}) specialist={specialist} {row['elapsed_sec']}s\n")
        sys.stderr.flush()
        out["targets"].append(row)

    con.close()
    out["total_selected_samples_est"] = total_samples
    out["elapsed_sec"] = round(time.time() - t0, 1)
    json.dump(out, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
