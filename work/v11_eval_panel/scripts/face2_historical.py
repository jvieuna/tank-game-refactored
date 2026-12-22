#!/usr/bin/env python3
"""V11Ln8-1 面②历史版本：当前模型 vs MODELS.md/DEVLOG 历史快照，20 场/对。

口径与基线完全相同（run_pair, mirrored_bo2=False, swap_sides=False, seed=0, max_ticks=120）。
报告每个当前模型对历史快照的最低胜率（n + Wilson CI 一并给出）。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parents[1]
sys.path.insert(0, str(HERE))
from ladder_full import run_pair, sha12  # noqa: E402

FROZEN = json.loads((WORK / "frozen_set.json").read_text(encoding="utf-8"))
OUT = WORK / "historical_run"
OUT.mkdir(parents=True, exist_ok=True)

CURRENT = ["mixed_bc", "ab3f_distill_bc", "v8_c_distill_u200"]


def resolve(name: str) -> Path:
    for m in FROZEN["frozen_models"]:
        if m["name"] == name:
            for key in ("local_path", "local_copy"):
                p = m.get(key)
                if p:
                    p = p[len("tank-game/"):] if p.startswith("tank-game/") else p
                    q = (ROOT / p).resolve()
                    if q.is_file():
                        return q
    for h in FROZEN["historical_snapshots_for_face2"]:
        if h["name"] == name:
            p = h["local_path"]
            p = p[len("tank-game/"):] if p.startswith("tank-game/") else p
            return (ROOT / p).resolve()
    raise SystemExit(f"no path for {name}")


def main():
    snap = [h for h in FROZEN["historical_snapshots_for_face2"]
            if h["name"] != "teacher_crit_faithful"]  # 教师代理不是历史版本，单列
    t0 = time.time()
    pairs = [(c, s["name"]) for c in CURRENT for s in snap]
    print(f"[face2] 待跑 {len(pairs)} 对（{len(CURRENT)} 当前模型 × {len(snap)} 历史快照）", flush=True)
    for c, s in pairs:
        cp, sp = resolve(c), resolve(s)
        key = f"{c}__vs__{s}".replace("/", "_")
        if (OUT / f"{key}.json").is_file():
            continue
        run_pair(c, cp, s, sp, 20, 0, 120, OUT)
    el = time.time() - t0
    recs = [json.loads(l) for l in (OUT / "all.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    # 汇总：每个当前模型对历史快照的最低胜率
    report = {}
    for c in CURRENT:
        rs = [r for r in recs if r["a"] == c]
        rs.sort(key=lambda r: (r["wr_a"], r["b"]))
        report[c] = {
            "n_snapshots": len(rs),
            "min_wr": rs[0]["wr_a"] if rs else None,
            "min_wilson_lo": rs[0]["wilson_lo"] if rs else None,
            "min_wilson_hi": rs[0]["wilson_hi"] if rs else None,
            "min_against": rs[0]["b"] if rs else None,
            "all": [{"b": r["b"], "w": r["wins_a"], "d": r["draws"], "l": r["wins_b"],
                     "n": r["n"], "wr": r["wr_a"], "lo": r["wilson_lo"], "hi": r["wilson_hi"],
                     "b_sha12": r["b_sha12"]} for r in rs],
        }
    (OUT / "face2_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "run_meta.json").write_text(json.dumps({
        "n_pairs": len(pairs), "wall_sec": round(el, 2),
        "口径": "mirrored_bo2=False swap_sides=False 20场 seed=0 max_ticks=120",
        "run_pair_source": "work/v10ln2_stage2/ladder_full.py::run_pair",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    for c, v in report.items():
        print(f"[face2] {c}: 最低胜率 {v['min_wr']:.1%} vs {v['min_against']} "
              f"CI[{v['min_wilson_lo']:.3f},{v['min_wilson_hi']:.3f}] "
              f"({v['all'][0]['w']}/{v['all'][0]['d']}/{v['all'][0]['l']}, n={v['all'][0]['n']})"
              if v["all"] else f"[face2] {c}: no rows")
    print(f"[face2] 完成，墙钟 {el:.1f}s")


if __name__ == "__main__":
    main()
