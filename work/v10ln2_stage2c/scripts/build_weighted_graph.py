#!/usr/bin/env python3
"""V10Ln2-stage2c: 胜率加权克制图（只读复用 stage2/stage2b 已有对局记录）。

判据（阿哲 2026-12-22 写死，见 issues/V10Ln2-stage2c-weighted-graph-task.md）：
  - 边权重 weight = win_rate = W / decided，decided = W + L（平局剔出分母）
  - 只画显著边：Wilson 95% 下界 > 0.5
  - n >= 20（每对 20 场，全部满足）
  - 方向 = 胜者 -> 败者

口径版本（两个都要出，因为 stage2 的既有实现与任务书描述不一致，见报告 §2）：
  denom="decided" : 任务书口径 / Ln5b 口径（win_rate = W/(W+L)，CI 在 decided 上算）
  denom="n"       : stage2 既有实现口径（CI 在含平局的 n 上算），用于复现二值图边集

输入（只读）：
  work/v10ln2_stage2/all.jsonl   4371 对（94 人）
  work/v10ln2_stage2b/all.jsonl   94 对（mixed_bc 补赛）
输出：
  work/v10ln2_stage2c/weighted_graph.json        主图（95 人 / decided）
  work/v10ln2_stage2c/weighted_graph_94.json      94 人去重版 / decided
  work/v10ln2_stage2c/weighted_graph_stage2ci.json 95 人 / n 分母（复现二值图口径）
  work/v10ln2_stage2c/cross_validation.json      与二值图的逐条一致性验证
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[3]
WORK = ROOT / "work"
STAGE2_ALL = WORK / "v10ln2_stage2" / "all.jsonl"
STAGE2B_ALL = WORK / "v10ln2_stage2b" / "all.jsonl"
BINARY_JSON_94 = WORK / "v10ln2_stage2" / "cycle_analysis.json"
BINARY_JSON_95 = WORK / "v10ln2_stage2b" / "cycle_analysis_stage2b.json"
OUT_DIR = WORK / "v10ln2_stage2c"

N_GATE = 20
WILSON_LO = 0.5
WILSON_HI = 0.5
Z = 1.96
ALIAS = "tg__bc_best__68af96"
MIXED = "mixed_bc"


def wilson(w: int, n: int, z: float = Z):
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


def build_edges(recs, denom: str):
    """returns (edges, models, indecisive)

    edges: dict[(winner, loser)] = edge dict
    """
    edges: dict[tuple[str, str], dict] = {}
    models: set[str] = set()
    indecisive = []
    all_draw = []
    for r in recs:
        a, b = r["a"], r["b"]
        models.add(a)
        models.add(b)
        if r["n"] < N_GATE:
            indecisive.append({"a": a, "b": b, "reason": "n_gate"})
            continue
        w_a, w_b, d, n = r["wins_a"], r["wins_b"], r["draws"], r["n"]
        decided = w_a + w_b
        if decided == 0:
            # 全平局对：没有 decided 场次 -> 不存在"谁克谁"，weight 无定义。
            # 二值图（stage2 用 n 分母）会把这种对记成一条边（a 的 wilson_hi=0.161<0.5）。
            # 这是加权图与二值图唯一的系统性差异，单列统计。
            all_draw.append({"a": a, "b": b, "n": n, "draws": d,
                             "wilson_lo_stored": r.get("wilson_lo"),
                             "wilson_hi_stored": r.get("wilson_hi")})
            continue
        # CI 分母：decided（任务书/Ln5b 口径）或 n（stage2 既有实现，含平局）
        # 权重口径统一：weight = win_rate = W / decided（平局剔出分母）——两个变体同义
        ci_n = n if denom == "n" else decided
        lo_a, hi_a = wilson(w_a, ci_n)
        if lo_a > WILSON_LO:
            winner, loser = a, b
            w, l = w_a, w_b
            wr = w_a / decided
            lo, hi = lo_a, hi_a
        elif hi_a < WILSON_HI:
            winner, loser = b, a
            w, l = w_b, w_a
            wr = w_b / decided
            lo, hi = 1.0 - hi_a, 1.0 - lo_a
        else:
            indecisive.append({"a": a, "b": b, "reason": "ci_straddles"})
            continue
        edges[(winner, loser)] = {
            "winner": winner,
            "loser": loser,
            "n": n,
            "w": w,
            "d": d,
            "l": l,
            "decided": decided,
            "win_rate": wr,
            "wilson_lo": lo,
            "wilson_hi": hi,
            "weight": wr,
            "win_rate_n_incl_draws": w / n,
            "ci_denominator": "n" if denom == "n" else "decided",
            "winner_sha12": r.get(f"{'a' if winner == a else 'b'}_sha12"),
            "loser_sha12": r.get(f"{'b' if winner == a else 'a'}_sha12"),
            "source_a": a,
            "source_b": b,
        }
    return edges, models, indecisive, all_draw


def tarjan_scc(nodes, adj):
    index_counter = [0]
    stack: list[str] = []
    lowlink: dict[str, float] = {}
    index: dict[str, int] = {}
    on_stack: dict[str, bool] = {}
    result = []

    def strongconnect(v0):
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = index_counter[0]
                lowlink[v] = index_counter[0]
                index_counter[0] += 1
                stack.append(v)
                on_stack[v] = True
            recurse = False
            nbrs = adj.get(v, [])
            for i in range(pi, len(nbrs)):
                w = nbrs[i]
                if w not in index:
                    work[-1] = (v, i + 1)
                    work.append((w, 0))
                    recurse = True
                    break
                if on_stack.get(w):
                    lowlink[v] = min(lowlink[v], index[w])
            if recurse:
                continue
            if lowlink[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack[w] = False
                    comp.append(w)
                    if w == v:
                        break
                result.append(comp)
            work.pop()
            if work:
                pv, ppi = work[-1]
                lowlink[pv] = min(lowlink[pv], lowlink[v])

    for n in nodes:
        if n not in index:
            strongconnect(n)
    return result


def count_triangles(nodes, edges):
    out_adj = defaultdict(set)
    for (w, l) in edges:
        out_adj[w].add(l)
    nodes = sorted(nodes)
    seen = set()
    tri = []
    for a in nodes:
        for b in out_adj[a]:
            for c in out_adj[b]:
                if c == a or c == b:
                    continue
                if a in out_adj[c]:
                    key = tuple(sorted((a, b, c)))
                    if key not in seen:
                        seen.add(key)
                        tri.append(key)
    return tri


def graph_stats(edges, models):
    outd = defaultdict(int)
    ind = defaultdict(int)
    adj = defaultdict(list)
    for (w, l) in edges:
        outd[w] += 1
        ind[l] += 1
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    return outd, ind, sccs, big, adj


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stage2 = load_records(STAGE2_ALL)
    stage2b = load_records(STAGE2B_ALL)
    merged = stage2 + stage2b

    variants = {
        "v95_decided": (merged, "decided", 95),
        "v94_decided": (stage2, "decided", 94),
        "v95_n": (merged, "n", 95),
        "v94_n": (stage2, "n", 94),
    }

    built = {}
    for name, (recs, denom, nmodels) in variants.items():
        edges, models, indec, alldraw = build_edges(recs, denom)
        outd, ind, sccs, big, adj = graph_stats(edges, models)
        tri = count_triangles(models, edges)
        built[name] = dict(
            recs=recs, denom=denom, edges=edges, models=models, indecisive=indec,
            all_draw=alldraw,
            outd=outd, ind=ind, sccs=sccs, big=big, tri=tri, adj=adj,
        )
        print(f"[{name}] models={len(models)} pairs={len(recs)} edges={len(edges)} "
              f"indecisive={len(indec)} all_draw={len(alldraw)} scc={len(sccs)} big_scc={len(big)} "
              f"max_cycle={max((len(c) for c in big), default=0)} triangles={len(tri)}")

    # ---------- 一致性验证 ----------
    # 步骤 1：用 stage2 原始代码路径（直接读记录里已存的 wilson_lo/wilson_hi）
    #          重建二值边集，作为"二值图"的独立复刻。
    # 步骤 2：加权图边集与之逐条比 (winner, loser, n)。
    def binary_edges_from_stored(recs):
        E = {}
        for r in recs:
            if r["n"] < N_GATE:
                continue
            lo = r.get("wilson_lo", 0.0)
            hi = r.get("wilson_hi", 1.0)
            if lo > WILSON_LO:
                E[(r["a"], r["b"])] = r["n"]
            elif hi < WILSON_HI:
                E[(r["b"], r["a"])] = r["n"]
        return E

    bin94 = binary_edges_from_stored(stage2)
    bin95 = binary_edges_from_stored(merged)

    def unordered(E):
        return {tuple(sorted(k)) for k in E}

    cross = {}
    for name, binjson, binE, expect_edges in (
        ("v94_n", BINARY_JSON_94, bin94, 2035),
        ("v95_n", BINARY_JSON_95, bin95, 2117),
    ):
        b = built[name]
        edges = b["edges"]
        bj = json.loads(binjson.read_text(encoding="utf-8"))
        wE = {k: v["n"] for k, v in edges.items()}
        only_bin = sorted(unordered(binE) - unordered(wE))
        only_w = sorted(unordered(wE) - unordered(binE))
        n_mismatch = [[k[0], k[1], binE[k], wE[k]] for k in set(binE) & set(wE) if binE[k] != wE[k]]
        alldraw = {tuple(sorted((x["a"], x["b"]))) for x in b["all_draw"]}

        entry = {
            "binary_source": str(binjson),
            "binary_edge_set_rebuilt_from_stored_wilson": len(binE),
            "weighted_edges": len(wE),
            "edges_in_binary_doc": expect_edges,
            "edge_count_matches_doc": len(binE) == expect_edges,
            "edge_set_identical_unordered": unordered(binE) == unordered(wE),
            "edges_only_in_binary": [list(k) for k in only_bin],
            "edges_only_in_weighted": [list(k) for k in only_w],
            "n_field_mismatches": n_mismatch,
            "all_draw_pairs_excluded_from_weighted": b["all_draw"],
            "n_all_draw": len(alldraw),
            "only_in_binary_fully_explained_by_all_draw": set(only_bin) == alldraw,
            "explanation": (
                "二值图（stage2 用含平局的 n 算 Wilson CI）把 decided=0 的全平局对"
                "（0胜0负20平）也算成一条支配边；加权图的 weight = W/decided 对这些对无定义，"
                "故剔除。除此之外两版边集逐条完全一致。"),
            "triangles_recomputed": len(b["tri"]),
            "triangles_binary": bj["triangles"],
            "scc_sizes_recomputed": sorted((len(c) for c in b["sccs"]), reverse=True),
            "scc_sizes_binary": bj["scc_sizes"],
            "max_cycle_recomputed": max((len(c) for c in b["big"]), default=0),
            "max_cycle_binary": bj["max_cycle"],
        }
        # 与二值 doc 的 outd/ind/copeland 逐模型比对（doc 有的字段才比）
        if "outd" in bj:
            bin_outd, bin_ind, bin_cop = bj["outd"], bj["ind"], bj["copeland"]
            entry["outd_mismatches"] = {m: [b["outd"].get(m, 0), bin_outd.get(m, 0)]
                                        for m in sorted(set(b["outd"]) | set(bin_outd))
                                        if b["outd"].get(m, 0) != bin_outd.get(m, 0)}
            entry["ind_mismatches"] = {m: [b["ind"].get(m, 0), bin_ind.get(m, 0)]
                                       for m in sorted(set(b["ind"]) | set(bin_ind))
                                       if b["ind"].get(m, 0) != bin_ind.get(m, 0)}
            entry["copeland_match"] = all(b["outd"].get(m, 0) - b["ind"].get(m, 0) == bin_cop.get(m, 0)
                                          for m in set(bin_cop))
        else:
            # 94 人 doc 只有 top10 带 outd/ind
            mism = []
            for row in bj["top10"]:
                m = row["model"]
                if b["outd"].get(m, 0) != row["outd"] or b["ind"].get(m, 0) != row["ind"]:
                    mism.append([m, b["outd"].get(m, 0), row["outd"], b["ind"].get(m, 0), row["ind"]])
            entry["top10_outd_ind_mismatches"] = mism
        cross[name] = entry
        print(f"[cross {name}] binary_edges={len(binE)} weighted_edges={len(wE)} "
              f"only_in_binary={len(only_bin)} only_in_weighted={len(only_w)} "
              f"all_draw_explains_diff={entry['only_in_binary_fully_explained_by_all_draw']} "
              f"tri={len(b['tri'])}(doc {bj['triangles']}) "
              f"max_cycle={entry['max_cycle_recomputed']}(doc {bj['max_cycle']}) "
              f"scc_sizes_equal={entry['scc_sizes_recomputed']==bj['scc_sizes']}")

    # ---------- decided vs n 口径差异（边集对称差） ----------
    def diff_report(a, b):
        ea, eb = built[a]["edges"], built[b]["edges"]
        only_a = sorted(set(ea) - set(eb))
        only_b = sorted(set(eb) - set(ea))
        same_w = sum(1 for k in set(ea) & set(eb) if abs(ea[k]["win_rate"] - eb[k]["win_rate"]) < 1e-12)
        return {
            "only_in_" + a: [[k[0], k[1], ea[k]["win_rate"]] for k in only_a],
            "only_in_" + b: [[k[0], k[1], eb[k]["win_rate"]] for k in only_b],
            "n_only_a": len(only_a),
            "n_only_b": len(only_b),
            "shared": len(set(ea) & set(eb)),
            "shared_same_win_rate": same_w,
            "shared_diff_win_rate": len(set(ea) & set(eb)) - same_w,
        }

    diff_95 = diff_report("v95_n", "v95_decided")
    diff_94 = diff_report("v94_n", "v94_decided")
    diff_94_95 = diff_report("v94_decided", "v95_decided")

    cross["denominator_diff_95"] = diff_95
    cross["denominator_diff_94"] = diff_94
    cross["version_diff_94_vs_95_decided"] = diff_94_95
    # 别名 vs mixed_bc 单元
    alias_cells = [e for e in built["v95_decided"]["edges"].values()
                   if MIXED in (e["winner"], e["loser"]) or ALIAS in (e["winner"], e["loser"])]
    cross["mixed_alias_cells"] = [
        {k: e[k] for k in ("winner", "loser", "n", "w", "d", "l", "decided", "win_rate",
                           "wilson_lo", "wilson_hi", "weight")} for e in alias_cells]

    (OUT_DIR / "cross_validation.json").write_text(
        json.dumps(cross, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 写加权图 json ----------
    def dump(name, filename, extra=None):
        b = built[name]
        edges = [b["edges"][k] for k in sorted(b["edges"])]
        meta = {
            "variant": name,
            "denominator": b["denom"],
            "criteria": {
                "weight": "win_rate",
                "weight_definition": "win_rate = W / decided, decided = W + L (draws excluded)",
                "min_n": N_GATE,
                "wilson_z": Z,
                "edge_rule": "wilson_lo > 0.5 (winner -> loser)",
            },
            "n_models": len(b["models"]),
            "models": sorted(b["models"]),
            "n_pairs": len(b["recs"]),
            "n_edges": len(edges),
            "n_indecisive": len(b["indecisive"]),
            "n_all_draw_pairs": len(b["all_draw"]),
            "n_scc": len(b["sccs"]),
            "n_big_scc": len(b["big"]),
            "max_cycle": max((len(c) for c in b["big"]), default=0),
            "n_triangles": len(b["tri"]),
            "big_scc_members": [sorted(c) for c in sorted(b["big"], key=len, reverse=True)],
            "sources": [str(STAGE2_ALL), str(STAGE2B_ALL)],
        }
        if extra:
            meta.update(extra)
        (OUT_DIR / filename).write_text(
            json.dumps({"meta": meta, "edges": edges}, ensure_ascii=False, indent=2),
            encoding="utf-8")
        print("WROTE", OUT_DIR / filename, "edges", len(edges))

    dump("v95_decided", "weighted_graph.json")
    dump("v94_decided", "weighted_graph_94.json")
    dump("v95_n", "weighted_graph_stage2ci.json")


if __name__ == "__main__":
    main()
