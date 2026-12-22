"""Step 1: extract 50 maps from local replay JSON files (read-only, already downloaded).

Outputs work/distill_ab3f/map50/maps.json  (list of dicts, one per match)
"""
import json, os, hashlib, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
RAW = os.path.join(ROOT, 'work', 'distill_ab3f', 'newteacher50_raw.jsonl')
REPLAYS = os.path.join(ROOT, 'work', 'distill_ab3f', 'map50', 'replays')
OUT = os.path.join(ROOT, 'work', 'distill_ab3f', 'map50', 'maps.json')

MY_SHA = '69597231b61e5db4c2c6d0cfdf9dda35f869fd7805e4615e0257657f0bb7e383'

rows = [json.loads(l) for l in open(RAW, encoding='utf-8') if l.strip()]
out = []
fails = []
for r in rows:
    mid = r['match_id']
    p = os.path.join(REPLAYS, mid + '.json')
    if not os.path.exists(p):
        fails.append((mid, 'no file')); continue
    d = json.load(open(p, encoding='utf-8'))
    m = d['match']
    f0 = d['frames'][0]
    bs = f0['board_size']
    # typed grid: 0 empty, 1 steel, 2 brick, 3 water
    grid = [[0] * bs for _ in range(bs)]
    for x, y in f0.get('steel_walls') or []:
        grid[y][x] = 1
    for ent in f0.get('brick_walls') or []:
        x, y = ent[0], ent[1]
        grid[y][x] = 2
    for x, y in f0.get('water_tiles') or []:
        grid[y][x] = 3
    # cross-check walls == union of the three class lists
    wallset = {tuple(t) for t in f0.get('walls') or []}
    union = ({(x, y) for x, y in (f0.get('steel_walls') or [])} |
             {(e[0], e[1]) for e in (f0.get('brick_walls') or [])} |
             {(x, y) for x, y in (f0.get('water_tiles') or [])})
    # 180-degree rotational symmetry check on the typed grid
    sym_ok = all(grid[y][x] == grid[bs - 1 - y][bs - 1 - x]
                 for y in range(bs) for x in range(bs))
    # which side am I on?
    if m.get('home_model_sha256') == MY_SHA:
        my_team = 'home'
    elif m.get('away_model_sha256') == MY_SHA:
        my_team = 'away'
    else:
        my_team = None
    # NB: match['score'] is indexed by PHYSICAL side [side0, side1], not [home, away].
    #     The home team's physical side is match['home_side']. home_score/away_score are
    #     team-indexed and consistent with that. Verified against jsonl res: 50/50.
    if my_team == 'home':
        my_score = m.get('home_score')
        op_score = m.get('away_score')
        my_side = m.get('home_side')
    elif my_team == 'away':
        my_score = m.get('away_score')
        op_score = m.get('home_score')
        my_side = 1 - m.get('home_side')
    else:
        my_score = op_score = my_side = None
    sc = m.get('score') or [None, None]
    sc_check = None
    if my_side is not None:
        sc_check = (sc[my_side] == my_score)
    # spawn positions per physical side (frame 0). Tanks carry x/y, not pos.
    spawns = {0: [], 1: []}
    for t in f0.get('tanks') or []:
        if 'x' in t and 'y' in t:
            spawns[t.get('side')].append((int(t['x']), int(t['y']), t.get('tank_class')))
    for k in spawns:
        spawns[k] = sorted(spawns[k])
    winner_side = 0 if m.get('winner') == 'home' else (1 if m.get('winner') == 'away' else None)
    res_replay = None
    if my_score is not None and op_score is not None:
        res_replay = 'W' if my_score > op_score else ('L' if my_score < op_score else 'D')
    out.append(dict(
        i=r['i'], match_id=mid, res_jsonl=r['res'], res_replay=res_replay,
        my_jsonl=r['my'], op_jsonl=r['op'],
        my_score=my_score, op_score=op_score, my_team=my_team,
        home_side=m.get('home_side'), my_side=my_side,
        score_matches_home_away=sc_check,
        seed=m.get('seed'), board_size=bs,
        steel=len(f0.get('steel_walls') or []),
        brick=len(f0.get('brick_walls') or []),
        water=len(f0.get('water_tiles') or []),
        n_walls=len(wallset), walls_union_ok=(wallset == union),
        sym180=sym_ok,
        my_spawn=spawns.get(my_side),
        op_spawn=spawns.get(1 - my_side) if my_side is not None else None,
        grid=grid,
        map_hash=hashlib.sha256(json.dumps(grid, separators=(',', ':')).encode()).hexdigest(),
    ))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)

from collections import Counter
print('extracted', len(out), 'failed', len(fails), fails)
print('res jsonl  :', Counter(o['res_jsonl'] for o in out))
print('res replay :', Counter(o['res_replay'] for o in out))
print('agree jsonl vs replay:', sum(o['res_jsonl'] == o['res_replay'] for o in out), '/', len(out))
print('my_side resolved:', Counter(o['my_side'] for o in out))
print('home_side values:', Counter(o['home_side'] for o in out))
print('board_size:', Counter(o['board_size'] for o in out))
print('sym180 all true:', all(o['sym180'] for o in out))
print('walls_union_ok all:', all(o['walls_union_ok'] for o in out))
print('unique map hashes:', len({o['map_hash'] for o in out}), 'of', len(out))
print('unique seeds:', len({o['seed'] for o in out}))
print('obstacle counts (steel,brick,water):', Counter((o['steel'], o['brick'], o['water']) for o in out))
# spawn sanity
print('spawn counts per side:', Counter((len(o['my_spawn'] or []), len(o['op_spawn'] or [])) for o in out))
print('distinct my_spawn configs:', len({tuple(o['my_spawn'] or []) for o in out}))
print('distinct op_spawn configs:', len({tuple(o['op_spawn'] or []) for o in out}))
for o in out[:3]:
    print('  ', o['i'], 'my_side', o['my_side'], 'my_spawn', o['my_spawn'], 'op_spawn', o['op_spawn'])
# score margin sanity
margins = [o['my_score'] - o['op_score'] for o in out]
print('margin min/max:', min(margins), max(margins), '|margins|<15:', sum(1 for v in margins if abs(v) < 15))
