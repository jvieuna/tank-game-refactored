#!/usr/bin/env python3
"""Build work/v12_opponent_distill/registry.json from funnel/gate/train/export artifacts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SC = HERE.parent

ALIASES = {
    "e8c466b27e36": {
        "aliases": ["teacher-squad (教师小队)", "teacher_current"],
        "alias_sources": ["work/v11_eval_panel/frozen_set.json:24-35",
                          "reports/2026-12-18-顶尖架构与融合训练调研.md:36"],
    },
    "75d79f980cc2": {
        "aliases": ["未来道具研究所 (assault_v21.onnx / sniper_v21.onnx)", "future_item_v21", "未来道具A"],
        "alias_sources": ["work/v11_eval_panel/frozen_set.json:36-47"],
    },
    "ddcfc0990d7b": {
        "aliases": ["未来道具研究所 (旧 sha)", "future_item_older", "未来道具B"],
        "alias_sources": ["work/v11_eval_panel/frozen_set.json:48-60"],
    },
    "dc75b2d2a362": {
        "aliases": ["打球不如跳舞 (TG-D582)", "team-2dd8cc5230"],
        "alias_sources": ["reports/2026-12-18-顶尖架构与融合训练调研.md:34",
                          "data/sha_overall.json:95-118"],
    },
    "5bb5669fb483": {
        "aliases": ["四天王-篮球 (TG-A03B)", "team-e282e67b60"],
        "alias_sources": ["reports/2026-12-18-顶尖架构与融合训练调研.md:35",
                          "data/sha_overall.json:145-168"],
    },
    "19ce75dc7ad2": {
        "aliases": ["TankFormer / 小黑狐配了所有人 / 练习大肥鱼 (team-149915c383)"],
        "alias_sources": ["reports/V10Ln5-线上克制环.md:54", "data/sha_overall.json:43-68"],
    },
    "ab3f71d94118": {
        "aliases": ["暴打老师 (team-1d8a53b7fd / team-4942ab3872 / team-71393058e7 / team-149915c383)"],
        "alias_sources": ["reports/2026-12-21-ab3f蒸馏L0验真.md:4", "data/sha_overall.json:15-41"],
        "note": "ab3f_distill_bc (sha12=69597231b61e) 是从本源蒸馏出的历史产物，不是本源权重别名；"
                "其规范名登记为 opponent_ab3f71d94118_bc（本卡产物），历史别名见 CONVENTIONS §3c / frozen_set.json:92-104。",
    },
}


def main():
    funnel = json.loads((SC / "funnel_report.json").read_text(encoding="utf-8"))
    gate = json.loads((SC / "meta" / "gate_report.json").read_text(encoding="utf-8"))
    rows = []
    for t in funnel["targets"]:
        sha12 = t["sha12"]
        g = gate["models"][sha12]
        train = json.loads((SC / "runs" / sha12 / "bc_result.json").read_text(encoding="utf-8"))
        exp = json.loads((SC / "meta" / f"export_audit_{sha12}.json").read_text(encoding="utf-8"))
        model_path = SC / "models" / f"opponent_{sha12}_bc.onnx"
        sha256 = hashlib.sha256(model_path.read_bytes()).hexdigest()
        assert sha256 == g["sha256"], f"sha256 mismatch for {sha12}"
        rec = {
            "canonical_name": f"opponent_{sha12}_bc",
            "filename": model_path.name,
            "path": str(model_path),
            "sha256": sha256,
            "source_sha": t["full_shas"][0],
            "source_sha12": sha12,
            "role": t["role"],
            "aliases": ALIASES[sha12]["aliases"],
            "alias_sources": ALIASES[sha12]["alias_sources"],
            "note": ALIASES[sha12].get("note"),
            "funnel": {
                "availability": t["availability"],
                "raw_matches_with_replay": t["raw_matches_with_replay"],
                "replay_matches_with_last_action": t["replay_matches_with_last_action"],
                "samples_with_last_action": t["samples_with_last_action"],
                "time_span": t["time_span"],
                "after_static_gates": t["after_static_gates"],
                "static_rejections": t["static_rejections"],
                "cap_decision": t["cap_decision"],
                "cap_decision_reason": t["cap_decision_reason"],
                "training_set": t["training_set"],
                "after_opponent_cap": t["after_opponent_cap"],
                "selected_matches": t["selected_matches"],
                "selected_samples_est": t["selected_samples_est"],
                "selected_exact_samples": t["selected_exact_samples"],
                "opponent_tick_share": t["opponent_tick_share"],
                "specialist_check": t["specialist_check"],
                "export_illegal_labels": exp["illegal_labels"],
                "export_guard_rate": exp["guard_rate"],
            },
            "training": {
                "seed": 42, "device": "cpu", "epochs_max": 12,
                "split": "match-group 95/5", "lr": 3e-4,
                "n_train": train["n_train"], "n_val": train["n_val"],
                "n_matches": train["n_matches"], "best_epoch": train["best_epoch"],
                "val_acc": train["best_val_acc"], "best_val_loss": train["best_val_loss"],
                "params": train["params"],
            },
            "gate": {"G1": g["G1"], "G2": g["G2"], "all_pass": g["all_pass"]},
            "artifact_role": "sparring_opponent_not_finished_policy",
        }
        rows.append(rec)
    registry = {
        "schema": "V12Ln1-1-opponent-registry-v1",
        "task": "V12Ln1-1",
        "created": "2026-12-22",
        "naming_convention": "CONVENTIONS §3c <role>_<src_sha12>[_<variant>]",
        "gate_standard": "work/distill_ab3f/scripts/gate.py:92 ws<1e-4 and mm==0 (tol=1e-4)",
        "funnel_source": "work/v12_opponent_distill/funnel_report.json",
        "disclaimer": "本表全部产物是陪练对手集，不是成品；val_acc=行为克隆保真度，不代表能打赢原身",
        "n_models": len(rows),
        "models": rows,
    }
    out = SC / "registry.json"
    out.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out} ({len(rows)} models)")
    for r in rows:
        print(f"  {r['canonical_name']} val_acc={r['training']['val_acc']:.4f} "
              f"gate={r['gate']['all_pass']} sha256={r['sha256']}")


if __name__ == "__main__":
    main()
