#!/usr/bin/env python3
"""V10Ln2-stage2b: 合并口径核对 + 95 人克制环重算。

判据完全复用 stage2 的锁定判据（不改）：
  支配边 a→b ⟺ wilson_lo > 0.5 ; b→a ⟺ wilson_hi < 0.5 ; 否则无判定
  n ≥ 20 门槛
  环 = 长度 ≥3 的 SCC (Tarjan)
  全能 = out-degree = N-1 且打到每个 ≥3 SCC 至少一员

产出：克制环分析-补mixed.md + cycle_analysis_stage2b.json
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from collections import defaultdict

LADDER = pathlib.Path.home() / "tankgo/ladder"
STAGE2_ALL = LADDER / "out_stage2" / "all.jsonl"
STAGE2B_ALL = LADDER / "out_stage2b" / "all.jsonl"
STAGE1_MD = LADDER / "out_stage1" / "stage1_summary.md"
OUT_DIR = LADDER / "out_stage2b"

N_GATE = 20
WILSON_LO = 0.5
WILSON_HI = 0.5

MIXED = "mixed_bc"
ALIAS = "tg__bc_best__68af96"


def load_records(p):
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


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
            lo, hi = float(ci[0]), float(ci[1])
            wn = parts[3].split("/")
            w, n = int(wn[0]), int(wn[1])
            anchor = parts[4]
        except Exception:
            continue
        out[parts[0]] = dict(wr=wr, lo=lo, hi=hi, wins=w, n=n, anchor=anchor)
    return out


def build_edges(recs):
    edges, models, indecisive = {}, set(), []
    for r in recs:
        a, b = r["a"], r["b"]
        models.add(a); models.add(b)
        if r["n"] < N_GATE:
            indecisive.append((r, "n_gate")); continue
        lo = r.get("wilson_lo", 0.0); hi = r.get("wilson_hi", 1.0)
        if lo > WILSON_LO:
            edges[(a, b)] = r
        elif hi < WILSON_HI:
            edges[(b, a)] = r
        else:
            indecisive.append((r, "ci_straddles"))
    return edges, models, indecisive


def out_in_degree(models, edges):
    outd, ind = defaultdict(int), defaultdict(int)
    for (w, l) in edges:
        outd[w] += 1; ind[l] += 1
    return outd, ind


def tarjan_scc(nodes, adj):
    index_counter = [0]; stack = []; lowlink = {}; index = {}; on_stack = {}
    result = []

    def strongconnect(v0):
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = lowlink[v] = index_counter[0]; index_counter[0] += 1
                stack.append(v); on_stack[v] = True
            recurse = False
            nbrs = adj.get(v, [])
            for i in range(pi, len(nbrs)):
                w = nbrs[i]
                if w not in index:
                    work[-1] = (v, i + 1); work.append((w, 0)); recurse = True; break
                elif on_stack.get(w):
                    lowlink[v] = min(lowlink[v], index[w])
            if recurse:
                continue
            if lowlink[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop(); on_stack[w] = False; comp.append(w)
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
    nodes = sorted(nodes); tri = 0; seen = set()
    for a in nodes:
        for b in out_adj[a]:
            for c in out_adj[b]:
                if c == a:
                    continue
                if a in out_adj[c]:
                    key = tuple(sorted((a, b, c)))
                    if key not in seen:
                        seen.add(key); tri += 1
    return tri


def avg_rank(vals):
    idx = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals); i = 0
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
    n = len(x); mx = sum(rx) / n; my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ry[i] - my) ** 2 for i in range(n)))
    return 0.0 if dx == 0 or dy == 0 else num / (dx * dy)


def wilson(w, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = w / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)


def analyze(recs, stage1, title, subtitle, out_md, out_json):
    edges, models, indecisive = build_edges(recs)
    N = len(models)
    expected_pairs = N * (N - 1) // 2
    outd, ind = out_in_degree(models, edges)
    adj = defaultdict(list)
    for (w, l) in edges:
        adj[w].append(l)
    sccs = tarjan_scc(sorted(models), adj)
    big_sccs = [c for c in sccs if len(c) >= 3]
    max_cycle = max((len(c) for c in big_sccs), default=0)
    tri = count_triangles(models, edges)
    beats_all = [m for m in models if outd[m] == N - 1]
    loses_all = [m for m in models if ind[m] == N - 1]
    copeland = {m: outd[m] - ind[m] for m in models}
    niche_reach = {}
    for m in models:
        cnt = 0
        for comp in big_sccs:
            if any((m, x) in edges for x in comp):
                cnt += 1
        niche_reach[m] = cnt
    full_niche = [m for m in models if big_sccs and niche_reach[m] == len(big_sccs)]
    universal = [m for m in beats_all if m in full_niche]
    occ_in = {}
    for comp in big_sccs:
        if len(comp) < 2:
            continue
        for m in comp:
            beaten = sum(1 for x in comp if x != m and (m, x) in edges)
            occ_in[m] = beaten / (len(comp) - 1)
    for m in models:
        occ_in.setdefault(m, 0.0)
    ranked = sorted(models, key=lambda m: (-copeland[m], -outd[m], m))
    r_cope = {m: i + 1 for i, m in enumerate(ranked)}

    # scc membership per model
    scc_of = {}
    for i, comp in enumerate(sorted(sccs, key=len, reverse=True)):
        for m in comp:
            scc_of[m] = i

    L = []; A = L.append
    A(f"# {title}")
    A(""); A(f"> {subtitle}"); A("")
    A("## 0. 判据（沿用 stage2 锁定判据，未事后调）")
    A("")
    A("- 支配边（克）判据：a 克 b ⟺ a 胜率 Wilson 95% 下界 > 0.5（`wilson_lo>0.5`）；")
    A("  反向 b 克 a ⟺ 上界 < 0.5（`wilson_hi<0.5`）。两者都不成立 → 该对无判定（CI 跨 0.5）。")
    A(f"- 样本量门槛：每对 n ≥ {N_GATE}。")
    A("- 环判据：支配有向图存在长度 ≥3 的强连通分量（SCC）即存在克制环。")
    A("- Ln2 假设判据：存在模型 out-degree = N-1（克所有其他人）且打到每一个长度≥3 的 SCC 里至少一个成员 → 成立；否则否证。")
    A("")
    A("## 1. 规模")
    A("")
    A(f"- 模型数 N = **{N}**，应有对数 N(N-1)/2 = **{expected_pairs}**")
    A(f"- 实际记录对数 = **{len(recs)}**（缺 {expected_pairs - len(recs)}）")
    A(f"- 总对局数 = **{sum(r['n'] for r in recs)}**")
    A(f"- 含平局的对 = {sum(1 for r in recs if r['draws'] > 0)}；总平局 = {sum(r['draws'] for r in recs)}")
    A(f"- 判定为支配边 = **{len(edges)}**；无判定对 = **{len(indecisive)}**"
      f"（CI 跨 0.5：{sum(1 for _, k in indecisive if k=='ci_straddles')}，n 门槛：{sum(1 for _, k in indecisive if k=='n_gate')}）")
    A(f"- 支配边密度 = {len(edges)/max(1,expected_pairs):.1%}")
    A("")
    A("## 2. 环结构")
    A("")
    A(f"- 强连通分量总数（含单点）= **{len(sccs)}**")
    A(f"- 长度 ≥3 的 SCC（克制环）= **{len(big_sccs)}** 个；**最大环长 = {max_cycle}**")
    A(f"- 3 元环（a→b→c→a）个数 = **{tri}**")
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
    for m in sorted(beats_all, key=lambda x: -copeland[x]):
        A(f"  - `{m}`  copeland={copeland[m]}")
    if not beats_all:
        A("  - （无。不存在克所有人的模型）")
    A(f"- **被所有人克**（in-degree = N-1 = {N-1}）：{len(loses_all)} 个")
    for m in sorted(loses_all):
        A(f"  - `{m}`  copeland={copeland[m]}")
    if not loses_all:
        A("  - （无。不存在被所有人克的模型）")
    A("")
    A("## 4. 生态位占据度排行（克对手数 / 被克数 / Copeland）")
    A("")
    A("生态位占据度 = out-degree/(N-1)；Copeland = 克数 − 被克数。")
    A("")
    A("| # | 模型 | 克对手数 | 占比 | 被克数 | Copeland | 打到的环数/总环数 | 环内占据度 |")
    A("|---|---|---|---|---|---|---|---|")
    for i, m in enumerate(ranked[:20], 1):
        A(f"| {i} | `{m}` | {outd[m]} | {outd[m]/max(1,N-1):.1%} | {ind[m]} | {copeland[m]} | "
          f"{niche_reach.get(m,0)}/{len(big_sccs)} | {occ_in.get(m,0):.1%} |")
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
    A(f"- 两者都满足（全能模型）：**{len(universal)}** → "
      + ("`" + "`, `".join(universal) + "`" if universal else "无"))
    A("")
    if universal:
        A("**结论：假设成立（存在占据所有生态位的全能模型）。**")
    else:
        A("**结论：假设否证——不存在同时「克所有人」且「占据全部克制环生态位」的模型。**")
        if beats_all:
            A(f"  - 有 {len(beats_all)} 个模型克所有人，但没打到全部环 → 并非占据所有生态位。")
        else:
            A("  - 连「克所有人」的模型都不存在：支配图不存在全序顶端。")
        if max_cycle >= 3:
            A(f"  - 生态是石头剪刀布结构（最大 SCC {max_cycle} 个模型互克），不存在单点通吃。")
    A("")
    A("### 5.1 补充指标（事后标注，不改上面锁定判据的结论）")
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
            icope = (sum(1 for x in comp if x != m and (m, x) in edges)
                     - sum(1 for x in comp if x != m and (x, m) in edges))
            A(f"| {i} | `{m}` | {o:.1%} | {beaten}/{len(comp)-1} | {icope} |")
        A("")
        A(f"环内占据度最高 = **{inside[0][0]:.1%}**（`{inside[0][1]}`）")
    else:
        A("（不存在长度≥3 的 SCC，无环内占据度可言。）")
    A("")
    A("## 6. 与 stage1 锚点排名对照")
    A("")
    if stage1:
        common = [m for m in models if m in stage1]
        A(f"- stage1 有成绩且进入本矩阵的模型：**{len(common)}**/{N}")
        A("")
        A("| 模型 | stage1 最好胜率 | stage1 CI | stage1 最佳锚点 | 克数 | 被克数 | Copeland |")
        A("|---|---|---|---|---|---|---|")
        top1 = sorted(common, key=lambda m: -stage1[m]["wr"])[:12]
        for m in top1:
            s = stage1[m]
            A(f"| `{m}` | {s['wr']:.1%} | [{s['lo']:.3f},{s['hi']:.3f}] | {s['anchor']} | "
              f"{outd[m]} | {ind[m]} | {copeland[m]} |")
        A("")
        x = [stage1[m]["wr"] for m in common]
        y = [copeland[m] for m in common]
        rho = spearman(x, y)
        A(f"- **Spearman ρ(stage1 最好胜率, Copeland) = {rho:.3f}**（n={len(common)}）")
        A("")
        A("stage1 前 5 名在本次矩阵里的 Copeland 排名：")
        for m in sorted(common, key=lambda m: -stage1[m]["wr"])[:5]:
            A(f"  - `{m}`：stage1 {stage1[m]['wr']:.1%} → Copeland 第 {r_cope[m]}/{N}"
              f"（克 {outd[m]}/被克 {ind[m]}）")
    else:
        A("- （未找到 stage1_summary.md）")
    A("")
    A("## 7. 出处")
    A("")
    A(f"- 对打记录：`{STAGE2_ALL}` + `{STAGE2B_ALL}`（合并 {len(recs)} 行）")
    A(f"- 逐对明细：`{LADDER}/out_stage2/<a>__vs__<b>.json`、`{LADDER}/out_stage2b/<a>__vs__<b>.json`")
    A(f"- stage1 对照：`{STAGE1_MD}`")
    A("- 本文所有「克/被克」数字均来自 Wilson CI 支配判据，n=20/对。")
    A("")

    pathlib.Path(out_md).write_text("\n".join(L) + "\n", encoding="utf-8")
    summ = dict(
        n_models=N, expected_pairs=expected_pairs, recorded_pairs=len(recs),
        total_games=sum(r["n"] for r in recs),
        edges=len(edges), indecisive=len(indecisive),
        edge_density=len(edges) / max(1, expected_pairs),
        n_scc=len(sccs), n_big_scc=len(big_sccs), max_cycle=max_cycle, triangles=tri,
        beats_all=beats_all, loses_all=loses_all,
        full_niche_count=len(full_niche), universal=universal,
        top20=[dict(model=m, outd=outd[m], ind=ind[m], copeland=copeland[m],
                    occ_in=occ_in.get(m, 0.0), scc=scc_of.get(m),
                    niche=niche_reach.get(m, 0)) for m in ranked[:20]],
        scc_sizes=sorted([len(c) for c in sccs], reverse=True),
        big_sccs=[sorted(c) for c in sorted(big_sccs, key=len, reverse=True)],
        copeland=copeland, outd=dict(outd), ind=dict(ind),
        occ_in=occ_in, scc_of=scc_of, niche_reach=niche_reach,
        spearman_stage1_copeland=rho if stage1 else None,
    )
    pathlib.Path(out_json).write_text(json.dumps(summ, ensure_ascii=False, indent=2), encoding="utf-8")
    return summ, dict(edges=edges, models=models, sccs=sccs, big_sccs=big_sccs,
                       outd=outd, ind=ind, copeland=copeland, occ_in=occ_in,
                       ranked=ranked, niche_reach=niche_reach, scc_of=scc_of)


def main():
    stage2 = load_records(STAGE2_ALL)
    stage2b = load_records(STAGE2B_ALL)
    stage1 = load_stage1(STAGE1_MD)

    # ---------- 合并口径核对 ----------
    print("=== 口径核对 ===")
    ok = True
    # 1) 每条记录口径
    bad = [r for r in stage2b if r["n"] != 20 or r["seed"] != 0 or r["max_ticks"] != 120]
    print(f"stage2b 记录 {len(stage2b)}；口径不符(n!=20/seed!=0/max_ticks!=120) = {len(bad)}")
    ok = ok and not bad
    # 2) sha
    shas = set()
    for r in stage2b:
        shas.add(r["a_sha12"]); shas.add(r["b_sha12"])
    mixed_sha = [s for s in shas if s == "68af967ebcca"]
    print(f"stage2b 涉及 sha 数 = {len(shas)}；含 68af967ebcca = {bool(mixed_sha)}")
    # 3) 别名逐对一致性：mixed_bc vs X 应与 stage2 中 别名 vs X 同 WDL
    #    （mixed_bc 与别名字节相同，且补赛按 matched 口径复刻了别名在 stage2 的 side 分配）
    def key2(r):
        return tuple(sorted((r["a"], r["b"])))
    s2u = {key2(r): r for r in stage2}
    same = diff = 0
    diffs = []
    for r in stage2b:
        k = key2(r)
        if k in s2u:
            o = s2u[k]
            if (r["wins_a"], r["wins_b"], r["draws"]) == (o["wins_a"], o["wins_b"], o["draws"]):
                same += 1
            else:
                diff += 1
                diffs.append((k, o, r))
    print(f"与 stage2 重叠的 {same+diff} 对：WDL 完全一致 = {same}，不一致 = {diff}")
    if diffs:
        for k, o, r in diffs[:10]:
            print(f"  DIFF {k}: stage2 {o['wins_a']}/{o['wins_b']}/{o['draws']} "
                  f"vs stage2b {r['wins_a']}/{r['wins_b']}/{r['draws']}")
    ok = ok and diff == 0

    # 4) 合并后无重复对
    merged = stage2 + stage2b
    keys = [key2(r) for r in merged]
    print(f"合并后记录 {len(merged)}；唯一无序对 {len(set(keys))}")
    ok = ok and len(set(keys)) == len(merged)

    if not ok:
        print("!! 口径核对未通过，仍继续分析（结果如实标注）")

    # ---------- 95 人重算 ----------
    print("\n=== 95 人重算 ===")
    summ, ctx = analyze(
        merged, stage1,
        "V10Ln2-stage2b 克制环分析（补 mixed_bc，95 人）",
        f"数据 = stage2 {len(stage2)} 对 + stage2b 补赛 {len(stage2b)} 对 = {len(merged)} 对；"
        "判据沿用 stage2 §0 锁定判据，未事后调。",
        OUT_DIR / "克制环分析-补mixed.md",
        OUT_DIR / "cycle_analysis_stage2b.json",
    )
    print(json.dumps({k: v for k, v in summ.items()
                      if k not in ("big_sccs", "top20", "scc_sizes", "copeland", "outd", "ind")},
                     ensure_ascii=False, indent=2))

    # ---------- mixed_bc 专项 ----------
    print("\n=== mixed_bc 专项 ===")
    m = MIXED
    print(f"克 {summ['outd'].get(m)} / 被克 {summ['ind'].get(m)} / "
          f"Copeland {summ['copeland'].get(m)} / 环内占据度 {summ['occ_in'].get(m,0):.1%} "
          f"(SCC index {summ['scc_of'].get(m)})")
    print(f"别名 {ALIAS}: 克 {summ['outd'].get(ALIAS)} / 被克 {summ['ind'].get(ALIAS)} / "
          f"Copeland {summ['copeland'].get(ALIAS)}")
    # 与 ab3f_distill_bc 对比
    for other in ("ab3f_distill_bc",):
        if other in summ["copeland"]:
            print(f"{other}: 克 {summ['outd'][other]} / 被克 {summ['ind'][other]} / "
                  f"Copeland {summ['copeland'][other]}")
    # mixed_bc vs ab3f_distill_bc 直接对局
    for r in stage2b:
        if ALIAS in (r["a"], r["b"]) and other in (r["a"], r["b"]):
            print(f"直接对局 {r['a']} vs {r['b']}: {r['wins_a']}/{r['wins_b']}/{r['draws']} "
                  f"n={r['n']} CI=[{r['wilson_lo']:.3f},{r['wilson_hi']:.3f}]")


if __name__ == "__main__":
    main()
