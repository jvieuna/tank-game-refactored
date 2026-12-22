#!/usr/bin/env python3
"""V11Ln8-3 · 阵营层（side layer）补充检验。

背景：主口径 swap_sides=False → A 恒占 side 0（绿），所以 seed 层只换地图不换阵营。
讲义 P21 的「跨随机条件」轴要求按种子/阵营分层报告。本脚本补阵营层：
对同一批对，在**同样的地图 seed** 下把 A/B 换边再打一遍（swap_sides=True 的
等价实现：a_side = idx % 2，match_seed = seed + idx//2，即每张图打两次、两次换边）。

  - 每个 (a,b) 对跑 20 场：20 张图 × 2 边（A 绿 / A 橙）
  - 记录 wins_a / wins_b / draws + 每场的 side 归属（绿胜/橙胜）
  - 用于回答：环的边方向是否依赖阵营？换阵营后边是否翻转？

口径说明：这是**附加**分层检验，不改动主判据（主口径仍为 swap_sides=False）。
判据沿用同一套 Wilson 支配边判据。

用法：
  python run_side.py --seed 0 --subset ring65 --out .../ring65/side_seed0
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "4")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "train" / "src"))

import torch  # noqa: E402
torch.set_num_threads(4)

from tankgo_rl.evaluation.arena_eval import (  # noqa: E402
    evaluate_policies, run_headless_match, _resolve_policy)
from tankgo_rl.env.arena import TankGoEnv  # noqa: E402
from run_seed import load_subset_models, wilson, sha12, MODELS_DIR, STAGE2_ALL  # noqa: E402

MATCHES = 20
MAX_TICKS = 120


def run_pair_both_sides(a_name, a_path, b_name, b_path, matches, seed, max_ticks):
    """同样的地图集合，每张图打两次并换边。返回聚合记录。"""
    pol_a = _resolve_policy(a_path, seed=seed, device="cpu")
    pol_b = _resolve_policy(b_path, seed=seed + 10007, device="cpu")
    env = TankGoEnv(obs_mode="grid", max_ticks=max_ticks)
    wins_a = wins_b = draws = 0
    a_green = a_orange = 0          # A 赢时 A 所在阵营
    b_green = b_orange = 0
    per_map = []
    for idx in range(matches):
        a_side = idx % 2
        match_seed = int(seed) + (idx // 2)
        res = run_headless_match(pol_a, pol_b, a_side=a_side,
                                 seed=match_seed, max_ticks=max_ticks, env=env)
        w = res["winner"]
        ws = res["winner_side"]
        if w == "a":
            wins_a += 1
            if ws == 0:
                a_green += 1
            else:
                a_orange += 1
        elif w == "b":
            wins_b += 1
            if ws == 0:
                b_green += 1
            else:
                b_orange += 1
        else:
            draws += 1
        per_map.append({"map_seed": match_seed, "a_side": a_side,
                        "winner": w, "winner_side": ws})
    n = wins_a + wins_b + draws
    lo, hi = wilson(wins_a, n)
    return {
        "a": a_name, "b": b_name, "a_sha12": sha12(a_path), "b_sha12": sha12(b_path),
        "wins_a": wins_a, "wins_b": wins_b, "draws": draws, "n": n,
        "wr_a": (wins_a / n) if n else 0.0,
        "wilson_lo": lo, "wilson_hi": hi,
        "a_green_wins": a_green, "a_orange_wins": a_orange,
        "b_green_wins": b_green, "b_orange_wins": b_orange,
        "n_maps": len(per_map) // 2,
        "seed": seed, "max_ticks": max_ticks,
    }, per_map


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--subset", default="ring65")
    ap.add_argument("--out", required=True)
    ap.add_argument("--matches", type=int, default=MATCHES)
    ap.add_argument("--max-ticks", type=int, default=MAX_TICKS)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    all_path = out_dir / "all.jsonl"
    if all_path.exists():
        all_path.unlink()

    models = load_subset_models(args.subset)
    S = set(models)
    pairs = []
    for line in STAGE2_ALL.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if r["a"] in S and r["b"] in S:
            pairs.append((r["a"], r["b"]))

    print(f"[side] subset={args.subset} models={len(models)} pairs={len(pairs)} "
          f"seed={args.seed} 每对 {args.matches} 场（20 图 × 2 边）", flush=True)
    t0 = time.time()
    done = 0
    for a_name, b_name in pairs:
        a_path = MODELS_DIR / f"{a_name}.onnx"
        b_path = MODELS_DIR / f"{b_name}.onnx"
        if not a_path.is_file() or not b_path.is_file():
            print(f"[side] 跳过 {a_name} vs {b_name}", flush=True)
            continue
        try:
            rec, per_map = run_pair_both_sides(a_name, a_path, b_name, b_path,
                                               args.matches, args.seed, args.max_ticks)
        except Exception as e:  # noqa: BLE001
            print(f"[side] 失败 {a_name} vs {b_name}: {type(e).__name__} {e}", flush=True)
            continue
        with (out_dir / f"{a_name}__vs__{b_name}.json".replace("/", "_")).open(
                "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=2)
        with (out_dir / f"{a_name}__vs__{b_name}__permap.json".replace("/", "_")).open(
                "w", encoding="utf-8") as f:
            json.dump(per_map, f, ensure_ascii=False, indent=1)
        with all_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        done += 1
        if done % 50 == 0 or done == len(pairs):
            el = time.time() - t0
            print(f"[side] {done}/{len(pairs)} 用时 {el:.0f}s 均 {el/done:.2f}s/对", flush=True)
    print(f"[side] 完成 {done}/{len(pairs)}，总墙钟 {time.time()-t0:.0f}s -> {all_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
