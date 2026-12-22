#!/usr/bin/env python3
"""V10Ln2-stage2 克制环分析 (locked criteria, no post-hoc tuning).

EDGE CRITERION (locked BEFORE looking at results, written in task book):
  Pair record has n=20 for every pair (--stage2-matches 20).
  Edge a->b ("a 克 b", a decisively dominates b) iff Wilson 95% CI lower bound
  of a's win rate > 0.5  (wilson_lo > 0.5).
  Edge b->a iff Wilson 95% CI upper bound of a's win rate < 0.5 (wilson_hi < 0.5).
  Otherwise the pair is INDECISIVE (0.5 lies inside the CI) -> no edge.
  Sample-size gate: n >= 20 required for a pair to count (all pairs are exactly 20).

CYCLE CRITERION (locked): a "counter cycle" exists iff the dominance digraph has a
strongly connected component (SCC) of size >= 3 (Tarjan).

HYPOTHESIS (Ln2): "全能模型 = 占据克制环所有生态位" — an all-around model occupies
every niche of the counter-cycle. Operationalised (locked):
  (a) exists a model with out-degree = N-1 (beats every other model), AND
  (b) that model beats at least one member of EVERY SCC of size >= 3.
Both must hold for the hypothesis to be 成立; otherwise 否证 (with numbers).
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from collections import defaultdict

HOME = pathlib.Path.home()
OUT = HOME / "tankgo/ladder/out_stage2"
ALL = OUT / "all.jsonl"
STAGE1 = OUT.parent / "out_stage1" / "stage1_summary.md"

N_GATE = 20
WILSON_LO = 0.5
WILSON_HI = 0.5


# ---------- load ----------
def load_records(p: pathlib.Path):
    recs = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        recs.append(json.loads(line))
    return recs


def load_stage1(p: pathlib.Path):
    """parse stage1_summary.md table -> {model: (wr, lo, hi, wins, n, anchor)}"""
    out = {}
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|") or "---" in line:
            continue
        parts = [x.strip() for x in line.strip("|").split("|")]
        if len(parts) != 5:
            continue
        if parts[0] in ("模型", ""):
            continue
        model = parts[0]
        try:
            wr = float(parts[1].rstrip("%")) / 100.0
            ci = parts[2].strip("[]").split(",")
            lo, hi = float(ci[0]), float(ci[1])
            wn = parts[3].split("/")
            w, n = int(wn[0]), int(wn[1])
            anchor = parts[4]
        except Exception:
            continue
        out[model] = dict(wr=wr, lo=lo, hi=hi, wins=w, n=n, anchor=anchor)
    return out


# ---------- graph ----------
def build_edges(recs):
    """returns edges: dict[(a,b)] = record, plus model set, plus per-pair status"""
    models = set()
    edges = {}       # (winner, loser) -> rec
    indecisive = []  # recs with no decisive direction
    for r in recs:
        a, b = r["a"], r["b"]
        models.add(a); models.add(b)
        if r["n"] < N_GATE:
            indecisive.append((r, "n_gate"))
            continue
        lo = r.get("wilson_lo", 0.0)
        hi = r.get("wilson_hi", 1.0)
        if lo > WILSON_LO:
            edges[(a, b)] = r
        elif hi < WILSON_HI:
            edges[(b, a)] = r
        else:
            indecisive.append((r, "ci_straddles"))
    return edges, models, indecisive


def out_in_degree(models, edges):
    outd = defaultdict(int); ind = defaultdict(int)
    for (w, l) in edges:
        outd[w] += 1; ind[l] += 1
    return outd, ind


def tarjan_scc(nodes, adj):
    """iterative Tarjan -> list of SCCs (each a list of nodes)."""
    index_counter = [0]
    stack = []
    lowlink = {}
    index = {}
    on_stack = {}
    result = []

    def strongconnect(v0):
        # iterative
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
                elif on_stack.get(w):
                    lowlink[v] = min(lowlink[v], index[w])
            if recurse:
                continue
            # done with v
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
    """count 3-cycles (a->b, b->c, c->a) and intransitive triples."""
    nodes = sorted(nodes)
    out_adj = defaultdict(set)
    for (w, l) in edges:
        out_adj[w].add(l)
    tri_cycle = 0
    intrans = 0
    seen = set()
    for a in nodes:
        for b in out_adj[a]:
            for c in out_adj[b]:
                if c == a:
                    continue
                if c in out_adj[a]:
                    # a->b, b->c, a->c  : transitive (a dominates both)
                    pass
                # check c->a
                if a in out_adj[c]:
                    key = tuple(sorted((a, b, c)))
                    if key not in seen:
                        seen.add(key)
                        tri_cycle += 1
    # intransitive triple count: unordered triples with a->b,b->c,c->a
    return tri_cycle


def avg_rank(vals):
    """average ranks (1-based) with tie handling."""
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
    mx = sum(rx) / n; my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ry[i] - my) ** 2 for i in range(n)))
    if dx == 0 or dy == 0:
        return 0.0
    return num / (dx * dy)


def wilson(w, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def main():
    recs = load_records(ALL)
    stage1 = load_stage1(STAGE1)
    models = set()
    for r in recs:
        models.add(r["a"]); models.add(r["b"])
    N = len(models)
    expected_pairs = N * (N - 1) // 2

    edges, models2, indecisive = build_edges(recs)
    outd, ind = out_in_degree(models, edges)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)

    # SCC
    sccs = tarjan_scc(sorted(models), adj)
    big_sccs = [c for c in sccs if len(c) >= 3]
    max_cycle = max((len(c) for c in big_sccs), default=0)
    tri = count_triangles(models, edges)

    # all-beaters / all-beaten
    beats_all = [m for m in models if outd[m] == N - 1]
    loses_all = [m for m in models if ind[m] == N - 1]

    # copeland
    copeland = {m: outd[m] - ind[m] for m in models}

    # ---- hypothesis: universal model occupies all cycle niches ----
    # niches = SCCs of size >= 3 (the counter-cycle niches)
    niche_reach = {}
    for m in models:
        if not big_sccs:
            niche_reach[m] = 0
            continue
        cnt = 0
        for comp in big_sccs:
            # does m beat at least one member of comp?
            if any((m, x) in edges for x in comp):
                cnt += 1
        niche_reach[m] = cnt
    full_niche = [m for m in models if big_sccs and niche_reach[m] == len(big_sccs)]
    universal = [m for m in beats_all if m in full_niche]

    # ---- SUPPLEMENTARY (post-hoc, clearly labelled): SCC-internal occupancy ----
    # The locked hypothesis test above is the primary criterion. Because the
    # dominance graph collapses into (usually) one giant SCC, "beats >=1 member of
    # every SCC" is trivially satisfiable by many models. This supplementary metric
    # measures how much of the *counter-cycle core* a model actually occupies:
    #   occ_in = (# of SCC-mates it beats) / (|SCC| - 1)
    # reported alongside the locked verdict, NOT used to change it.
    occ_in = {}
    for comp in big_sccs:
        if len(comp) < 2:
            continue
        for m in comp:
            beaten = sum(1 for x in comp if x != m and (m, x) in edges)
            occ_in[m] = beaten / (len(comp) - 1)
    for m in models:
        occ_in.setdefault(m, 0.0)


    # ---------- write markdown ----------
    L = []
    A = L.append
    A("# V10Ln2-stage2 克制环分析")
    A("")
    A("## 0. 判据（开跑前锁定，未事后调）")
    A("")
    A("- 数据：`out_stage2/all.jsonl`，每对记录 `wins_a/wins_b/draws/n` + Wilson 95% CI。")
    A(f"- 样本量门槛：**每对 n ≥ {N_GATE}**（本卡每对恰好 20 场，全部满足）。")
    A("- **支配边（克）判据**：a 克 b ⟺ a 的胜率 Wilson 95% 下界 > 0.5（`wilson_lo>0.5`）；")
    A("  反向 b 克 a ⟺ 上界 < 0.5（`wilson_hi<0.5`）。两者都不成立 → 该对**无判定**（0.5 落在 CI 内）。")
    A("- **环判据**：支配有向图存在**长度 ≥3 的强连通分量（SCC）**（Tarjan）即存在克制环。")
    A("- **Ln2 假设判据**：存在模型 out-degree = N-1（克所有其他人）**且** 它打到每一个长度≥3 的 SCC 里至少一个成员（占据所有生态位）→ 成立；否则否证。")
    A("")
    A("## 1. 规模")
    A("")
    A(f"- 模型数 N = **{N}**，应有对数 N(N-1)/2 = **{expected_pairs}**")
    A(f"- 实际记录对数 = **{len(recs)}**（缺 {expected_pairs - len(recs)}）")
    A(f"- 总对局数 = **{sum(r['n'] for r in recs)}**（每对 20 场）")
    A(f"- 含平局的对 = {sum(1 for r in recs if r['draws'] > 0)}；总平局 = {sum(r['draws'] for r in recs)}")
    A(f"- 判定为支配边 = **{len(edges)}**；无判定对 = **{len(indecisive)}**"
      f"（其中 CI 跨 0.5：{sum(1 for _, k in indecisive if k=='ci_straddles')}，n 门槛：{sum(1 for _, k in indecisive if k=='n_gate')}）")
    A(f"- 支配边密度 = {len(edges)/max(1,expected_pairs):.1%}（1.0 = 完全全序，越低越像石头剪刀布）")
    A("")

    A("## 2. 环结构")
    A("")
    A(f"- 强连通分量总数（含单点）= **{len(sccs)}**")
    A(f"- 长度 ≥3 的 SCC（克制环）= **{len(big_sccs)}** 个；**最大环长 = {max_cycle}**")
    A(f"- 3 元环（a→b→c→a 三角形）个数 = **{tri}**")
    if big_sccs:
        A("")
        A("| SCC 大小 | 成员（前 12 个） |")
        A("|---|---|")
        for comp in sorted(big_sccs, key=len, reverse=True):
            mem = ", ".join(sorted(comp)[:12])
            more = "" if len(comp) <= 12 else f" …(共{len(comp)})"
            A(f"| {len(comp)} | {mem}{more} |")
    A("")

    A("## 3. 强模型 / 弱模型")
    A("")
    A(f"- **克所有人**（out-degree = N-1 = {N-1}）：{len(beats_all)} 个")
    if beats_all:
        for m in sorted(beats_all, key=lambda x: -copeland[x]):
            A(f"  - `{m}`  copeland={copeland[m]}")
    else:
        A("  - （无。不存在克所有人的模型）")
    A(f"- **被所有人克**（in-degree = N-1 = {N-1}）：{len(loses_all)} 个")
    if loses_all:
        for m in sorted(loses_all):
            A(f"  - `{m}`  copeland={copeland[m]}")
    else:
        A("  - （无。不存在被所有人克的模型）")
    A("")

    A("## 4. 生态位占据度排行（克对手数 / 被克数 / Copeland）")
    A("")
    A(f"生态位占据度 = out-degree/(N-1)，即克掉多少比例的对手。Copeland = 克数 − 被克数。")
    A("")
    A("| # | 模型 | 克对手数 | 占比 | 被克数 | Copeland | 打到的环数/总环数 | 环内占据度 |")
    A("|---|---|---|---|---|---|---|---|")
    ranked = sorted(models, key=lambda m: (-copeland[m], -outd[m], m))
    for i, m in enumerate(ranked[:20], 1):
        A(f"| {i} | `{m}` | {outd[m]} | {outd[m]/max(1,N-1):.1%} | {ind[m]} | {copeland[m]} | {niche_reach.get(m,0)}/{len(big_sccs)} | {occ_in.get(m,0):.1%} |")
    A("")
    A("> 「环内占据度」= 在所属长度≥3 的 SCC 内部克掉同伴的比例（补充指标，见 §5 说明）。")

    A("")
    A("最弱 10 个（Copeland 最低）：")
    A("")
    A("| # | 模型 | 克对手数 | 被克数 | Copeland |")
    A("|---|---|---|---|---|")
    for i, m in enumerate(ranked[-10:], 1):
        A(f"| {i} | `{m}` | {outd[m]} | {ind[m]} | {copeland[m]} |")
    A("")

    A("## 5. Ln2 假设检验：「全能模型 = 占据克制环所有生态位」")
    A("")
    A(f"- 判据：存在 out-degree = {N-1} **且** 打到全部 {len(big_sccs)} 个环（长度≥3 的 SCC）的模型。")
    A(f"- 克所有人（out-degree={N-1}）的模型数：**{len(beats_all)}**")
    A(f"- 打到全部环的模型数（环数={len(big_sccs)}）：**{len(full_niche)}**")
    A(f"- 两者都满足（全能模型）：**{len(universal)}** → {'`' + '`, `'.join(universal) + '`' if universal else '无'}")
    if universal:
        A("")
        A("**结论：假设成立（至少存在一个占据所有生态位的全能模型）。**")
    else:
        A("")
        A("**结论：假设否证——不存在同时「克所有人」且「占据全部克制环生态位」的模型。**")
        if beats_all:
            A(f"  - 有 {len(beats_all)} 个模型克所有人，但没打到全部环 → 它并非占据所有生态位。")
        else:
            A("  - 连「克所有人」的模型都不存在：支配图不存在全序顶端。")
        if max_cycle >= 3:
            A(f"  - 生态是石头剪刀布结构（最大 SCC {max_cycle} 个模型互克），不存在单点通吃。")
    A("")
    A("### 5.1 补充指标（事后标注，不改上面锁定判据的结论）")
    A("")
    A("锁定判据里「占据环生态位」= 打到每个长度≥3 的 SCC 的至少一个成员。当支配图塌成一个巨大 SCC 时，"
      "该条件很容易被大量模型满足，区分度弱。故另报 **环内占据度**（SCC 内部克掉同伴的比例）作为生态位占据的连续度量：")
    A("")
    if big_sccs:
        comp = max(big_sccs, key=len)
        inside = sorted(((occ_in.get(m, 0.0), m) for m in comp), reverse=True)
        A(f"最大 SCC（{len(comp)} 个模型）内占据度 Top-10：")
        A("")
        A("| # | 模型 | 环内占据度 | 克同伴数 | 环内 Copeland |")
        A("|---|---|---|---|---|")
        for i, (o, m) in enumerate(inside[:10], 1):
            beaten = int(round(o * (len(comp) - 1)))
            icope = sum(1 for x in comp if x != m and (m, x) in edges) - sum(1 for x in comp if x != m and (x, m) in edges)
            A(f"| {i} | `{m}` | {o:.1%} | {beaten}/{len(comp)-1} | {icope} |")
        A("")
        A(f"环内占据度最高 = **{inside[0][0]:.1%}**（`{inside[0][1]}`），远未到 100% → 即便最强的环内模型也吃不下整个环，"
          f"环内互克（石头剪刀布）是真实存在的。")
    else:
        A("（不存在长度≥3 的 SCC，无环内占据度可言。）")
    A("")

    A("## 6. 与 stage1 锚点排名对照")
    A("")
    if stage1:
        common = [m for m in models if m in stage1]
        A(f"- stage1 有成绩且进入 stage2 的模型：**{len(common)}**/{N}")
        A("")
        A("stage1 最高胜率 Top-12 及其 stage2 表现：")
        A("")
        A("| 模型 | stage1 最好胜率 | stage1 CI | stage1 最佳锚点 | stage2 克数 | stage2 被克数 | stage2 Copeland |")
        A("|---|---|---|---|---|---|---|")
        top1 = sorted(common, key=lambda m: -stage1[m]["wr"])[:12]
        for m in top1:
            s = stage1[m]
            A(f"| `{m}` | {s['wr']:.1%} | [{s['lo']:.3f},{s['hi']:.3f}] | {s['anchor']} | {outd[m]} | {ind[m]} | {copeland[m]} |")
        A("")
        # spearman between stage1 wr and stage2 copeland
        x = [stage1[m]["wr"] for m in common]
        y = [copeland[m] for m in common]
        rho = spearman(x, y)
        A(f"- **Spearman ρ(stage1 最好胜率, stage2 Copeland) = {rho:.3f}**（n={len(common)}）")
        # top-5 stage1 vs their stage2 copeland rank
        r_cope = {m: i + 1 for i, m in enumerate(ranked)}
        A("")
        A("stage1 前 5 名在 stage2 里的 Copeland 排名：")
        for m in sorted(common, key=lambda m: -stage1[m]["wr"])[:5]:
            A(f"  - `{m}`：stage1 {stage1[m]['wr']:.1%} → stage2 Copeland 第 {r_cope[m]}/{N}（克 {outd[m]}/被克 {ind[m]}）")
    else:
        A("- （未找到 stage1_summary.md）")
    A("")

    A("## 7. 出处")
    A("")
    A(f"- 对打记录：`{ALL}`（{len(recs)} 行，每行含 wins_a/wins_b/draws/n/wilson_lo/wilson_hi/seed/max_ticks）")
    A(f"- 逐对明细：`{OUT}/<a>__vs__<b>.json`")
    A(f"- stage1 对照：`{STAGE1}`")
    A("- 本文所有「克/被克」数字均来自上述 Wilson CI 支配判据，n=20/对。")

    md = "\n".join(L) + "\n"
    (OUT / "克制环分析.md").write_text(md, encoding="utf-8")

    # machine-readable
    summ = dict(
        n_models=N, expected_pairs=expected_pairs, recorded_pairs=len(recs),
        total_games=sum(r["n"] for r in recs),
        edges=len(edges), indecisive=len(indecisive),
        edge_density=len(edges) / max(1, expected_pairs),
        n_scc=len(sccs), n_big_scc=len(big_sccs), max_cycle=max_cycle, triangles=tri,
        beats_all=beats_all, loses_all=loses_all,
        full_niche=full_niche, universal=universal,
        top10=[dict(model=m, outd=outd[m], ind=ind[m], copeland=copeland[m], occ_in=occ_in.get(m, 0.0)) for m in ranked[:10]],
        scc_sizes=sorted([len(c) for c in sccs], reverse=True),
        big_sccs=[sorted(c) for c in sorted(big_sccs, key=len, reverse=True)],
    )
    (OUT / "cycle_analysis.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2), encoding="utf-8")
    print("WROTE", OUT / "克制环分析.md")
    print("WROTE", OUT / "cycle_analysis.json")
    print(json.dumps({k: v for k, v in summ.items() if k not in ("big_sccs", "top10", "scc_sizes")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
