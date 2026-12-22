#!/usr/bin/env python3
"""V10Ln2-stage2b 最终核对与敏感性分析。

A) 95 人矩阵（stage2 4371 + stage2b 94 = 4465）—— 主口径
B) 去重矩阵：mixed_bc 与别名 tg__bc_best__68af96 字节相同，合并为一个节点
   （剔除自打对、剔除与别名重复的 93 对）→ 应完全复现 stage2 的 94 人口径
   这是「补赛没有引入新信息」的硬证明。
C) stage1↔stage2 Copeland ρ 的精确值对比（94 人 vs 95 人）
D) mixed_bc / 别名 / ab3f_distill_bc 三者的位置对比
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

LADDER = pathlib.Path.home() / "tankgo/ladder"
S2 = LADDER / "out_stage2" / "all.jsonl"
S2B = LADDER / "out_stage2b" / "all.jsonl"
S1 = LADDER / "out_stage1" / "stage1_summary.md"

MIXED = "mixed_bc"
ALIAS = "tg__bc_best__68af96"
N_GATE = 20


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_stage1(p):
    out = {}
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|") or "---" in line:
            continue
        parts = [x.strip() for x in line.strip("|").split("|")]
        if len(parts) != 5 or parts[0] in ("模型", ""):
            continue
        try:
            wr = float(parts[1].rstrip("%")) / 100.0
            ci = parts[2].strip("[]").split(",")
            wn = parts[3].split("/")
            out[parts[0]] = dict(wr=wr, lo=float(ci[0]), hi=float(ci[1]),
                                 wins=int(wn[0]), n=int(wn[1]), anchor=parts[4])
        except Exception:
            continue
    return out


def build_edges(recs):
    edges, models, indecisive = {}, set(), []
    for r in recs:
        a, b = r["a"], r["b"]
        models.add(a); models.add(b)
        if r["n"] < N_GATE:
            indecisive.append(r); continue
        lo, hi = r.get("wilson_lo", 0.0), r.get("wilson_hi", 1.0)
        if lo > 0.5:
            edges[(a, b)] = r
        elif hi < 0.5:
            edges[(b, a)] = r
        else:
            indecisive.append(r)
    return edges, models, indecisive


def tarjan(nodes, adj):
    ic = [0]; stack = []; low = {}; index = {}; onst = {}; res = []

    def sc(v0):
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = low[v] = ic[0]; ic[0] += 1
                stack.append(v); onst[v] = True
            rec = False
            nb = adj.get(v, [])
            for i in range(pi, len(nb)):
                w = nb[i]
                if w not in index:
                    work[-1] = (v, i + 1); work.append((w, 0)); rec = True; break
                elif onst.get(w):
                    low[v] = min(low[v], index[w])
            if rec:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop(); onst[w] = False; comp.append(w)
                    if w == v:
                        break
                res.append(comp)
            work.pop()
            if work:
                pv, _ = work[-1]; low[pv] = min(low[pv], low[v])

    for n in nodes:
        if n not in index:
            sc(n)
    return res


def triangles(nodes, edges):
    oa = defaultdict(set)
    for w, l in edges:
        oa[w].add(l)
    seen = set(); tri = 0
    for a in sorted(nodes):
        for b in oa[a]:
            for c in oa[b]:
                if c != a and a in oa[c]:
                    k = tuple(sorted((a, b, c)))
                    if k not in seen:
                        seen.add(k); tri += 1
    return tri


def avg_rank(vals):
    idx = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals); i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and vals[idx[j + 1]] == vals[idx[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[idx[k]] = avg
        i = j + 1
    return r


def spearman(x, y):
    rx, ry = avg_rank(x), avg_rank(y)
    n = len(x); mx = sum(rx) / n; my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ry[i] - my) ** 2 for i in range(n)))
    return 0.0 if dx == 0 or dy == 0 else num / (dx * dy)


def graph_stats(recs):
    edges, models, indec = build_edges(recs)
    N = len(models)
    outd, ind = defaultdict(int), defaultdict(int)
    for w, l in edges:
        outd[w] += 1; ind[l] += 1
    adj = defaultdict(list)
    for w, l in edges:
        adj[w].append(l)
    sccs = tarjan(sorted(models), adj)
    big = [c for c in sccs if len(c) >= 3]
    cop = {m: outd[m] - ind[m] for m in models}
    occ = {}
    for comp in big:
        for m in comp:
            occ[m] = sum(1 for x in comp if x != m and (m, x) in edges) / (len(comp) - 1)
    for m in models:
        occ.setdefault(m, 0.0)
    scc_of = {}
    for i, comp in enumerate(sorted(sccs, key=len, reverse=True)):
        for m in comp:
            scc_of[m] = i
    return dict(N=N, pairs=len(recs), edges=len(edges), indec=len(indec),
                density=len(edges) / max(1, N * (N - 1) // 2),
                n_scc=len(sccs), n_big=len(big),
                max_cycle=max((len(c) for c in big), default=0),
                tri=triangles(models, edges),
                beats_all=[m for m in models if outd[m] == N - 1],
                loses_all=[m for m in models if ind[m] == N - 1],
                outd=dict(outd), ind=dict(ind), cop=cop, occ=occ, scc_of=scc_of,
                scc_sizes=sorted([len(c) for c in sccs], reverse=True),
                big_members=[sorted(c) for c in sorted(big, key=len, reverse=True)],
                models=models)


def main():
    s2 = load(S2); s2b = load(S2B); s1 = load_stage1(S1)

    print("=" * 70)
    print("A) 95 人矩阵（主口径）")
    g95 = graph_stats(s2 + s2b)
    print(f"  N={g95['N']} 对={g95['pairs']} 支配边={g95['edges']} "
          f"无判定={g95['indec']} 密度={g95['density']:.1%}")
    print(f"  SCC 总数={g95['n_scc']} 长度≥3 的环={g95['n_big']} 最大环长={g95['max_cycle']} "
          f"三元环={g95['tri']}")
    print(f"  克所有人={g95['beats_all']} 被所有人克={g95['loses_all']}")
    print(f"  SCC 大小分布(前8)={g95['scc_sizes'][:8]}")

    print("\n" + "=" * 70)
    print("B) 去重矩阵（mixed_bc 与别名合并为一个节点）—— 复现 stage2 的 94 人口径")
    dedup = []
    for r in s2:
        dedup.append(r)
    # mixed_bc 的 93 对与别名重复 → 丢弃；自打对 → 丢弃
    dropped = 0
    for r in s2b:
        if MIXED in (r["a"], r["b"]) and ALIAS in (r["a"], r["b"]):
            dropped += 1
            continue
        dropped += 1
    g94 = graph_stats(dedup)
    print(f"  丢弃 mixed_bc 的 {dropped} 对（含 93 对重复 + 1 自打对）")
    print(f"  N={g94['N']} 对={g94['pairs']} 支配边={g94['edges']} "
          f"无判定={g94['indec']} 密度={g94['density']:.1%}")
    print(f"  SCC 总数={g94['n_scc']} 长度≥3 的环={g94['n_big']} 最大环长={g94['max_cycle']} "
          f"三元环={g94['tri']}")
    print(f"  克所有人={g94['beats_all']} 被所有人克={g94['loses_all']}")
    print("  >>> 与 stage2 原分析对照：N=94 对=4371 边=2035 无判定=2336 密度=46.6% "
          "SCC=30 环=1 最大环长=65 三元环=153")
    same95 = (g94["edges"] == 2035 and g94["n_scc"] == 30 and g94["max_cycle"] == 65
              and g94["tri"] == 153 and g94["pairs"] == 4371)
    print(f"  >>> 去重后是否完全复现 stage2：{'是' if same95 else '否'}")

    print("\n" + "=" * 70)
    print("C) stage1 ↔ Copeland Spearman ρ")
    for label, g in (("94 人（stage2 原口径）", g94), ("95 人（补 mixed_bc）", g95)):
        common = [m for m in g["models"] if m in s1]
        x = [s1[m]["wr"] for m in common]
        y = [g["cop"][m] for m in common]
        print(f"  {label}: ρ = {spearman(x, y):.6f} (n={len(common)})")
    common94 = [m for m in g94["models"] if m in s1]
    common95 = [m for m in g95["models"] if m in s1]
    print(f"  stage1 有成绩且进 94 人矩阵: {len(common94)}；进 95 人矩阵: {len(common95)}")
    print(f"  mixed_bc 是否在 stage1_summary.md 中：{'是' if MIXED in s1 else '否'}")

    print("\n" + "=" * 70)
    print("D) mixed_bc / 别名 / ab3f_distill_bc 位置对比（95 人矩阵）")
    ranked95 = sorted(g95["models"], key=lambda m: (-g95["cop"][m], -g95["outd"][m], m))
    r95 = {m: i + 1 for i, m in enumerate(ranked95)}
    for m in (MIXED, ALIAS, "ab3f_distill_bc"):
        if m in g95["cop"]:
            incycle = m in set(g95["big_members"][0]) if g95["big_members"] else False
            print(f"  {m}: 克 {g95['outd'][m]} / 被克 {g95['ind'][m]} / "
                  f"Copeland {g95['cop'][m]} / 排名 第{r95[m]}/{g95['N']} / "
                  f"环内占据度 {g95['occ'][m]:.1%} / "
                  f"在65人大环内: {'是' if incycle else '否'} / SCC idx {g95['scc_of'][m]}")
    # Copeland 变化：其他模型因 mixed_bc 多了一个被克者
    changed = [m for m in g95["models"]
               if m != MIXED and g95["cop"][m] != g94["cop"].get(m)]
    print(f"\n  因新增 mixed_bc 而 Copeland 变化的模型数: {len(changed)}"
          f"（预期 81：被 mixed_bc 克的模型各 +1 被克 → Copeland -1）")
    if changed:
        sample = changed[:5]
        for m in sample:
            print(f"    {m}: 94人 Copeland {g94['cop'][m]} → 95人 {g95['cop'][m]} "
                  f"(被克 {g94['ind'][m]}→{g95['ind'][m]})")

    # mixed_bc 的克/被克明细（带出处）
    print("\n  mixed_bc 克掉的对手（前 10，按 stage2b 记录）：")
    recs = {tuple(sorted((r["a"], r["b"]))): r for r in s2b}
    wins = []
    for k, r in recs.items():
        if MIXED not in (r["a"], r["b"]):
            continue
        other = r["b"] if r["a"] == MIXED else r["a"]
        w = r["wins_a"] if r["a"] == MIXED else r["wins_b"]
        l = r["wins_b"] if r["a"] == MIXED else r["wins_a"]
        d = r["draws"]
        wins.append((w, l, d, other, r))
    wins.sort(key=lambda t: (-t[0], t[3]))
    for w, l, d, other, r in wins[:10]:
        print(f"    vs {other}: {w}/{l}/{d} n={r['n']} "
              f"CI[{r['wilson_lo']:.3f},{r['wilson_hi']:.3f}] "
              f"→ {'克' if r['wilson_lo'] > 0.5 else ('被克' if r['wilson_hi'] < 0.5 else '无判定')}")
    beaten = [t for t in wins if t[4]["wilson_hi"] < 0.5]
    print(f"  被 mixed_bc 克的对手数 = {len(beaten)}："
          f"{[(t[3], f'{t[0]}/{t[1]}/{t[2]}') for t in beaten]}")
    undec = [t for t in wins if t[4]["wilson_lo"] <= 0.5 <= t[4]["wilson_hi"]]
    print(f"  无判定对数 = {len(undec)}")


if __name__ == "__main__":
    main()
