"""Extract teacher tactical-behaviour features per match (READ-ONLY, local replays).

t_8aa8da40 · V10Ln3 bimodality mechanism.
No score/outcome/death fields enter any feature (only used as alive mask).
Output: teacher_behaviour.json
"""
import json, os, sys
from collections import Counter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # tank-game/work/distill_ab3f/map50 -> tank-game
RAW = os.path.join(os.path.dirname(HERE), 'newteacher50_raw.jsonl')
REPLAYS = os.path.join(HERE, 'replays')

VALID = {'up', 'down', 'left', 'right', 'guard', 'shoot_assault', 'shoot_sniper'}
SENT = 121.0
EARLY_T = 10


def manh(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def extract_one(d, rec):
    match = d['match']
    frames = d['frames']
    home_side = match['home_side']
    tside = 1 - home_side
    assert match['away_model_sha256'].startswith('e8c466b27e36'), match['away_model_sha256']
    assert match['home_model_sha256'].startswith('69597231b61e'), match['home_model_sha256']
    assert match['id'] == rec['match_id']
    # tick 序列
    for i, fr in enumerate(frames):
        assert fr['tick'] == i, (fr['tick'], i)
    # teacher spawn coords (side 1: (13,10)/(13,4); side 0: (1,4)/(1,10))
    if tside == 1:
        spawn = {0: (13, 10), 1: (13, 4)}
        enemy_hq, own_hq = (0, 7), (14, 7)
    else:
        spawn = {0: (1, 4), 1: (1, 10)}
        enemy_hq, own_hq = (14, 7), (0, 7)

    def fwd_of(x):
        return (13 - x) if tside == 1 else (x - 1)

    tl = {0: [], 1: []}  # per-frame teacher tank dict by slot
    for fr in frames:
        ts = [t for t in fr['tanks'] if t['side'] == tside]
        assert len(ts) == 2, len(ts)
        for t in ts:
            assert t['team'] == '教师小队'
            assert t['tank_class'] == ('assault' if t['slot'] == 0 else 'sniper')
            assert t['last_action'] in VALID, t['last_action']
            tl[t['slot']].append(t)
    L = len(frames)

    # alive mask and action-frame mask (include the dying frame's final action)
    alive = {}
    actmask = {}
    for s in (0, 1):
        a = np.array([bool(tl[s][i]['alive']) for i in range(L)])
        am = a.copy()
        for i in range(1, L):
            if a[i - 1] and not a[i]:
                am[i] = True
        alive[s] = a
        actmask[s] = am

    def actions_of(s, t_lo, t_hi):
        # frames tick in [t_lo, t_hi] (inclusive)
        out = [tl[s][i]['last_action'] for i in range(t_lo, min(t_hi, L - 1) + 1)
               if actmask[s][i]]
        return out

    def fwd_seq(s, t_lo, t_hi, alive_only=True):
        res = []
        for i in range(t_lo, min(t_hi, L - 1) + 1):
            if alive_only and not alive[s][i]:
                continue
            res.append((i, tl[s][i]['x'], tl[s][i]['y']))
        return res

    def first_tick(seq, pred):
        for i, x, y in seq:
            if pred(x, y):
                return float(i)
        return SENT

    def tank_feats(s, t_lo, t_hi):
        acts = actions_of(s, t_lo, t_hi)
        n = max(len(acts), 1)
        c = Counter(acts)
        aw_guard = c['guard'] / n
        fwd_act = ('left' if tside == 1 else 'right')
        bwd_act = ('right' if tside == 1 else 'left')
        aw_forward = c[fwd_act] / n
        aw_back = c[bwd_act] / n
        aw_lat = (c['up'] + c['down']) / n
        aw_sa = c['shoot_assault'] / n
        aw_ss = c['shoot_sniper'] / n
        seq = fwd_seq(s, t_lo, t_hi)
        nseq = max(len(seq), 1)
        fwds = [fwd_of(x) for _, x, y in seq]
        den = [manh((x, y), enemy_hq) for _, x, y in seq]
        don = [manh((x, y), own_hq) for _, x, y in seq]
        f = {}
        f[f's{s}_aw_guard'] = aw_guard
        f[f's{s}_aw_forward'] = aw_forward
        f[f's{s}_aw_back'] = aw_back
        f[f's{s}_aw_lat'] = aw_lat
        f[f's{s}_aw_shoot_assault'] = aw_sa
        f[f's{s}_aw_shoot_sniper'] = aw_ss
        f[f's{s}_mean_fwd'] = float(np.mean(fwds)) if fwds else 0.0
        f[f's{s}_max_fwd'] = float(np.max(fwds)) if fwds else 0.0
        f[f's{s}_min_d_enemy'] = float(np.min(den)) if den else 99.0
        f[f's{s}_min_d_own'] = float(np.min(don)) if don else 99.0
        f[f's{s}_frac_enemy_half'] = sum(1 for v in fwds if v >= 7) / nseq
        f[f's{s}_frac_center'] = sum(1 for _, x, y in seq if 6 <= x <= 8 and 6 <= y <= 8) / nseq
        f[f's{s}_frac_own_quarter'] = sum(1 for v in fwds if v <= 3) / nseq
        f[f's{s}_frac_near_enemyHQ'] = sum(1 for _, x, y in seq if cheb((x, y), enemy_hq) <= 1) / nseq
        f[f's{s}_frac_near_ownHQ'] = sum(1 for _, x, y in seq if cheb((x, y), own_hq) <= 2) / nseq
        f[f's{s}_first_move'] = first_tick(seq, lambda x, y: (x, y) != spawn[s]) if seq else SENT
        f[f's{s}_first_center'] = first_tick(seq, lambda x, y: 6 <= x <= 8 and 6 <= y <= 8)
        f[f's{s}_first_enemy_half'] = first_tick(seq, lambda x, y: fwd_of(x) >= 7)
        f[f's{s}_first_near_enemyHQ'] = first_tick(seq, lambda x, y: cheb((x, y), enemy_hq) <= 1)
        f[f's{s}_ticks_at_spawn'] = sum(1 for _, x, y in seq if (x, y) == spawn[s])
        # path length over alive frames within window
        pl = 0
        for a, b in zip(seq, seq[1:]):
            if a[0] + 1 == b[0]:
                pl += manh((a[1], a[2]), (b[1], b[2]))
        f[f's{s}_path_len'] = float(pl)
        return f, len(seq)

    feats = {}
    for s in (0, 1):
        f_full, na_full = tank_feats(s, 1, L - 1)
        feats.update(f_full)
        f_early, na_early = tank_feats(s, 1, EARLY_T)
        for k, v in f_early.items():
            feats[k.replace(f's{s}_', f'e{s}_')] = v

    # per-window extra: progress at tick 10, pair coordination
    def pair_feats(t_lo, t_hi, prefix):
        ds = []
        same_rc = 0
        close2 = 0
        both = 0
        for i in range(t_lo, min(t_hi, L - 1) + 1):
            if alive[0][i] and alive[1][i]:
                both += 1
                a, b = tl[0][i], tl[1][i]
                dd = manh((a['x'], a['y']), (b['x'], b['y']))
                ds.append(dd)
                if dd <= 2:
                    close2 += 1
                if a['x'] == b['x'] or a['y'] == b['y']:
                    same_rc += 1
        out = {}
        out[f'{prefix}pair_mean_dist'] = float(np.mean(ds)) if ds else 0.0
        out[f'{prefix}pair_min_dist'] = float(np.min(ds)) if ds else 0.0
        out[f'{prefix}frac_pair_close2'] = close2 / max(both, 1)
        out[f'{prefix}frac_pair_same_rowcol'] = same_rc / max(both, 1)
        # both shoot same tick
        st = 0
        for i in range(t_lo, min(t_hi, L - 1) + 1):
            a0 = tl[0][i]['last_action'] in ('shoot_assault', 'shoot_sniper')
            a1 = tl[1][i]['last_action'] in ('shoot_assault', 'shoot_sniper')
            if a0 and a1:
                st += 1
        out[f'{prefix}same_tick_shoot'] = float(st)
        return out

    feats.update(pair_feats(1, L - 1, ''))
    feats.update(pair_feats(1, EARLY_T, 'e_'))

    # shots fired by teacher (behavior, no score)
    shots = []
    for fr in frames:
        for sh in (fr.get('shots') or []):
            if sh['side'] == tside:
                shots.append((fr['tick'], sh))
    nshot = len(shots)
    hits = [sh for _, sh in shots if sh.get('hit')]
    feats['shot_attempts'] = float(nshot)
    feats['shot_hit'] = float(len(hits))
    feats['shot_hit_rate'] = len(hits) / max(nshot, 1)
    feats['shot_damage'] = float(sum(sh.get('damage', 0) for _, sh in shots))
    feats['shot_target_assault'] = float(sum(1 for _, sh in shots if sh['target_class'] == 'assault'))
    feats['shot_target_sniper'] = float(sum(1 for _, sh in shots if sh['target_class'] == 'sniper'))
    feats['shot_first_tick'] = float(shots[0][0]) if shots else SENT
    feats['shot_kills'] = float(sum(1 for _, sh in shots if sh.get('killed')))
    # per-unit shot counts (by shooter slot)
    for s in (0, 1):
        ss = [sh for _, sh in shots if sh['shooter_id'].split('-')[1] == str(s)]
        feats[f's{s}_shoot_attempts'] = float(len(ss))
        feats[f's{s}_shoot_hit'] = float(sum(1 for sh in ss if sh.get('hit')))
        feats[f's{s}_shoot_damage'] = float(sum(sh.get('damage', 0) for sh in ss))
    # early window shots
    eshots = [sh for t, sh in shots if t <= EARLY_T]
    feats['e_shot_attempts'] = float(len(eshots))
    feats['e_shot_hit'] = float(sum(1 for sh in eshots if sh.get('hit')))
    efirst = [t for t, sh in shots if t <= EARLY_T]
    feats['e_shot_first_tick'] = float(efirst[0]) if efirst else SENT

    meta = dict(
        i=rec['i'], match_id=rec['match_id'], res=rec['res'],
        my=rec['my'], op=rec['op'], home_side=home_side, tside=tside,
        n_frames=L, n_alive_s0=int(alive[0].sum()), n_alive_s1=int(alive[1].sum()),
        n_action_frames_s0=int(actmask[0].sum()), n_action_frames_s1=int(actmask[1].sum()),
        teacher_sha=match['away_model_sha256'], my_sha=match['home_model_sha256'],
    )
    return meta, feats


def main():
    recs = [json.loads(l) for l in open(RAW, encoding='utf-8') if l.strip()]
    assert len(recs) == 50
    metas, rows = [], []
    fail = []
    for rec in recs:
        p = os.path.join(REPLAYS, rec['match_id'] + '.json')
        try:
            d = json.load(open(p, encoding='utf-8'))
            meta, feats = extract_one(d, rec)
            metas.append(meta)
            rows.append(feats)
        except Exception as e:
            fail.append((rec['match_id'], repr(e)))
    print('extracted', len(rows), 'failed', len(fail))
    for f in fail:
        print('FAIL', f)
    keys = list(rows[0].keys())
    for r in rows[1:]:
        assert list(r.keys()) == keys
    X = np.array([[r[k] for k in keys] for r in rows], dtype=float)
    assert np.isfinite(X).all(), 'non-finite features'
    out = dict(meta=metas, feature_names=keys, X=X.tolist(),
               feature_groups=dict(
                   full=[k for k in keys if not (k.startswith('e') and (len(k) > 1 and (k[1] == '_' or k[1].isdigit())))],
               ))
    # classify early vs full by naming: early are e0_, e1_, e_ ; full includes s0_, s1_, shot_, pair_, same_
    early = [k for k in keys if k.startswith('e0_') or k.startswith('e1_') or k.startswith('e_')]
    full = [k for k in keys if k not in early]
    out['feature_groups'] = dict(full=full, early=early)
    assert len(early) + len(full) == len(keys)
    json.dump(out, open(os.path.join(HERE, 'teacher_behaviour.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('features total', len(keys), 'full', len(full), 'early', len(early))
    print('feature names:', keys)


if __name__ == '__main__':
    main()
