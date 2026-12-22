#!/usr/bin/env python3
"""V11Ln8-1 面板基线分析：复用 stage2c 的 build_weighted_graph.py + analyze_weighted.py。

只改输入路径（baseline_run/all.jsonl），判据函数全部复用：
  - build_weighted_graph.build_edges / tarjan_scc / count_triangles / graph_stats
  - analyze_weighted.analyze / quantiles / bucket_stats / wilson / spearman

用法：python panel_analysis.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parents[1]
STAGE2C = ROOT / "work" / "v10ln2_stage2c" / "scripts"
sys.path.insert(0, str(STAGE2C))

import build_weighted_graph as bwg  # noqa: E402
import analyze_weighted as aw  # noqa: E402

ALL = WORK / "baseline_run" / "all.jsonl"


def load_records(path: Path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main():
    recs = load_records(ALL)
    assert len(recs) == 105, f"期望 105 对，实得 {len(recs)}"

    # 1. 复用 stage2 判据建边（decided 分母，主口径）
    edges, models, indec, all_draw = bwg.build_edges(recs, "decided")
    outd, ind, sccs, big, adj = bwg.graph_stats(edges, models)
    tri = bwg.count_triangles(models, edges)
    print(f"[analysis] models={len(models)} pairs={len(recs)} edges={len(edges)} "
          f"indecisive={len(indec)} all_draw={len(all_draw)} scc={len(sccs)} "
          f"big_scc={len(big)} max_cycle={max((len(c) for c in big), default=0)} tri={len(tri)}")

    meta = {
        "variant": "baseline_run_decided",
        "denominator": "decided",
        "criteria": bwg.build_edges.__doc__,
        "n_models": len(models),
        "models": sorted(models),
        "n_pairs": len(recs),
        "n_edges": len(edges),
        "n_indecisive": len(indec),
        "n_all_draw_pairs": len(all_draw),
        "n_scc": len(sccs),
        "n_big_scc": len(big),
        "max_cycle": max((len(c) for c in big), default=0),
        "n_triangles": len(tri),
        "big_scc_members": [sorted(c) for c in sorted(big, key=len, reverse=True)],
        "sources": [str(ALL)],
    }
    graph_path = WORK / "baseline_run" / "weighted_graph.json"
    graph_path.write_text(json.dumps({
        "meta": meta,
        "edges": [edges[k] for k in sorted(edges)],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. 二值对照图（n 分母，复现 stage2 二值边集口径），提供 outd/ind/copeland
    bedges, _, _, _ = bwg.build_edges(recs, "n")
    b_outd, b_ind, _, _, _ = bwg.graph_stats(bedges, models)
    b_occ_in = {}
    ring = set(big[0]) if big else set()
    for (w, l), e in bedges.items():
        if w in ring and l in ring:
            b_occ_in[w] = b_occ_in.get(w, 0) + 1
    binjson_path = WORK / "baseline_run" / "binary_cycle.json"
    binjson_path.write_text(json.dumps({
        "outd": dict(b_outd), "ind": dict(b_ind),
        "copeland": {m: b_outd.get(m, 0) - b_ind.get(m, 0) for m in models},
        "occ_in": b_occ_in,
        "scc_sizes": sorted((len(c) for c in sccs), reverse=True),
        "max_cycle": meta["max_cycle"],
        "triangles": len(tri),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. 复用 analyze_weighted.analyze() 全量分析；把 raw_records 指向面板 all.jsonl
    aw.raw_records = lambda variant: recs
    analysis = aw.analyze(graph_path, binjson_path, "V11Ln8-1 冻结集基线 / decided 分母")
    analysis_path = WORK / "baseline_run" / "analysis.json"
    analysis_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. 面板摘要（交接用）
    summary = {
        "n_models": len(models),
        "n_pairs": len(recs),
        "n_edges": len(edges),
        "n_indecisive": len(indec),
        "n_all_draw": len(all_draw),
        "n_scc": len(sccs),
        "scc_sizes": sorted((len(c) for c in sccs), reverse=True),
        "big_scc_members": meta["big_scc_members"],
        "max_cycle": meta["max_cycle"],
        "n_triangles": len(tri),
        "occ_top5": analysis["ranked_by_weighted_occupancy"][:5],
        "wcope_top5": analysis["ranked_by_weighted_copeland"][:5],
        "triangles_hardest": analysis["hardest_triangles"][:5],
    }
    (WORK / "baseline_run" / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[analysis] occ top5:", json.dumps(summary["occ_top5"], ensure_ascii=False))
    print("[analysis] WROTE", graph_path, binjson_path, analysis_path,
          WORK / "baseline_run" / "summary.json")


if __name__ == "__main__":
    main()
