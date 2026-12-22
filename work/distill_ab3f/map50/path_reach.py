"""Next-step lead check (NOT the card's H1-H3 judgement): base-path connectivity.

The card's distance metrics are GLOBAL cell-wise dissimilarities. A layout could still
matter if it BLOCKS the walk from our spawn to the enemy base (HQ), because the only
winning mechanism observed is base_capture (占基地 3 tick -> instant win, GAME-RULES.md
line 105). Two variants:
  A) steel + brick both impassable (permanent obstacles only)
  B) steel impassable, brick destructible/passable
Also: number of distinct open routes, and the terrain along the shortest path.
"""
import json, os
from collections import deque, Counter
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
maps = json.load(open(os.path.join(HERE, 'maps.json'), encoding='utf-8'))
BS = maps[0]['board_size']
EMPTY, STEEL, BRICK, WATER = 0, 1, 2, 3

# GAME-RULES.md: 绿方(side0) HQ=(0,7), 橙方(side1) HQ=(14,7)
HQ = {0: (0, 7), 1: (14, 7)}
SPAWN = {0: [(1, 4), (1,  10)], 1: [(13, 10), (13, 4)]}

def bfs(grid, src, dst, passable):
    q = deque([src]); prev = {src: None}
    while q:
        x, y = q.popleft()
        if (x, y) == dst:
            path = []
            cur = (x, y)
            while cur is not None:
                path.append(cur); cur = prev[cur]
            return path[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < BS and 0 <= ny < BS):
                continue
            if (nx, ny) in prev:
                continue
            if not passable(grid[ny][nx]):
                continue
            prev[(nx, ny)] = (x, y); q.append((nx, ny))
    return None

def pass_strict(g):   # variant A: only empty/water passable
    return lambda v: v in (EMPTY, WATER)
def pass_brick(g):    # variant B: brick destructible -> passable
    return lambda v: v in (EMPTY, WATER, BRICK)

res = np.array([m['res_jsonl'] for m in maps])
isW, isL = res == 'W', res == 'L'
rows = []
for m in maps:
    g = m['grid']
    my = m['my_side']; enemy = 1 - my
    dst = HQ[enemy]
    r = dict(i=m['i'], res=m['res_jsonl'], my_side=my)
    for tag, pf in (('strict', pass_strict), ('brick', pass_brick)):
        best = None; ok = 0
        for s in SPAWN[my]:
            p = bfs(g, s, dst, pf(g))
            if p is not None:
                ok += 1
                if best is None or len(p) < len(best):
                    best = p
        r[tag + '_reachable'] = ok      # 0,1,2 of our two tanks can reach the enemy HQ
        r[tag + '_path_len'] = len(best) if best else None
    rows.append(r)

print('=== base-path connectivity (my spawn -> enemy HQ) ===')
for tag in ('strict', 'brick'):
    tab = Counter((r[tag + '_reachable'], r['res']) for r in rows)
    print(f'\n[{tag}] #tanks able to reach enemy HQ:')
    for k in sorted(set(r[tag + '_reachable'] for r in rows)):
        w = tab.get((k, 'W'), 0); l = tab.get((k, 'L'), 0)
        print(f'   reachable={k}: W={w} L={l}')
    reach = np.array([r[tag + '_reachable'] for r in rows], dtype=float)
    u, p = stats.mannwhitneyu(reach[isW], reach[isL], alternative='two-sided')
    print(f'   MWU W vs L: p={p:.4f} (mean W={reach[isW].mean():.3f} L={reach[isL].mean():.3f})')
    # binary: at least one tank can reach
    anyr = (reach >= 1).astype(int)
    ct = np.array([[int((anyr == 1)[isW].sum()), int((anyr == 1)[isL].sum())],
                   [int((anyr == 0)[isW].sum()), int((anyr == 0)[isL].sum())]])
    orr, pf_ = stats.fisher_exact(ct)
    print(f'   any-reachable table {ct.tolist()} fisher p={pf_:.4f} OR={orr:.3f}')
    # path length among reachable
    pl = np.array([r[tag + '_path_len'] if r[tag + '_path_len'] else np.nan for r in rows], dtype=float)
    m2 = ~np.isnan(pl)
    if m2.sum() > 5:
        u2, p2 = stats.mannwhitneyu(pl[m2 & isW], pl[m2 & isL], alternative='two-sided')
        print(f'   path length (reachable only): W mean={pl[m2&isW].mean():.2f} L mean={pl[m2&isL].mean():.2f} p={p2:.4f}')

# also: reachability of the CENTRE KOTH 3x3 (6..8,6..8)
KOTH = [(x, y) for x in range(6, 9) for y in range(6, 9)]
def koth_reach(m):
    g = m['grid']; my = m['my_side']
    cnt = 0
    for s in SPAWN[my]:
        for k in KOTH:
            if bfs(g, s, k, pass_brick(g)) is not None:
                cnt += 1; break
    return cnt
kr = np.array([koth_reach(m) for m in maps], dtype=float)
u3, p3 = stats.mannwhitneyu(kr[isW], kr[isL], alternative='two-sided')
print(f'\n[KOTH centre reachable from our spawn, brick-passable] W mean={kr[isW].mean():.3f} L mean={kr[isL].mean():.3f} p={p3:.4f}')

json.dump(dict(per_match=rows, koth_reachable=kr.tolist()),
          open(os.path.join(HERE, 'path_reach.json'), 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
print('\nwrote path_reach.json')
