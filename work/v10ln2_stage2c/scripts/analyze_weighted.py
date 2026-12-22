#!/usr/bin/env python3
"""V10Ln2-stage2c: 加权形状分析（只读 weighted_graph*.json）。

定义（与 Ln5b 口径一致）：
  weight = win_rate = W / decided，decided = W + L（平局剔出分母）
  显著边：Wilson 95% 下界 > 0.5，n >= 20，方向 胜者 -> 败者
  加权生态位占据度 = Σ(win_rate - 0.5) over 克到的对手
  加权 Copeland = Σ_out win_rate - Σ_in (1 - win_rate)
                   （即"克人时多狠"减去"被克时多惨"，二值版的连续化）
  三元环强度 = 三条边 win_rate 的乘积

输入：work/v10ln2_stage2c/weighted_graph.json（95 人 / decided，主）
      work/v10ln2_stage2c/weighted_graph_94.json（94 人 / decided）
      work/v10ln2_stage2c/weighted_graph_stage2ci.json（95 人 / n 分母，复现二值图口径）
输出：work/v10ln2_stage2c/weighted_analysis.json
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "work" / "v10ln2_stage2c"
BIN95 = ROOT / "work" / "v10ln2_stage2b" / "cycle_analysis_stage2b.json"
BIN94 = ROOT / "work" / "v10ln2_stage2" / "cycle_analysis.json"

ALIAS = "tg__bc_best__68af96"
MIXED = "mixed_bc"
RING_REF = "v8_c_distill_u200"


def wilson(w: int, n: int, z: float = 1.96):
    if n <= 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def load_records(path: pathlib.Path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


STAGE2_ALL = ROOT / "work" / "v10ln2_stage2" / "all.jsonl"
STAGE2B_ALL = ROOT / "work" / "v10ln2_stage2b" / "all.jsonl"


def raw_records(variant: str = "v95"):
    if variant.startswith("v94"):
        return load_records(STAGE2_ALL)
    return load_records(STAGE2_ALL) + load_records(STAGE2B_ALL)


def quantiles(vals, ps=(0.0, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 1.0)):
    s = sorted(vals)
    if not s:
        return {}
    out = {}
    for p in ps:
        if len(s) == 1:
            q = s[0]
        else:
            idx = p * (len(s) - 1)
            lo = int(math.floor(idx))
            hi = min(lo + 1, len(s) - 1)
            q = s[lo] + (s[hi] - s[lo]) * (idx - lo)
        out[f"p{int(p*100):02d}"] = q
    out["mean"] = sum(s) / len(s)
    out["median"] = s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
    out["n"] = len(s)
    return out


def bucket_stats(weights):
    """碾压 >=0.8 / 中段 0.6-0.8 / 小胜 0.5-0.6"""
    crush = [w for w in weights if w >= 0.8]
    mid = [w for w in weights if 0.6 <= w < 0.8]
    small = [w for w in weights if 0.5 < w < 0.6]
    edge_cases = [w for w in weights if w == 0.6]
    return {
        "crush_ge_0.8": {"count": len(crush), "pct": len(crush) / len(weights) if weights else 0,
                         "mean": sum(crush) / len(crush) if crush else None},
        "mid_0.6_0.8": {"count": len(mid) + len(edge_cases),
                        "pct": (len(mid) + len(edge_cases)) / len(weights) if weights else 0,
                        "mean": (sum(mid) + sum(edge_cases)) / (len(mid) + len(edge_cases))
                        if (mid or edge_cases) else None},
        "small_0.5_0.6": {"count": len(small), "pct": len(small) / len(weights) if weights else 0,
                          "mean": sum(small) / len(small) if small else None},
    }


def weight_hist(weights):
    """win_rate 直方图（0.5 起，步长 0.05）"""
    bins = {}
    for w in weights:
        b = round(0.5 + 0.05 * int((w - 0.5) / 0.05 + 1e-9), 2)
        bins[b] = bins.get(b, 0) + 1
    return dict(sorted(bins.items()))


def analyze(graphfile: pathlib.Path, binjson: pathlib.Path, label: str):
    g = json.loads(graphfile.read_text(encoding="utf-8"))
    meta = g["meta"]
    edges = g["edges"]
    bj = json.loads(binjson.read_text(encoding="utf-8"))

    # ring membership = 最大 SCC (size>=3)
    big = meta["big_scc_members"]
    ring = set(big[0]) if big else set()
    ring_idx = 0

    models = set(meta["big_scc_members"][0]) if big else set()
    for e in edges:
        models.add(e["winner"])
        models.add(e["loser"])

    in_ring = [e for e in edges if e["winner"] in ring and e["loser"] in ring]
    out_ring = [e for e in edges if not (e["winner"] in ring and e["loser"] in ring)]

    res = {
        "label": label,
        "graph_file": str(graphfile),
        "meta": meta,
        "n_models": len(models),
        "n_edges": len(edges),
        "n_ring_members": len(ring),
        "weight_quantiles_all": quantiles([e["weight"] for e in edges]),
        "buckets_all": bucket_stats([e["weight"] for e in edges]),
        "weight_quantiles_in_ring": quantiles([e["weight"] for e in in_ring]),
        "buckets_in_ring": bucket_stats([e["weight"] for e in in_ring]),
        "weight_quantiles_out_ring": quantiles([e["weight"] for e in out_ring]),
        "buckets_out_ring": bucket_stats([e["weight"] for e in out_ring]),
        "n_edges_in_ring": len(in_ring),
        "n_edges_out_ring": len(out_ring),
        "mean_weight_in_ring": (sum(e["weight"] for e in in_ring) / len(in_ring)) if in_ring else None,
        "mean_weight_out_ring": (sum(e["weight"] for e in out_ring) / len(out_ring)) if out_ring else None,
        "median_weight_in_ring": quantiles([e["weight"] for e in in_ring]).get("median"),
        "median_weight_out_ring": quantiles([e["weight"] for e in out_ring]).get("median"),
    }

    # ---- per-model weighted metrics ----
    wout = defaultdict(float)   # Σ_out win_rate
    mout = defaultdict(int)
    win = defaultdict(float)   # Σ_in (1 - win_rate) = 被克得多惨
    min_ = defaultdict(int)
    occ = defaultdict(float)   # Σ (win_rate - 0.5)
    occ_in = defaultdict(float)  # 同上但只算环内
    occ_in_count = defaultdict(int)
    out_edges = defaultdict(list)
    in_edges = defaultdict(list)
    for e in edges:
        w, l = e["winner"], e["loser"]
        wout[w] += e["weight"]
        mout[w] += 1
        win[l] += (1.0 - e["weight"])
        min_[l] += 1
        occ[w] += e["weight"] - 0.5
        out_edges[w].append(e)
        in_edges[l].append(e)
        if w in ring and l in ring:
            occ_in[w] += e["weight"] - 0.5
            occ_in_count[w] += 1

    wcope = {m: wout.get(m, 0.0) - win.get(m, 0.0) for m in models}
    bin_outd = bj["outd"] if "outd" in bj else {}
    bin_ind = bj["ind"] if "ind" in bj else {}
    bin_cop = bj["copeland"] if "copeland" in bj else {}

    ranked_occ = sorted(models, key=lambda m: (-occ.get(m, 0.0), -mout.get(m, 0), m))
    ranked_wcope = sorted(models, key=lambda m: (-wcope.get(m, 0.0), -mout.get(m, 0), m))
    bin_rank = {m: i + 1 for i, m in enumerate(
        sorted(models, key=lambda m: (-bin_cop.get(m, 0), -bin_outd.get(m, 0), m)))} if bin_cop else {}

    rows = []
    for m in sorted(models):
        bin_occ_in = bj.get("occ_in", {}).get(m)
        rows.append({
            "model": m,
            "in_ring": m in ring,
            "binary_outd": bin_outd.get(m),
            "binary_ind": bin_ind.get(m),
            "binary_copeland": bin_cop.get(m),
            "binary_rank": bin_rank.get(m),
            "binary_occ_in": bin_occ_in,
            "weighted_outd": mout.get(m, 0),
            "weighted_ind": min_.get(m, 0),
            "weighted_out_score": wout.get(m, 0.0),
            "weighted_in_score": win.get(m, 0.0),
            "weighted_copeland": wcope.get(m, 0.0),
            "weighted_occupancy": occ.get(m, 0.0),
            "weighted_occupancy_in_ring": occ_in.get(m, 0.0),
            "weighted_occupancy_in_ring_n": occ_in_count.get(m, 0),
            "mean_weight_of_beaten": (wout.get(m, 0.0) / mout[m]) if mout.get(m) else None,
            "mean_weight_when_losing": (win.get(m, 0.0) / min_[m]) if min_.get(m) else None,
        })
    res["models"] = rows
    res["ranked_by_weighted_occupancy"] = ranked_occ[:20]
    res["ranked_by_weighted_copeland"] = ranked_wcope[:20]

    # 占据度排名的变化（二值 outd 排名 vs 加权占据度排名）
    if bin_outd:
        bin_rank_outd = {m: i + 1 for i, m in enumerate(
            sorted(models, key=lambda m: (-bin_outd.get(m, 0), -bin_ind.get(m, 0), m)))}
        occ_rank = {m: i + 1 for i, m in enumerate(ranked_occ)}
        moves = []
        for m in models:
            moves.append({"model": m, "bin_rank_outd": bin_rank_outd.get(m),
                          "rank_weighted_occ": occ_rank.get(m),
                          "delta": (bin_rank_outd.get(m, 0) or 0) - (occ_rank.get(m, 0) or 0)})
        res["rank_movement"] = sorted(moves, key=lambda x: (x["delta"], x["model"]))
        res["n_rank_changed"] = sum(1 for x in moves if x["delta"] != 0)
        # 排名是否完全一致
        res["ranking_identical"] = all(x["delta"] == 0 for x in moves)
        res["spearman_bin_outd_vs_weighted_occ"] = spearman(
            [bin_outd.get(m, 0) for m in models], [occ.get(m, 0.0) for m in models])
        res["spearman_bin_copeland_vs_weighted_copeland"] = spearman(
            [bin_cop.get(m, 0) for m in models], [wcope.get(m, 0.0) for m in models])

    # ---- 三元环强度 ----
    adj = defaultdict(set)
    wmap = {}
    for e in edges:
        adj[e["winner"]].add(e["loser"])
        wmap[(e["winner"], e["loser"])] = e["weight"]
    tris = []
    seen = set()
    for a in sorted(models):
        for b in adj[a]:
            for c in adj[b]:
                if c in (a, b):
                    continue
                if a in adj[c]:
                    key = tuple(sorted((a, b, c)))
                    if key in seen:
                        continue
                    seen.add(key)
                    w1 = wmap[(a, b)]
                    w2 = wmap[(b, c)]
                    w3 = wmap[(c, a)]
                    tris.append({
                        "members": list(key),
                        "edges": sorted([[w, l, wmap[(w, l)]] for (w, l) in
                                         ((a, b), (b, c), (c, a))]),
                        "weights": sorted([w1, w2, w3], reverse=True),
                        "product": w1 * w2 * w3,
                        "mean": (w1 + w2 + w3) / 3,
                        "min": min(w1, w2, w3),
                        "all_in_ring": all(m in ring for m in key),
                    })
    tris.sort(key=lambda t: (-t["product"], t["members"]))
    res["n_triangles"] = len(tris)
    res["all_triangles"] = tris
    res["triangle_product_quantiles"] = quantiles([t["product"] for t in tris])
    res["triangle_product_buckets"] = bucket_stats([t["product"] for t in tris])
    res["hardest_triangles"] = tris[:15]
    res["softest_triangles"] = tris[-5:]
    res["n_triangles_all_in_ring"] = sum(1 for t in tris if t["all_in_ring"])
    res["triangle_mean_weight_quantiles"] = quantiles([t["mean"] for t in tris])
    res["triangle_min_weight_quantiles"] = quantiles([t["min"] for t in tris])

    # ---- 原始对局层的胜率分布（所有对，含无判定）----
    # 关键：Wilson lo>0.5 @ n=20 在机械上要求 win_rate >= 0.7368，
    # 所以"小赢 0.5-0.6"的样本全部落在"无判定"里，必须在对局层看。
    raw = raw_records("v94" if "v94" in label or label.startswith("94") else "v95")
    pair_level = []
    for r in raw:
        w_a, w_b, d, n = r["wins_a"], r["wins_b"], r["draws"], r["n"]
        dec = w_a + w_b
        if dec == 0:
            pair_level.append({"a": r["a"], "b": r["b"], "n": n, "w": 0, "d": d, "l": 0,
                               "decided": 0, "win_rate": None, "kind": "all_draw"})
            continue
        wr = w_a / dec
        lo, hi = wilson(w_a, dec)
        if lo > 0.5:
            kind = "a_decisive"
        elif hi < 0.5:
            kind = "b_decisive"
        else:
            kind = "indecisive"
        pair_level.append({"a": r["a"], "b": r["b"], "n": n, "w": w_a, "d": d, "l": w_b,
                           "decided": dec, "win_rate": wr, "wilson_lo": lo, "wilson_hi": hi,
                           "kind": kind})
    decisive = [p for p in pair_level if p["kind"] != "all_draw"]
    # 强势方胜率（把方向统一成"胜者对败者的胜率"）
    sup_wr = []
    for p in decisive:
        wr = p["win_rate"]
        sup_wr.append(max(wr, 1 - wr))
    indecis = [p for p in decisive if p["kind"] == "indecisive"]
    near = [p for p in indecis if abs(p["win_rate"] - 0.5) <= 0.15]

    res["pair_level"] = {
        "n_pairs": len(pair_level),
        "n_all_draw": sum(1 for p in pair_level if p["kind"] == "all_draw"),
        "n_decisive_pairs": len(decisive),
        "n_indecisive_pairs": len(indecis),
        "sup_win_rate_quantiles_all_decisive": quantiles(sup_wr),
        "sup_win_rate_quantiles_indecisive_only": quantiles([max(p["win_rate"], 1 - p["win_rate"])
                                                             for p in indecis]),
        "n_indecisive_within_55_45": len(near),
        "pct_indecisive_within_55_45": len(near) / len(indecis) if indecis else 0,
        "buckets_indecisive_sup_win_rate": bucket_stats([max(p["win_rate"], 1 - p["win_rate"])
                                                         for p in indecis]),
        "n_decisive_pairs_sup_wr_below_0.8": sum(1 for w in sup_wr if w < 0.8),
    }

    # ---- 环内 vs 环外：对局层（含无判定）的环内对局胜率 ----
    def pair_in_ring(p):
        return p["a"] in ring and p["b"] in ring

    ring_pairs = [p for p in decisive if pair_in_ring(p)]
    ring_out_pairs = [p for p in decisive if not pair_in_ring(p)]
    ring_indec = [p for p in ring_pairs if p["kind"] == "indecisive"]
    out_indec = [p for p in ring_out_pairs if p["kind"] == "indecisive"]
    res["pair_level_ring"] = {
        "n_ring_pairs_decisive": len(ring_pairs),
        "n_ring_pairs_indecisive": len(ring_indec),
        "pct_ring_pairs_indecisive": len(ring_indec) / len(ring_pairs) if ring_pairs else 0,
        "n_out_ring_pairs_decisive": len(ring_out_pairs),
        "n_out_ring_pairs_indecisive": len(out_indec),
        "pct_out_ring_pairs_indecisive": len(out_indec) / len(ring_out_pairs) if ring_out_pairs else 0,
        "sup_win_rate_quantiles_ring_pairs": quantiles([max(p["win_rate"], 1 - p["win_rate"])
                                                        for p in ring_pairs]),
        "sup_win_rate_quantiles_out_ring_pairs": quantiles([max(p["win_rate"], 1 - p["win_rate"])
                                                            for p in ring_out_pairs]),
        "mean_sup_win_rate_ring_pairs": (sum(max(p["win_rate"], 1 - p["win_rate"])
                                             for p in ring_pairs) / len(ring_pairs)) if ring_pairs else None,
        "mean_sup_win_rate_out_ring_pairs": (sum(max(p["win_rate"], 1 - p["win_rate"])
                                                 for p in ring_out_pairs) / len(ring_out_pairs))
        if ring_out_pairs else None,
        "pct_ring_pairs_within_55_45": (sum(1 for p in ring_pairs
                                             if abs(p["win_rate"] - 0.5) <= 0.15) / len(ring_pairs))
        if ring_pairs else 0,
        "pct_out_ring_pairs_within_55_45": (sum(1 for p in ring_out_pairs
                                                if abs(p["win_rate"] - 0.5) <= 0.15) / len(ring_out_pairs))
        if ring_out_pairs else 0,
    }

    # mixed_bc 的所有原始对局单元
    res["mixed_bc_raw_cells"] = [p for p in pair_level if MIXED in (p["a"], p["b"])]

    # ---- mixed_bc 专项 ----
    mix = {}
    for who in (MIXED, ALIAS, RING_REF):
        if who in models:
            mix[who] = {
                "in_ring": who in ring,
                "binary_outd": bin_outd.get(who),
                "binary_ind": bin_ind.get(who),
                "binary_copeland": bin_cop.get(who),
                "binary_occ_in": bj.get("occ_in", {}).get(who),
                "weighted_outd": mout.get(who, 0),
                "weighted_ind": min_.get(who, 0),
                "weighted_occupancy": occ.get(who, 0.0),
                "weighted_occupancy_in_ring": occ_in.get(who, 0.0),
                "weighted_copeland": wcope.get(who, 0.0),
                "mean_weight_of_beaten": (wout.get(who, 0.0) / mout[who]) if mout.get(who) else None,
                "rank_weighted_occ": ranked_occ.index(who) + 1,
                "rank_weighted_copeland": ranked_wcope.index(who) + 1,
                "out_edge_weights": sorted([round(e["weight"], 4) for e in out_edges.get(who, [])],
                                           reverse=True),
                "out_edge_weight_hist": weight_hist([e["weight"] for e in out_edges.get(who, [])]),
                "out_edge_weight_mean": (sum(e["weight"] for e in out_edges.get(who, []))
                                         / len(out_edges.get(who, []))) if out_edges.get(who) else None,
            }
    mix["comparison_mixed_vs_ring_ref"] = {
        "mixed_occupancy": mix.get(MIXED, {}).get("weighted_occupancy"),
        "ring_ref_occupancy": mix.get(RING_REF, {}).get("weighted_occupancy"),
        "mixed_occ_in_ring": mix.get(MIXED, {}).get("weighted_occupancy_in_ring"),
        "ring_ref_occ_in_ring": mix.get(RING_REF, {}).get("weighted_occupancy_in_ring"),
        "mixed_mean_weight_of_beaten": mix.get(MIXED, {}).get("mean_weight_of_beaten"),
        "ring_ref_mean_weight_of_beaten": mix.get(RING_REF, {}).get("mean_weight_of_beaten"),
    }
    res["mixed_bc"] = mix

    # mixed_bc vs alias 单元
    alias_cells = []
    for e in edges:
        if MIXED in (e["winner"], e["loser"]) and ALIAS in (e["winner"], e["loser"]):
            alias_cells.append(e)
    res["mixed_vs_alias_cell"] = alias_cells
    # mixed_bc 的所有对局原始记录（无论是否成边）
    res["mixed_bc_raw_cells"] = []

    return res


def avg_rank(vals):
    idx = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and vals[idx[j + 1]] == vals[idx[i]]:
            j += 1
        r = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            ranks[idx[k]] = r
        i = j + 1
    return ranks


def spearman(x, y):
    rx, ry = avg_rank(x), avg_rank(y)
    n = len(x)
    if n == 0:
        return None
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ry[i] - my) ** 2 for i in range(n)))
    return 0.0 if dx == 0 or dy == 0 else num / (dx * dy)


def main():
    out = {}
    out["v95_decided"] = analyze(OUT_DIR / "weighted_graph.json", BIN95, "95人 / decided 分母（主口径）")
    out["v94_decided"] = analyze(OUT_DIR / "weighted_graph_94.json", BIN94, "94人去重 / decided 分母")
    out["v95_n"] = analyze(OUT_DIR / "weighted_graph_stage2ci.json", BIN95, "95人 / n 分母（复现二值图口径）")

    (OUT_DIR / "weighted_analysis.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    for k, v in out.items():
        print(f"\n===== {k} ({v['label']}) =====")
        print(f"edges={v['n_edges']} ring={v['n_ring_members']} "
              f"in_ring_edges={v['n_edges_in_ring']} out_ring_edges={v['n_edges_out_ring']}")
        print("buckets all   :", json.dumps(v["buckets_all"], ensure_ascii=False))
        print("buckets inring:", json.dumps(v["buckets_in_ring"], ensure_ascii=False))
        print("buckets outrng:", json.dumps(v["buckets_out_ring"], ensure_ascii=False))
        print(f"mean weight in_ring={v['mean_weight_in_ring']} out_ring={v['mean_weight_out_ring']}")
        print(f"triangles={v['n_triangles']} all_in_ring={v['n_triangles_all_in_ring']}")
        print("hardest tri:", json.dumps(v["hardest_triangles"][:3], ensure_ascii=False))
        print("occ top5:", json.dumps(v["ranked_by_weighted_occupancy"][:5], ensure_ascii=False))
        print("wcope top5:", json.dumps(v["ranked_by_weighted_copeland"][:5], ensure_ascii=False))
        print("pair_level:", json.dumps(v["pair_level"], ensure_ascii=False, indent=1))
        print("pair_level_ring:", json.dumps(v["pair_level_ring"], ensure_ascii=False, indent=1))
        if "ranking_identical" in v:
            print(f"ranking_identical={v['ranking_identical']} n_rank_changed={v['n_rank_changed']} "
                  f"spearman(bin_outd,wocc)={v.get('spearman_bin_outd_vs_weighted_occ')} "
                  f"spearman(bin_cop,wcope)={v.get('spearman_bin_copeland_vs_weighted_copeland')}")
        mb = {kk: {k2: v2 for k2, v2 in vv.items() if k2 != "out_edge_weights"}
              for kk, vv in v["mixed_bc"].items() if isinstance(vv, dict)}
        print("mixed:", json.dumps(mb, ensure_ascii=False, indent=1))
    print("\nWROTE", OUT_DIR / "weighted_analysis.json")


if __name__ == "__main__":
    main()
