#!/usr/bin/env python3
"""V11Ln8-3 · 子集口径核对。

任务书原文：「从 stage2 的 94 人里选**环内加权占据度 Top20**
（work/v10ln2_stage2c/weighted_analysis.json 的 ranked_by_weighted_occupancy）」

两种读法：
  A) 字面读法：直接取 weighted_analysis.json 的 ranked_by_weighted_occupancy 前 20
     → 该榜是**全图**加权占据度榜，其中只有 2 个模型在 65 人环内
       （子集根本不含环 → 无论换不换 seed 都必然无环，检验无信息量）
  B) 忠实读法：「环内」加权占据度榜 = 按 weighted_occupancy_in_ring 排序且限定在
     环内成员中取 Top20 → 20 个真正属于 65 人环的模型（检验有信息量）

本脚本把两种子集都写出来并核对模型文件可用性。
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cross_seed_analysis import (build_edges, tarjan_scc, load_records,  # noqa: E402
                                 ROOT, WORK, V11, STAGE2_ALL, WEIGHTED)

S2B = WORK / "v10ln2_stage2b" / "all.jsonl"
MODELS_DIR = pathlib.Path("D:/fs/tmp/ladder_models2")


def main():
    d = json.loads(WEIGHTED.read_text(encoding="utf-8"))
    v94 = d["v94_decided"]
    rows94 = {r["model"]: r for r in v94["models"]}

    # 全量图（95 人）→ 65 人环
    recs = load_records(STAGE2_ALL) + load_records(S2B)
    edges, models, _ = build_edges(recs)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    ring = set(max(big, key=len))

    # A) 字面读法
    literal = v94["ranked_by_weighted_occupancy"][:20]
    # B) 忠实读法：环内加权占据度 Top20
    inring = [(rows94[m]["weighted_occupancy_in_ring"], m) for m in ring if m in rows94]
    inring.sort(key=lambda t: (-t[0], t[1]))
    faithful = [m for _, m in inring[:20]]

    print(f"[ring] size={len(ring)}")
    print(f"[A literal] in_ring={sum(1 for m in literal if m in ring)}/20")
    print(f"[A literal] {literal}")
    print(f"[B faithful] all in ring by construction, n={len(faithful)}")
    for occ, m in inring[:20]:
        print(f"   {occ:.4f}  {m}")
    print(f"[B faithful] {faithful}")

    for label, sub in (("A_literal", literal), ("B_faithful", faithful)):
        miss = [m for m in sub if not (MODELS_DIR / f"{m}.onnx").is_file()]
        print(f"[{label}] missing onnx: {miss}")

    # 子集诱导子图在 seed0（沿用 stage2 既有记录）里是否有环
    for label, sub in (("A_literal", literal), ("B_faithful", faithful)):
        S = set(sub)
        subrecs = [r for r in recs if r["a"] in S and r["b"] in S]
        e2, m2, _ = build_edges(subrecs)
        a2 = defaultdict(list)
        for (w, l) in e2:
            a2[w].append(l)
        s2 = tarjan_scc(sorted(m2), a2)
        b2 = [c for c in s2 if len(c) >= 3]
        print(f"[{label}] seed0 induced: pairs={len(subrecs)} edges={len(e2)} "
              f"bigSCC={len(b2)} sizes={sorted((len(c) for c in b2), reverse=True)}")

    out = {
        "ring_members": sorted(ring),
        "ring_size": len(ring),
        "subset_A_literal_top20_allmodels": literal,
        "subset_A_in_ring_count": sum(1 for m in literal if m in ring),
        "subset_B_faithful_top20_inring": faithful,
        "subset_B_occupancy": {m: rows94[m]["weighted_occupancy_in_ring"] for m in faithful},
    }
    (V11 / "subset_choice.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nWROTE", V11 / "subset_choice.json")


if __name__ == "__main__":
    main()
