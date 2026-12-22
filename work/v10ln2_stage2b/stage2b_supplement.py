#!/usr/bin/env python3
"""V10Ln2-stage2b: 补赛 mixed_bc vs 94 个过线模型。

口径与 stage2 逐字节一致 —— 直接 import 原 ladder_full.py 的 run_pair（不改原脚本）：
  mirrored_bo2=False, swap_sides=False, seed 0, max_ticks 120, 每对 20 场

关键处理：mixed_bc.onnx 与 qualified.tsv 里的 tg__bc_best__68af96.onnx **字节相同**
（sha256 = 68af967ebcca...）。为了让 95 人矩阵里 mixed_bc 的边与它的别名
（= stage2 里已有的那一位）逐对一致（同样的 side 分配），本脚本按
qualified.tsv 的原始顺序决定每对的 a/b 方向：
  - 别名之前出现的对手 → (mixed_bc, X)      （别名在 stage2 里是 a）
  - 别名之后出现的对手 → (X, mixed_bc)      （别名在 stage2 里是 b）
  - 别名自己           → (mixed_bc, 别名)   （新增的一对，同权重自打）

--mode green 变体：mixed_bc 恒为 a（恒占 side 0），用于量化 side 分配的影响。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

LADDER_DIR = Path.home() / "tankgo/ladder"
sys.path.insert(0, str(LADDER_DIR))
import ladder_full  # noqa: E402

run_pair = ladder_full.run_pair
load_manifest = ladder_full.load_manifest

MIXED_PATH = Path.home() / "tankgo/v10ln1/models/mixed_bc.onnx"
MIXED_NAME = "mixed_bc"
EXPECTED_SHA12 = "68af967ebcca"


def sha12(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def find_alias(q):
    """找出 qualified.tsv 里与 mixed_bc 字节相同的模型（别名）。"""
    for i, (name, path) in enumerate(q):
        if path.is_file() and sha12(path) == EXPECTED_SHA12:
            return i, name
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qualified", default=str(LADDER_DIR / "qualified.tsv"))
    ap.add_argument("--out", default=str(LADDER_DIR / "out_stage2b"))
    ap.add_argument("--matches", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-ticks", type=int, default=120)
    ap.add_argument("--mode", choices=["matched", "green"], default="matched")
    ap.add_argument("--recheck", default=None,
                    help="determinism check: 'a__vs__b' 用 mixed_bc 重跑 stage2 的一对")
    args = ap.parse_args()

    got = sha12(MIXED_PATH)
    print(f"[stage2b] mixed_bc sha12 = {got} (期望 {EXPECTED_SHA12})", flush=True)
    if got != EXPECTED_SHA12:
        print("[stage2b] ABORT: sha12 不匹配", flush=True)
        return 2

    q = load_manifest(Path(args.qualified))
    alias_idx, alias_name = find_alias(q)
    print(f"[stage2b] 过线模型 {len(q)}；别名（与 mixed_bc 同字节）= "
          f"{alias_name} @ index {alias_idx}", flush=True)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.recheck:
        a, b = args.recheck.split("__vs__")
        by = {n: p for n, p in q}
        alias_path = by.get(alias_name)
        pa = MIXED_PATH if by[a] == alias_path else by[a]
        pb = MIXED_PATH if by[b] == alias_path else by[b]
        rec = run_pair(a, pa, b, pb, args.matches, args.seed, args.max_ticks,
                       out_dir / "recheck")
        old = json.loads((LADDER_DIR / "out_stage2" / f"{a}__vs__{b}.json")
                         .read_text(encoding="utf-8"))
        same = ((rec["wins_a"], rec["wins_b"], rec["draws"]) ==
                (old["wins_a"], old["wins_b"], old["draws"]))
        print(json.dumps({"recheck": args.recheck,
                          "stage2_record": old, "rerun_with_mixed_bc": rec,
                          "identical_WDL": same}, ensure_ascii=False, indent=2))
        return 0 if same else 1

    print(f"[stage2b] 待跑对数 {len(q)}；每对 {args.matches} 场；mode={args.mode}", flush=True)
    t0 = time.time()
    done = 0
    fails = []
    for i, (name, path) in enumerate(q):
        if args.mode == "green":
            # mixed_bc 恒为 a（恒占 side 0）
            a_name, a_path = MIXED_NAME, MIXED_PATH
            b_name, b_path = name, path
        else:
            # matched：把 mixed_bc 插在别名之后（index alias_idx+1），
            # 于是 mixed_bc 在每一对里的 side 分配与 stage2 中别名完全一致：
            #   别名之前的对手 X  → stage2 是 (X, 别名) 别名=b  → 这里 (X, mixed_bc)
            #   别名之后的对手 X  → stage2 是 (别名, X) 别名=a  → 这里 (mixed_bc, X)
            #   别名本身          → stage2 无此对（新增）    → 这里 (mixed_bc, 别名)
            if i < alias_idx:
                a_name, a_path = name, path
                b_name, b_path = MIXED_NAME, MIXED_PATH
            else:
                a_name, a_path = MIXED_NAME, MIXED_PATH
                b_name, b_path = name, path
        try:
            run_pair(a_name, a_path, b_name, b_path,
                     args.matches, args.seed, args.max_ticks, out_dir)
        except Exception as e:
            print(f"[stage2b] 失败 {a_name} vs {b_name}: {type(e).__name__} {e}", flush=True)
            fails.append((a_name, b_name))
            continue
        done += 1
        if done % 10 == 0 or done == len(q):
            el = time.time() - t0
            print(f"[stage2b] {done}/{len(q)} 用时 {el:.0f}s "
                  f"均 {el/max(done,1):.2f}s/对 预计剩余 "
                  f"{(len(q)-done)*el/max(done,1):.0f}s", flush=True)

    print(f"[stage2b] 完成 {done}/{len(q)}，失败 {len(fails)}，"
          f"总墙钟 {time.time()-t0:.0f}s", flush=True)
    if fails:
        print(f"[stage2b] FAILED_PAIRS {fails}", flush=True)
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
