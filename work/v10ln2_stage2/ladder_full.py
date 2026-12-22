#!/usr/bin/env python3
"""V10Ln2 全量本地天梯 —— 通用成对评测器（修正口径）。

修正口径：mirrored_bo2=False, swap_sides=False → 每场一张不同地图（N 张图 = N 个独立样本）。
理由：确定性策略 + 180° 中心对称地图下，换边后局面在旋转下同构 → 走出一模一样的局，
mirrored-bo2 的两条腿是同一局的对称复制（实测 120/120 逐位相同），CI 会系统性偏窄。

用法：
  python3 ladder_full.py --models-dir <目录> --manifest <清单.txt> --stage1
  python3 ladder_full.py --models-dir <目录> --manifest <清单.txt> --stage2 --qualified <过线清单>
"""
from __future__ import annotations

import argparse
import hashlib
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
# 源码副本候选路径（服务器上 dev-coder-x 已传好一份，与本机 HEAD 逐字节一致）
_SRC_CANDIDATES = [
    HERE / "train" / "src",
    Path("/home/s2025213066/tankgo/v10ln2/train/src"),
    Path("/home/s2025213066/tankgo/ladder/train/src"),
]
SRC = next((p for p in _SRC_CANDIDATES if p.is_dir()), None)
if SRC is None:
    raise SystemExit(f"找不到 tankgo_rl 源码，候选: {[str(p) for p in _SRC_CANDIDATES]}")
sys.path.insert(0, str(SRC))
print(f"[ladder] 源码: {SRC}", flush=True)

import numpy as np  # noqa: E402
import torch  # noqa: E402

torch.set_num_threads(4)

from tankgo_rl.evaluation.arena_eval import evaluate_policies  # noqa: E402

ANCHORS = [
    "residual_fusion_ppo",       # 真教师 20%
    "v8_c_distill_u200",         # 真教师 5%
    "ab3f_distill_bc",           # 真教师 48%
    "SOTA",                      # yolo SOTA 真教师 10%
]


def wilson(w: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def sha12(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def load_manifest(path: Path) -> list[tuple[str, Path]]:
    """清单每行: <name>\t<绝对路径>。返回 [(name, path)]。"""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        out.append((parts[0].strip(), Path(parts[1].strip())))
    return out


def run_pair(a_name, a_path, b_name, b_path, matches, seed, max_ticks, out_dir):
    t0 = time.time()
    res = evaluate_policies(
        a_path, b_path, num_matches=matches,
        mirrored_bo2=False, swap_sides=False,
        seed=seed, max_ticks=max_ticks, device="cpu",
    )
    w = int(res.get("wins_a", 0))
    l = int(res.get("wins_b", 0))
    d = int(res.get("draws", 0))
    n = w + l + d
    lo, hi = wilson(w, n)
    # distinct map 计数：从返回值拿不到就按 seed 序列推（修正口径下 n 场 = n 张图）
    rec = {
        "a": a_name, "b": b_name, "a_sha12": sha12(a_path), "b_sha12": sha12(b_path),
        "wins_a": w, "wins_b": l, "draws": d, "n": n,
        "wr_a": (w / n) if n else 0.0,
        "wilson_lo": lo, "wilson_hi": hi,
        "distinct_maps": n,          # 修正口径：一场一图
        "seed": seed, "max_ticks": max_ticks,
        "wall_sec": round(time.time() - t0, 3),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    key = f"{a_name}__vs__{b_name}".replace("/", "_")
    with (out_dir / f"{key}.json").open("w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    with (out_dir / "all.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default=str(HERE / "ladder_out"))
    ap.add_argument("--matches", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-ticks", type=int, default=120)
    ap.add_argument("--stage1", action="store_true", help="每个模型 vs 锚点")
    ap.add_argument("--stage2", action="store_true", help="过线模型两两互打")
    ap.add_argument("--qualified", default=None, help="过线清单文件")
    ap.add_argument("--stage2-matches", type=int, default=50)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    models = load_manifest(Path(args.manifest))
    by_name = {n: p for n, p in models}
    print(f"[ladder] 模型数 {len(models)}；口径 mirrored_bo2=False swap_sides=False（每场一张不同图）", flush=True)

    pairs = []
    if args.stage1:
        anchors = [a for a in ANCHORS if a in by_name]
        missing = [a for a in ANCHORS if a not in by_name]
        if missing:
            print(f"[ladder] 警告：锚点缺失 {missing}", flush=True)
        for name, path in models:
            if name in anchors:
                continue
            for a in anchors:
                pairs.append((name, path, a, by_name[a]))
    elif args.stage2:
        q = load_manifest(Path(args.qualified))
        names = [n for n, _ in q]
        for i in range(len(q)):
            for j in range(i + 1, len(q)):
                pairs.append((q[i][0], q[i][1], q[j][0], q[j][1]))
    else:
        ap.error("给 --stage1 或 --stage2")

    print(f"[ladder] 待跑对数 {len(pairs)}；每对 {args.matches if args.stage1 else args.stage2_matches} 场", flush=True)
    t0 = time.time()
    done = 0
    recs = []
    for a_name, a_path, b_name, b_path in pairs:
        if not a_path.is_file():
            print(f"[ladder] 跳过（文件不存在）{a_path}", flush=True); continue
        if not b_path.is_file():
            print(f"[ladder] 跳过（文件不存在）{b_path}", flush=True); continue
        try:
            rec = run_pair(a_name, a_path, b_name, b_path,
                           args.matches if args.stage1 else args.stage2_matches,
                           args.seed, args.max_ticks, out_dir)
        except Exception as e:
            print(f"[ladder] 失败 {a_name} vs {b_name}: {type(e).__name__} {e}", flush=True)
            continue
        done += 1
        recs.append(rec)
        if done % 20 == 0 or done == len(pairs):
            el = time.time() - t0
            rate = el / max(done, 1)
            print(f"[ladder] {done}/{len(pairs)} 用时 {el:.0f}s 均 {rate:.2f}s/对 "
                  f"预计剩余 {(len(pairs)-done)*rate:.0f}s", flush=True)

    print(f"[ladder] 完成 {done}/{len(pairs)}，总墙钟 {time.time()-t0:.0f}s", flush=True)
    # 汇总
    if args.stage1:
        # 每个模型对锚点的最好成绩
        summary = {}
        for r in recs:
            summary.setdefault(r["a"], []).append(r)
        lines = []
        for m, rs in summary.items():
            best = max(rs, key=lambda x: x["wr_a"])
            lines.append((best["wr_a"], m, best["wilson_lo"], best["wilson_hi"],
                          len(rs), best["b"], best["wins_a"], best["n"]))
        lines.sort(reverse=True)
        with (out_dir / "stage1_summary.md").open("w", encoding="utf-8") as f:
            f.write("# Stage1 排名（每个模型对锚点的最好成绩，修正口径）\n\n")
            f.write("| 模型 | 最好胜率 | Wilson CI | 胜场/场 | 最佳锚点 |\n|---|---|---|---|---|\n")
            for wr, m, lo, hi, na, b, w, n in lines:
                f.write(f"| {m} | {wr:.1%} | [{lo:.3f},{hi:.3f}] | {w}/{n} | {b} |\n")
        print("[ladder] stage1_summary.md 已写", flush=True)


if __name__ == "__main__":
    main()
