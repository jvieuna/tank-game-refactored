#!/usr/bin/env python3
"""V10Ln2-stage2b: mixed_bc 的逐对明细 —— 严格按 stage2 锁定判据。

锁定判据（stage2 analyze.py 的 build_edges，逐字节照搬）：
    记录 (a, b) 的 wilson_lo/wilson_hi 永远是 **side a** 的胜率 CI。
    a 克 b  ⟺ wilson_lo > 0.5
    b 克 a  ⟺ wilson_hi < 0.5
    否则     → 无判定

注意（有平局时）：a 与 b 的 Wilson CI 互非镜像（wins_a + wins_b + draws = n，
有平局时两者胜率之和 < 1），所以「b 克 a（按记录 CI 判）」与「b 自己的 CI 下界 > 0.5」
可能不一致。本脚本以**锁定判据**为口径出结论；另附 self-CI 变体作敏感性标注
（事后标注，不改锁定结论）。
"""
from __future__ import annotations

import json
import math
import pathlib

LADDER = pathlib.Path.home() / "tankgo/ladder"
S2B = LADDER / "out_stage2b" / "all.jsonl"
MIXED = "mixed_bc"
ALIAS = "tg__bc_best__68af96"


def wilson(w, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = w / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def main():
    recs = [json.loads(l) for l in S2B.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    for r in recs:
        if MIXED not in (r["a"], r["b"]):
            continue
        is_a = r["a"] == MIXED
        opp = r["b"] if is_a else r["a"]
        w = r["wins_a"] if is_a else r["wins_b"]     # mixed_bc 胜
        l = r["wins_b"] if is_a else r["wins_a"]     # mixed_bc 负
        d = r["draws"]; n = r["n"]
        # 锁定判据：按记录的 CI（side a 口径）定方向
        if is_a:
            if r["wilson_lo"] > 0.5:
                v = "mixed_bc 克"
            elif r["wilson_hi"] < 0.5:
                v = "mixed_bc 被克"
            else:
                v = "无判定"
        else:
            if r["wilson_hi"] < 0.5:
                v = "mixed_bc 克"
            elif r["wilson_lo"] > 0.5:
                v = "mixed_bc 被克"
            else:
                v = "无判定"
        slo, shi = wilson(w, n)                     # mixed_bc 自己的 CI（敏感性用）
        selfv = ("mixed_bc 克" if slo > 0.5 else
                 "mixed_bc 被克" if shi < 0.5 else "无判定")
        rows.append(dict(opp=opp, w=w, l=l, d=d, n=n, lo=slo, hi=shi,
                         verdict=v, selfv=selfv, raw=f"{r['a']} vs {r['b']}",
                         ci_lo=r["wilson_lo"], ci_hi=r["wilson_hi"], is_a=is_a))

    beats = [r for r in rows if r["verdict"] == "mixed_bc 克"]
    lost = [r for r in rows if r["verdict"] == "mixed_bc 被克"]
    undec = [r for r in rows if r["verdict"] == "无判定"]
    print(f"总对 {len(rows)}；mixed_bc 克 {len(beats)}；被克 {len(lost)}；无判定 {len(undec)}")
    print(f"mixed_bc 总战绩 {sum(r['w'] for r in rows)}胜/{sum(r['l'] for r in rows)}负/"
          f"{sum(r['d'] for r in rows)}平（共 {sum(r['n'] for r in rows)} 场）")

    flip = [r for r in rows if r["verdict"] != r["selfv"]]
    print(f"\n[口径敏感性] 锁定判据 vs '按 mixed_bc 自己 CI' 判："
          f"{len(rows)} 对中不一致 {len(flip)} 对")
    for r in flip:
        print(f"  {r['opp']:32s} {r['w']}/{r['l']}/{r['d']} 锁定={r['verdict']} "
              f"self-CI={r['selfv']} (self CI[{r['lo']:.3f},{r['hi']:.3f}])")
    print("  → 有平局时两侧 Wilson CI 互非镜像，故两种口径可分歧；"
          "本报告一律以锁定判据为准（与 stage2 同一实现）。")

    print("\n[mixed_bc 克掉的对手]（出处 = out_stage2b/<a>__vs__<b>.json）")
    for r in sorted(beats, key=lambda x: (-x["w"], x["opp"])):
        print(f"  {r['opp']:34s} {r['w']}/{r['l']}/{r['d']} n={r['n']} "
              f"mixed_bc CI[{r['lo']:.3f},{r['hi']:.3f}] 胜率 {r['w']/r['n']:.0%}")

    print("\n[mixed_bc 被克的对手]")
    for r in sorted(lost, key=lambda x: (x["w"], x["opp"])):
        print(f"  {r['opp']:34s} {r['w']}/{r['l']}/{r['d']} n={r['n']} "
              f"mixed_bc CI[{r['lo']:.3f},{r['hi']:.3f}] 对手胜率 {r['l']/r['n']:.0%}")

    print("\n[无判定对（CI 跨 0.5）]")
    for r in sorted(undec, key=lambda x: -x["w"]):
        print(f"  {r['opp']:34s} {r['w']}/{r['l']}/{r['d']} n={r['n']} "
              f"mixed_bc CI[{r['lo']:.3f},{r['hi']:.3f}]")

    print("\n[mixed_bc vs ab3f_distill_bc 直接对局]")
    for r in rows:
        if r["opp"] == "ab3f_distill_bc":
            print(f"  {r['raw']} → mixed_bc 视角 {r['w']}/{r['l']}/{r['d']} n={r['n']} "
                  f"胜率 {r['w']/r['n']:.1%} mixed_bc CI[{r['lo']:.3f},{r['hi']:.3f}] "
                  f"→ {r['verdict']}（self-CI 口径：{r['selfv']}）")

    print("\n[mixed_bc vs 别名 tg__bc_best__68af96 自打对]")
    for r in rows:
        if r["opp"] == ALIAS:
            print(f"  {r['raw']} → {r['w']}/{r['l']}/{r['d']} n={r['n']} "
                  f"CI[{r['lo']:.3f},{r['hi']:.3f}] → {r['verdict']}（同权重自打，全平）")

    print("\n[对照] ab3f_distill_bc 在 94 人矩阵里被谁克")
    s2 = [json.loads(l) for l in
          (LADDER / "out_stage2" / "all.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    other = "ab3f_distill_bc"
    for r in s2:
        if other in (r["a"], r["b"]):
            is_a = r["a"] == other
            opp = r["b"] if is_a else r["a"]
            w = r["wins_a"] if is_a else r["wins_b"]
            l = r["wins_b"] if is_a else r["wins_a"]
            lo, hi = wilson(w, r["n"])
            dominated = (r["wilson_hi"] < 0.5) if is_a else (r["wilson_lo"] > 0.5)
            if dominated:
                print(f"  被 {opp} 克：ab3f {w}/{l}/{r['draws']} n={r['n']} "
                      f"ab3f CI[{lo:.3f},{hi:.3f}]（ab3f 胜率 {w/r['n']:.0%}）")


if __name__ == "__main__":
    main()
