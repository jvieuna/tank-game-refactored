"""Supplementary clue hunt (NOT the judgement of this card): cheap behavioural features
from the already-downloaded replays, to ground the 'next step' recommendation.

All read-only, local files only.
"""
import json, os
from collections import Counter
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
maps = json.load(open(os.path.join(HERE, 'maps.json'), encoding='utf-8'))
out = []

for m in maps:
    d = json.load(open(os.path.join(HERE, 'replays', m['match_id'] + '.json'), encoding='utf-8'))
    match = d['match']
    frames = d['frames']
    f0 = frames[0]
    ev = []
    for f in frames:
        for e in f.get('events') or []:
            t = e.get('text', '')
            # normalise away names/ids/numbers so we can count event KINDS
            ev.append(t)
    kinds = Counter()
    for t in ev:
        k = t.split('·')[0].strip()
        k = ''.join(ch for ch in k if not ch.isdigit())
        kinds[k] += 1
    # teacher tank behaviour: how many ticks until each teacher tank fired first / moved
    teacher = [t for t in f0['tanks'] if t.get('team') == '教师小队']
    out.append(dict(
        i=m['i'], res=m['res_jsonl'],
        n_frames=len(frames),
        ticks=int(match.get('ticks') or 0),
        max_ticks=int(match.get('max_ticks') or 0),
        arena_tick=int((match.get('arena') or {}).get('tick') or 0),
        koth_controller=f0.get('koth_controller'),
        koth_ticks_len=len(f0.get('koth_ticks') or []),
        n_pickups=len(f0.get('pickups') or []),
        hazard_ring=f0.get('hazard_ring'),
        base_capture=f0.get('base_capture'),
        n_events=len(ev),
        event_kinds=dict(kinds),
        teacher_actions=[t.get('last_action') for t in teacher],
        my_actions=[t.get('last_action') for t in f0['tanks'] if t.get('team') != '教师小队'],
    ))

res = np.array([o['res'] for o in out])
isW = res == 'W'
isL = res == 'L'
feat = {}
def cmp(name, vals):
    v = np.array([float(x) for x in vals])
    u, p = stats.mannwhitneyu(v[isW], v[isL], alternative='two-sided')
    feat[name] = dict(mean_W=float(v[isW].mean()), mean_L=float(v[isL].mean()),
                      median_W=float(np.median(v[isW])), median_L=float(np.median(v[isL])),
                      U=float(u), p=float(p))

cmp('n_frames', [o['n_frames'] for o in out])
cmp('ticks', [o['ticks'] for o in out])
cmp('arena_tick', [o['arena_tick'] for o in out])
cmp('n_events', [o['n_events'] for o in out])
cmp('n_pickups', [o['n_pickups'] for o in out])
cmp('koth_ticks_len', [o['koth_ticks_len'] for o in out])

print('=== cheap behavioural features: W vs L ===')
for k, v in feat.items():
    print(f"  {k:16s} W mean={v['mean_W']:.2f} med={v['median_W']:.1f} | L mean={v['mean_L']:.2f} med={v['median_L']:.1f} p={v['p']:.4f}")

print('\nteacher last_action distribution (frame0, final frame):')
for side, key in (('teacher', 'teacher_actions'), ('mine', 'my_actions')):
    c = Counter()
    for o in out:
        c[tuple(sorted(a or 'None' for a in o[key]))] += 1
    print(' ', side, dict(c))

print('\nkoth_controller values:', Counter(str(o['koth_controller']) for o in out))
print('hazard_ring values:', Counter(o['hazard_ring'] for o in out))
print('event kinds sample (one match):')
print(' ', out[0]['event_kinds'])
allkinds = Counter()
for o in out:
    allkinds.update(o['event_kinds'])
print('\nall event kinds across 50 matches:')
for k, v in allkinds.most_common(20):
    print(f'   {k[:70]:70s} {v}')

json.dump(dict(features=feat, per_match=out), open(os.path.join(HERE, 'behaviour.json'), 'w', encoding='utf-8'),
          indent=2, ensure_ascii=False)
