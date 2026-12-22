#!/usr/bin/env python3
"""保真校验：用 seed=0 重跑子集里的若干对，与 stage2 既有记录逐位比对。

若 seed=0 重跑结果与 stage2/all.jsonl 完全一致 → 说明本脚本的调用口径
（mirrored_bo2=False, swap_sides=False, 20 场, max_ticks=120, side 分配）
与 stage2 一致，唯一变量确实只是 seed。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "4")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "train" / "src"))

import torch  # noqa: E402
torch.set_num_threads(4)

from run_seed import load_stage2_pairs, MODELS_DIR, wilson, sha12  # noqa: E402
from tankgo_rl.evaluation.arena_eval import evaluate_policies  # noqa: E402

STAGE2_ALL = HERE.parents[1] / "work" / "v10ln2_stage2" / "all.jsonl"


def main() -> int:
    n_check = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    top, pairs = load_stage2_pairs()
    stage2 = {}
    for line in STAGE2_ALL.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        stage2[(r["a"], r["b"])] = r

    same = 0
    diff = []
    for a_name, b_name in pairs[:n_check]:
        res = evaluate_policies(
            MODELS_DIR / f"{a_name}.onnx", MODELS_DIR / f"{b_name}.onnx",
            num_matches=20, mirrored_bo2=False, swap_sides=False,
            seed=0, max_ticks=120, device="cpu",
        )
        w = int(res.get("wins_a", 0)); l = int(res.get("wins_b", 0)); d = int(res.get("draws", 0))
        n = w + l + d
        lo, hi = wilson(w, n)
        old = stage2[(a_name, b_name)]
        ok = (w == old["wins_a"] and l == old["wins_b"] and d == old["draws"]
              and n == old["n"] and abs(lo - old["wilson_lo"]) < 1e-12
              and abs(hi - old["wilson_hi"]) < 1e-12)
        same += ok
        print(f"{'MATCH' if ok else 'DIFF '} {a_name} vs {b_name}: "
              f"new {w}/{l}/{d} (n={n}) vs stage2 {old['wins_a']}/{old['wins_b']}/{old['draws']} "
              f"(n={old['n']}) wilson_lo {lo:.6f} vs {old['wilson_lo']:.6f}")
        if not ok:
            diff.append((a_name, b_name))
    print(f"\nRESULT same={same}/{n_check}")
    return 0 if same == n_check else 1


if __name__ == "__main__":
    raise SystemExit(main())
