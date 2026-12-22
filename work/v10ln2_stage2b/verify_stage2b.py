#!/usr/bin/env python3
"""V10Ln2-stage2b 专项核对：

1) 别名一致性（硬核对）：
   mixed_bc 与 stage2 里的 tg__bc_best__68af96 字节相同；补赛按 matched 口径
   复刻了别名在 stage2 的 side 分配，因此 mixed_bc vs X 的 W/D/L 应与
   stage2 中 别名 vs X 的 W/D/L **逐对完全一致**（93 个共享对手）。
   逐对列出，不一致即报错。

2) side 分配敏感性：
   matched（复刻别名 side）vs green（mixed_bc 恒为 a / side 0）两套结果的差异，
   量化 side 分配对结论的影响。

3) mixed_bc vs ab3f_distill_bc 直接对局数字（带 n 与 Wilson CI）。
"""
from __future__ import annotations

import json
import math
import pathlib

LADDER = pathlib.Path.home() / "tankgo/ladder"
S2 = LADDER / "out_stage2" / "all.jsonl"
S2B = LADDER / "out_stage2b" / "all.jsonl"
S2BG = LADDER / "out_stage2b_green" / "all.jsonl"

MIXED = "mixed_bc"
ALIAS = "tg__bc_best__68af96"
OTHER = "ab3f_distill_bc"


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def wilson(w, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = w / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def norm(rec, who):
    """返回 (对手, 我方胜, 我方负, 我方平) —— 把 rec 归一到 'who' 的视角。"""
    a, b = rec["a"], rec["b"]
    if who == a:
        return b, rec["wins_a"], rec["wins_b"], rec["draws"], "a"
    return a, rec["wins_b"], rec["wins_a"], rec["draws"], "b"


def main():
    s2 = load(S2)
    s2b = load(S2B)

    # stage2 里别名的 93 对
    alias_map = {}
    for r in s2:
        if ALIAS in (r["a"], r["b"]):
            opp, w, l, d, side = norm(r, ALIAS)
            alias_map[opp] = (w, l, d, side)

    # stage2b 里 mixed_bc 的 94 对
    mixed_map = {}
    for r in s2b:
        if MIXED in (r["a"], r["b"]):
            opp, w, l, d, side = norm(r, MIXED)
            mixed_map[opp] = (w, l, d, side)

    print(f"stage2 别名对数 = {len(alias_map)}；stage2b mixed_bc 对数 = {len(mixed_map)}")
    shared = sorted(set(alias_map) & set(mixed_map))
    print(f"共享对手 = {len(shared)}；仅 stage2b 有 = {sorted(set(mixed_map)-set(alias_map))}")
    print(f"仅 stage2 有 = {sorted(set(alias_map)-set(mixed_map))}")

    same = 0; diff = []
    for opp in shared:
        aw, al, ad, aside = alias_map[opp]
        mw, ml, md, mside = mixed_map[opp]
        if (aw, al, ad) == (mw, ml, md) and aside == mside:
            same += 1
        else:
            diff.append((opp, (aw, al, ad, aside), (mw, ml, md, mside)))
    print(f"\n[硬核对] 逐对 W/D/L + side 分配完全一致 = {same}/{len(shared)}；不一致 = {len(diff)}")
    for d in diff[:20]:
        print(f"  DIFF vs {d[0]}: stage2别名 {d[1]}  vs  stage2b mixed_bc {d[2]}")
    print("=> 结论：" + ("mixed_bc 逐对复现了别名的全部结果（字节相同 + 口径一致）"
                        if not diff else "存在不一致，需人工核查"))

    # side 敏感性
    if S2BG.is_file():
        s2bg = load(S2BG)
        green_map = {}
        for r in s2bg:
            if MIXED in (r["a"], r["b"]):
                opp, w, l, d, side = norm(r, MIXED)
                green_map[opp] = (w, l, d, side)
        gsame = sum(1 for opp in shared
                    if mixed_map[opp][:3] == green_map.get(opp, (None,))[:3])
        print(f"\n[side 敏感性] matched vs green（mixed_bc 恒为 a）："
              f"{len(shared)} 对中 W/D/L 相同 = {gsame}，不同 = {len(shared)-gsame}")
        print("  matched(mixed_bc 视角) 汇总：胜 %d / 负 %d / 平 %d"
              % (sum(mixed_map[o][0] for o in shared),
                 sum(mixed_map[o][1] for o in shared),
                 sum(mixed_map[o][2] for o in shared)))
        print("  green (mixed_bc 视角) 汇总：胜 %d / 负 %d / 平 %d"
              % (sum(green_map[o][0] for o in shared),
                 sum(green_map[o][1] for o in shared),
                 sum(green_map[o][2] for o in shared)))
    else:
        print("\n[side 敏感性] green 变体未跑（可选）")

    # 直接对局
    print("\n[直接对局]")
    for label, path in (("matched", S2B), ("green", S2BG)):
        if not path.is_file():
            continue
        for r in load(path):
            if OTHER in (r["a"], r["b"]) and (MIXED in (r["a"], r["b"])
                                               or ALIAS in (r["a"], r["b"])):
                w = r["wins_a"] if r["a"] == MIXED else r["wins_b"]
                l = r["wins_b"] if r["a"] == MIXED else r["wins_a"]
                d = r["draws"]; n = r["n"]
                lo, hi = wilson(w, n)
                print(f"  {label}: {r['a']} vs {r['b']} → mixed_bc 视角 "
                      f"{w}/{l}/{d} (n={n}) 胜率 {w/n:.1%} Wilson CI[{lo:.3f},{hi:.3f}]")
    # stage2 里 别名 vs ab3f_distill_bc
    for r in s2:
        if ALIAS in (r["a"], r["b"]) and OTHER in (r["a"], r["b"]):
            opp, w, l, d, side = norm(r, ALIAS)
            lo, hi = wilson(w, r["n"])
            print(f"  stage2: {r['a']} vs {r['b']} → 别名视角 {w}/{l}/{d} "
                  f"(n={r['n']}) 胜率 {w/r['n']:.1%} Wilson CI[{lo:.3f},{hi:.3f}]")

    # 自打对（mixed_bc vs 别名）
    for r in s2b:
        if MIXED in (r["a"], r["b"]) and ALIAS in (r["a"], r["b"]):
            print(f"  自打对: {r['a']} vs {r['b']} = {r['wins_a']}/{r['wins_b']}/{r['draws']} "
                  f"(n={r['n']}) Wilson CI[{r['wilson_lo']:.3f},{r['wilson_hi']:.3f}]")


if __name__ == "__main__":
    main()
