#!/usr/bin/env python3
"""V12Ln1-1: export BC datasets for all 7 top-side targets.

Contracts copied VERBATIM from work/distill_ab3f/scripts/export_bc_ab3f.py
(CONVENTIONS §7: never rewrite the rotation / obs functions):
  - obs = encode_grid_obs_v3(tk, st) at frame t
  - label = frame t+1 last_action mapped via ACTION_V2_TO_ID
  - mask = legal_action_mask(tk, st, num_actions=7)
  - side==1 -> rotate_action_id_180 / rotate_action_mask_180
  - dead tank -> label 6 (guard), counted
  - illegal label counted (must be 0 after dead relabel)
"""
from __future__ import annotations

import collections
import gzip
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SC = HERE.parent
ROOT = SC.parents[1]
sys.path.insert(0, str(ROOT / "train" / "src"))

from tankgo_rl.env.observations import encode_grid_obs_v3  # noqa: E402
from tankgo_rl.env.rules import (  # noqa: E402
    ACTION_V2_TO_ID, legal_action_mask, rotate_action_id_180, rotate_action_mask_180)

RP_DIR = SC / "replays" / "files"
DATA_DIR = SC / "data"
AUDIT_DIR = SC / "meta"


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


def opp_team_id(m, side):
    hs = m.get("home_side")
    return m.get("home_team_id") if side != hs else m.get("away_team_id")


def main():
    funnel = json.loads((SC / "funnel_report.json").read_text(encoding="utf-8"))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    all_audits = []
    for t in funnel["targets"]:
        sha12 = t["sha12"]
        ids = t.get("pull_match_ids") or []
        if not ids:
            print(f"[skip] {sha12} {t.get('availability')}", flush=True)
            continue
        obs_l, act_l, mask_l = [], [], []
        md = {k: [] for k in ("match_id", "tick", "side", "slot", "tank_class",
                              "opponent_team_id", "opp_sha", "alive", "tank_frames")}
        illegal = 0
        illegal_ex = []
        dead_relabel = 0
        used = missing = frames_skipped = 0

        for mid in ids:
            p = RP_DIR / f"{mid}.json.gz"
            if not p.exists():
                missing += 1
                continue
            with gzip.open(p, "rt", encoding="utf-8") as f:
                rp = json.load(f)
            m = rp.get("match") or {}
            ss = target_side(m, sha12)
            if ss is None:
                missing += 1
                continue
            hs = m.get("home_side")
            opp = opp_team_id(m, ss) or "?"
            osha = (m.get("away_model_sha256") if ss == hs
                    else m.get("home_model_sha256")) or ""
            osha = osha[:12]
            frames = rp.get("frames") or []
            if len(frames) < 2:
                frames_skipped += 1
                continue
            used += 1
            for ti in range(len(frames) - 1):
                st, stn = frames[ti], frames[ti + 1]
                tanks = [tk for tk in st.get("tanks", []) if int(tk.get("side", -1)) == ss]
                nxt = {tk.get("id"): tk for tk in stn.get("tanks", [])}
                for tk in tanks:
                    nx = nxt.get(tk.get("id"))
                    if nx is None:
                        continue
                    last = nx.get("last_action")
                    if last not in ACTION_V2_TO_ID:
                        continue
                    label = int(ACTION_V2_TO_ID[last])
                    mask = legal_action_mask(tk, st, num_actions=7).astype(bool)
                    side = int(tk.get("side", 0))
                    if side == 1:
                        label = rotate_action_id_180(label)
                        mask = rotate_action_mask_180(mask)
                    if not bool(tk.get("alive", True)):
                        dead_relabel += 1
                        label = 6
                    if not bool(mask[label]):
                        illegal += 1
                        if len(illegal_ex) < 5:
                            illegal_ex.append((mid, st.get("tick"), tk.get("id"), last, label))
                    obs = encode_grid_obs_v3(tk, st)
                    obs_l.append(obs); act_l.append(label); mask_l.append(mask)
                    md["match_id"].append(mid); md["tick"].append(int(st.get("tick", ti)))
                    md["side"].append(side); md["slot"].append(int(tk.get("slot", 0)))
                    md["tank_class"].append(str(tk.get("tank_class", "")))
                    md["opponent_team_id"].append(opp); md["opp_sha"].append(osha)
                    md["alive"].append(bool(tk.get("alive", True)))
                    md["tank_frames"].append(len(st.get("tanks", [])))

        obs = np.stack(obs_l).astype(np.float32)
        acts = np.asarray(act_l, dtype=np.int64)
        masks = np.stack(mask_l).astype(bool)
        out = DATA_DIR / f"bc_{sha12}.npz"
        np.savez_compressed(out, obs=obs, actions=acts, masks=masks,
                            match_id=np.asarray(md["match_id"]),
                            tick=np.asarray(md["tick"], dtype=np.int32),
                            side=np.asarray(md["side"], dtype=np.int8),
                            slot=np.asarray(md["slot"], dtype=np.int8),
                            tank_class=np.asarray(md["tank_class"]),
                            opponent_team_id=np.asarray(md["opponent_team_id"]),
                            opp_sha=np.asarray(md["opp_sha"]),
                            alive=np.asarray(md["alive"], dtype=bool))
        names = ["up", "down", "left", "right", "shoot_assault", "shoot_sniper", "guard"]
        cnt = np.bincount(acts, minlength=7)
        uniq = sorted(set(md["match_id"]))
        audit = {
            "sha12": sha12, "canonical_name": f"opponent_{sha12}_bc",
            "out": str(out), "obs_shape": list(obs.shape),
            "matches_used": used, "unique_match_ids": len(uniq),
            "missing": missing, "frames_skipped": frames_skipped,
            "n_samples": int(len(acts)), "illegal_labels": illegal,
            "illegal_rate": illegal / max(1, len(acts)),
            "dead_relabeled_to_guard": dead_relabel, "illegal_examples": illegal_ex,
            "action_dist": {names[i]: [int(cnt[i]), round(float(cnt[i]) / max(1, len(acts)), 4)]
                            for i in range(7)},
            "guard_rate": round(float(cnt[6]) / max(1, len(acts)), 4),
            "side_dist": dict(collections.Counter(md["side"])),
            "n_opponents": len(set(md["opponent_team_id"])),
            "opp_sha_top": dict(collections.Counter(md["opp_sha"]).most_common(8)),
            "training_set": t["training_set"], "cap_decision": t["cap_decision"],
            "cap_decision_reason": t["cap_decision_reason"],
            "note": f"{sha12} side last_action, contracts identical to train/export_bc_data.py / work/distill_ab3f/scripts/export_bc_ab3f.py",
        }
        (AUDIT_DIR / f"export_audit_{sha12}.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        all_audits.append(audit)
        print(f"[export] {sha12} matches={used} samples={len(acts)} illegal={illegal} "
              f"guard={audit['guard_rate']} -> {out.name}", flush=True)
    (AUDIT_DIR / "export_audits.json").write_text(
        json.dumps(all_audits, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
