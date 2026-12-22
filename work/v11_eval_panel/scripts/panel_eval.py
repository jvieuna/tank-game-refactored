#!/usr/bin/env python3
"""V11Ln8-1 评测面板 · 双向评测器（复用 ladder_full.py::run_pair）。

口径（任务书写死，不改）：
  mirrored_bo2=False, swap_sides=False, 每对 20 场, seed=0, max_ticks=120。
  run_pair 直接 import 自本地副本 ladder_full.py（= work/v10ln2_stage2/ladder_full.py 的
  逐字节拷贝），因此 W/D/L + Wilson CI + 权重字段与 stage2 all.jsonl 完全一致。

用法：
  python panel_eval.py --frozen <frozen_set.json> --out <baseline_run/> [--matches 20]

冻结集 15 个模型两两互打 = 105 对。每对写一个 json，累计写 all.jsonl。
若某对已有 json（断点续跑），跳过。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ladder_full import run_pair, sha12  # noqa: E402  (逐字节复用的 stage2 run_pair)

ROOT = HERE.parents[2]


def resolve_local(frozen: dict, name: str) -> Path:
    """frozen_set.json 的 name -> 本机绝对路径。"""
    for m in frozen["frozen_models"]:
        if m["name"] == name:
            for key in ("local_path", "local_copy"):
                p = m.get(key)
                if not p:
                    continue
                # 清单里路径以 "tank-game/" 开头，ROOT 已是 tank-game/
                if p.startswith("tank-game/"):
                    p = p[len("tank-game/"):]
                q = (ROOT / p).resolve()
                if q.is_file():
                    return q
            raise SystemExit(f"模型 {name} 本机路径不存在: {m}")
    raise SystemExit(f"frozen_set.json 无模型 {name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", default=str(HERE.parent / "frozen_set.json"))
    ap.add_argument("--out", default=str(HERE.parent / "baseline_run"))
    ap.add_argument("--matches", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-ticks", type=int, default=120)
    ap.add_argument("--only", default=None, help="debug: 只跑含该子串的对")
    args = ap.parse_args()

    frozen = json.loads(Path(args.frozen).read_text(encoding="utf-8"))
    names = [m["name"] for m in frozen["frozen_models"]]
    assert len(names) == len(set(names)), "冻结集有重名"
    paths = {n: resolve_local(frozen, n) for n in names}
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 冻结集 sha256 自检（对打前）
    for m in frozen["frozen_models"]:
        p = paths[m["name"]]
        h = sha12(p)
        if h != m["sha12"]:
            raise SystemExit(f"SHA12 不符: {m['name']} 期望 {m['sha12']} 实际 {h} ({p})")
    print(f"[panel] 冻结集 {len(names)} 模型 sha256 全核对通过", flush=True)

    pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))]
    if args.only:
        pairs = [p for p in pairs if args.only in p[0] or args.only in p[1]]
    total = len(pairs)
    print(f"[panel] 待跑 {total} 对；口径 mirrored_bo2=False swap_sides=False "
          f"每对 {args.matches} 场 seed={args.seed} max_ticks={args.max_ticks}", flush=True)

    t0 = time.time()
    done = skipped = failed = 0
    for a, b in pairs:
        key = f"{a}__vs__{b}".replace("/", "_")
        if (out_dir / f"{key}.json").is_file():
            skipped += 1
            continue
        try:
            rec = run_pair(a, paths[a], b, paths[b], args.matches,
                           args.seed, args.max_ticks, out_dir)
            done += 1
        except Exception as e:
            failed += 1
            print(f"[panel] 失败 {a} vs {b}: {type(e).__name__} {e}", flush=True)
            continue
        n_done = done + skipped
        if n_done % 10 == 0 or n_done == total:
            el = time.time() - t0
            print(f"[panel] {n_done}/{total} 用时 {el:.0f}s (新跑 {done}/跳过 {skipped}/失败 {failed})",
                  flush=True)
    el = time.time() - t0
    print(f"[panel] 完成 {done} 新跑 / {skipped} 跳过 / {failed} 失败 / {total} 总；墙钟 {el:.1f}s", flush=True)
    # run_meta
    (out_dir / "run_meta.json").write_text(json.dumps({
        "task": "V11Ln8-1",
        "n_models": len(names),
        "n_pairs": total,
        "n_new": done, "n_skipped": skipped, "n_failed": failed,
        "wall_sec": round(el, 2),
        "matches": args.matches, "seed": args.seed, "max_ticks": args.max_ticks,
        "mirrored_bo2": False, "swap_sides": False,
        "run_pair_source": "work/v10ln2_stage2/ladder_full.py::run_pair (byte-identical local copy)",
        "python": sys.executable,
        "torch_version": _torch_version(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def _torch_version():
    try:
        import torch
        return torch.__version__
    except Exception:
        return None


if __name__ == "__main__":
    main()
