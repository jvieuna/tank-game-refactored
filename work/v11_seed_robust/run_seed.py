#!/usr/bin/env python3
"""V11Ln8-3 · 跨 seed 稳健性检验（换 seed 重跑 Top20 子集）。

口径与 V10Ln2-stage2 逐字节一致（只改 seed）：
  mirrored_bo2=False, swap_sides=False, 每对 20 场, max_ticks 120
  → 每场一张不同图（match_seed = seed + idx），换 seed = 换整批地图。

不改动 work/v10ln2_stage2/ladder_full.py；本脚本是 work/v11_seed_robust/ 下的新产物。
对子集与 (a, b) 方向直接取自 stage2 的 all.jsonl 记录，确保 side 分配跨 seed 一致，
唯一变化量是 seed。

用法：
  python run_seed.py --seed 1 --out ../v11_seed_robust/seed1
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

# 线程纪律：必须在 numpy/torch import 之前设置
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "4")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # tank-game/
SRC = ROOT / "train" / "src"
sys.path.insert(0, str(SRC))

import torch  # noqa: E402
torch.set_num_threads(4)

from tankgo_rl.evaluation.arena_eval import evaluate_policies  # noqa: E402

STAGE2_ALL = ROOT / "work" / "v10ln2_stage2" / "all.jsonl"
WEIGHTED = ROOT / "work" / "v10ln2_stage2c" / "weighted_analysis.json"
RING_MEMBERS = ROOT / "work" / "v11_seed_robust" / "ring_membership.json"
MODELS_DIR = Path("D:/fs/tmp/ladder_models2")

MATCHES = 20
MAX_TICKS = 120
N_GATE = 20


def wilson(w: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def sha12(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


SUBSETS = ("top20_literal", "top20_faithful", "ring65")


def load_subset_models(subset: str) -> list[str]:
    """子集定义（锁定，不事后调）：
      top20_literal  = weighted_analysis.json 的 ranked_by_weighted_occupancy 前 20
                       （全图加权占据度榜；其中只有 2 个模型在 65 人环内）
      top20_faithful = 环内加权占据度 Top20（weighted_occupancy_in_ring 排序，
                       限定在 65 人环成员内取前 20）
      ring65         = 65 人环成员全体（两两互打 2080 对）
    """
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    if subset == "top20_literal":
        return d["v94_decided"]["ranked_by_weighted_occupancy"][:20]
    if subset == "top20_faithful":
        rm = json.loads(RING_MEMBERS.read_text(encoding="utf-8"))
        ring = set(rm["ring_members"])
        rows = {r["model"]: r for r in d["v94_decided"]["models"]}
        scored = [(rows[m]["weighted_occupancy_in_ring"], m) for m in ring if m in rows]
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [m for _, m in scored[:20]]
    if subset == "ring65":
        rm = json.loads(RING_MEMBERS.read_text(encoding="utf-8"))
        return list(rm["ring_members"])
    raise ValueError(subset)


def load_stage2_pairs() -> tuple[list[str], list[tuple[str, str]]]:
    """返回 (模型列表, [(a,b), ...])，方向与 stage2 记录一致。"""
    top = load_subset_models("top20_literal")
    S = set(top)
    pairs = []
    for line in STAGE2_ALL.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if r["a"] in S and r["b"] in S:
            pairs.append((r["a"], r["b"]))
    assert len(pairs) == len(top) * (len(top) - 1) // 2, (len(pairs), len(top))
    return top, pairs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--subset", default="top20_literal")
    ap.add_argument("--out", required=True)
    ap.add_argument("--matches", type=int, default=MATCHES)
    ap.add_argument("--max-ticks", type=int, default=MAX_TICKS)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    all_path = out_dir / "all.jsonl"
    if all_path.exists():
        all_path.unlink()

    top = load_subset_models(args.subset)
    S = set(top)
    pairs = []
    for line in STAGE2_ALL.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if r["a"] in S and r["b"] in S:
            pairs.append((r["a"], r["b"]))
    print(f"[v11] subset={args.subset} 模型 {len(top)}，对数 {len(pairs)}，seed={args.seed}，"
          f"每对 {args.matches} 场，max_ticks={args.max_ticks}", flush=True)

    t0 = time.time()
    done = 0
    for a_name, b_name in pairs:
        a_path = MODELS_DIR / f"{a_name}.onnx"
        b_path = MODELS_DIR / f"{b_name}.onnx"
        if not a_path.is_file() or not b_path.is_file():
            print(f"[v11] 跳过（模型缺失）{a_name} vs {b_name}", flush=True)
            continue
        t_pair = time.time()
        try:
            res = evaluate_policies(
                a_path, b_path, num_matches=args.matches,
                mirrored_bo2=False, swap_sides=False,
                seed=args.seed, max_ticks=args.max_ticks, device="cpu",
            )
        except Exception as e:  # noqa: BLE001
            print(f"[v11] 失败 {a_name} vs {b_name}: {type(e).__name__} {e}", flush=True)
            continue
        w = int(res.get("wins_a", 0))
        l = int(res.get("wins_b", 0))
        d = int(res.get("draws", 0))
        n = w + l + d
        lo, hi = wilson(w, n)
        rec = {
            "a": a_name, "b": b_name, "a_sha12": sha12(a_path), "b_sha12": sha12(b_path),
            "wins_a": w, "wins_b": l, "draws": d, "n": n,
            "wr_a": (w / n) if n else 0.0,
            "wilson_lo": lo, "wilson_hi": hi,
            "distinct_maps": n,
            "seed": args.seed, "max_ticks": args.max_ticks,
            "wall_sec": round(time.time() - t_pair, 3),
        }
        with (out_dir / f"{a_name}__vs__{b_name}.json".replace("/", "_")).open(
                "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=2)
        with all_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        done += 1
        if done % 10 == 0 or done == len(pairs):
            el = time.time() - t0
            print(f"[v11] {done}/{len(pairs)} 用时 {el:.0f}s 均 {el/done:.2f}s/对 "
                  f"预计剩余 {(len(pairs)-done)*el/done:.0f}s", flush=True)

    print(f"[v11] 完成 {done}/{len(pairs)}，总墙钟 {time.time()-t0:.0f}s -> {all_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
