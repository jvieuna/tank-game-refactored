#!/usr/bin/env python3
"""V10Ln1 step 3c: build the MIXED BC dataset from the pulled pool replays.

Contract copied verbatim from work/distill_ab3f/scripts/export_bc_ab3f.py
(which itself copies train/export_bc_data.py):
  - obs  = encode_grid_obs_v3(tk, st) at frame t
  - label= frame t+1 tank's last_action -> ACTION_V2_TO_ID
  - mask = legal_action_mask(tk, st, num_actions=7)
  - side==1 -> rotate_action_id_180 / rotate_action_mask_180
  - dead tank -> label 6 (guard)
  - illegal label counted (must be 0)

The candidate side of each match comes from meta/pool_dump.json (server-side
determination), so different candidates can be mixed in one dataset.

Output: data/bc_mixed.npz + meta/export_audit.json
"""
from __future__ import annotations

import collections
import gzip
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent  # tank-game
sys.path.insert(0, str(ROOT / "train" / "src"))

from tankgo_rl.env.observations import encode_grid_obs_v3  # noqa: E402
from tankgo_rl.env.rules import (  # noqa: E402
    ACTION_V2_TO_ID, legal_action_mask, rotate_action_id_180, rotate_action_mask_180)

META = HERE.parent / "meta"
TAR = HERE.parent / "replays" / "pool_replays.tar.gz"


def main():
    pool = json.loads((META / "pool_dump.json").read_text(encoding="utf-8"))
    rows = pool["rows"]
    by_mid = {}
    for r in rows:
        by_mid.setdefault(r["match_id"], []).append(r)

    obs_l, act_l, mask_l = [], [], []
    md = {k: [] for k in ("match_id", "tick", "side", "slot", "tank_class",
                          "opponent_team_id", "opp_sha", "alive", "tank_frames",
                          "source_sha12")}
    illegal = 0
    illegal_ex = []
    dead_relabel = 0
    used = missing = frames_skipped = 0
    per_sha = collections.Counter()
    per_sha_samples = collections.Counter()

    with tarfile.open(TAR, "r:gz") as tf:
        for member in tf:
            if not member.name.endswith(".json.gz"):
                continue
            mid = member.name[:-len(".json.gz")]
            specs = by_mid.get(mid)
            if not specs:
                continue
            f = tf.extractfile(member)
            raw = f.read()
            try:
                rp = json.loads(gzip.decompress(raw).decode("utf-8"))
            except Exception:
                missing += 1
                continue
            frames = rp.get("frames") or []
            if len(frames) < 2:
                frames_skipped += 1
                continue
            used += 1
            for spec in specs:
                ss = int(spec["side"])
                for t in range(len(frames) - 1):
                    st, stn = frames[t], frames[t + 1]
                    tanks = [tk for tk in (st.get("tanks") or [])
                             if int(tk.get("side", -1)) == ss]
                    nxt = {tk.get("id"): tk for tk in (stn.get("tanks") or [])}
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
                                illegal_ex.append((mid, st.get("tick"), tk.get("id"),
                                                   last, label))
                        obs = encode_grid_obs_v3(tk, st)
                        obs_l.append(obs); act_l.append(label); mask_l.append(mask)
                        md["match_id"].append(mid); md["tick"].append(int(st.get("tick", t)))
                        md["side"].append(side); md["slot"].append(int(tk.get("slot", 0)))
                        md["tank_class"].append(str(tk.get("tank_class", "")))
                        md["opponent_team_id"].append(spec["opp_team_id"])
                        md["opp_sha"].append(spec["opp_sha12"])
                        md["alive"].append(bool(tk.get("alive", True)))
                        md["tank_frames"].append(len(st.get("tanks") or []))
                        md["source_sha12"].append(spec["sha12"])
                        per_sha[spec["sha12"]] += 1
                        per_sha_samples[spec["sha12"]] += 1

    obs = np.stack(obs_l).astype(np.float32)
    acts = np.asarray(act_l, dtype=np.int64)
    masks = np.stack(mask_l).astype(bool)
    out = HERE.parent / "data" / "bc_mixed.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out, obs=obs, actions=acts, masks=masks,
        match_id=np.asarray(md["match_id"]),
        tick=np.asarray(md["tick"], dtype=np.int32),
        side=np.asarray(md["side"], dtype=np.int8),
        slot=np.asarray(md["slot"], dtype=np.int8),
        tank_class=np.asarray(md["tank_class"]),
        opponent_team_id=np.asarray(md["opponent_team_id"]),
        opp_sha=np.asarray(md["opp_sha"]),
        alive=np.asarray(md["alive"], dtype=bool),
        source_sha12=np.asarray(md["source_sha12"]))
    names = ["up", "down", "left", "right", "shoot_assault", "shoot_sniper", "guard"]
    cnt = np.bincount(acts, minlength=7)
    uniq = sorted(set(md["match_id"]))
    audit = {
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
        "opp_sha_top": dict(collections.Counter(md["opp_sha"]).most_common(10)),
        "samples_per_source_sha": dict(per_sha_samples.most_common()),
        "matches_per_source_sha": dict(collections.Counter(
            r["sha12"] for r in rows).most_common()),
        "note": "MIXED pool: candidate side per match from pool_dump.json; "
                "contract identical to train/export_bc_data.py",
    }
    (META / "export_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
