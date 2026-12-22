"""Divergence / multimodality analysis for t_8aa8da40.

Part A: teacher behaviour diversity per match (does the teacher pick different branches?)
        - per-tick action-sequence prefix diversity across the 50 matches
        - teacher opening determinism (are the first K ticks identical in all matches?)
        - teacher first-move / first-shoot distribution
Part B: own-model (714a) behaviour extraction with the SAME feature extractor + clustering
Part C: per-tick forward-progress bimodality (1-D 2-means) for both sides, vs W/L
Part D: per-tick earliest divergence between W-side and L-side behavioural distributions

READ-ONLY. Output: divergence_stats.json
"""
import json, os, warnings
from collections import Counter
import numpy as np
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score, roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneOut

warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
REPLAYS = os.path.join(HERE, 'replays')
RAW = os.path.join(os.path.dirname(HERE), 'newteacher50_raw.jsonl')
D = json.load(open(os.path.join(HERE, 'teacher_behaviour.json'), encoding='utf-8'))
names = D['feature_names']
X_teach = np.array(D['X'], float)
meta = D['meta']
res = np.array([m['res'] for m in meta])
y = (res == 'W').astype(int)
recs = [json.loads(l) for l in open(RAW, encoding='utf-8') if l.strip()]
M = {}
for r in recs:
    M[r['match_id']] = json.load(open(os.path.join(REPLAYS, r['match_id'] + '.json'), encoding='utf-8'))
order = [r['match_id'] for r in recs]
print('n', len(order), 'W', int(y.sum()))


def tracks(d, side):
    tr = {0: [], 1: []}
    for fr in d['frames']:
        for t in fr['tanks']:
            if t['side'] == side:
                tr[t['slot']].append(t)
    return tr


def action_seq(tr, s, hi):
    """action per tick for slot s (alive frames + death frame)."""
    out = []
    L = len(tr[s])
    for i in range(1, min(hi, L - 1) + 1):
        t = tr[s][i]
        if t['alive'] or tr[s][i - 1]['alive']:
            out.append(t['last_action'])
    return out


# ---------------- Part A: teacher behavioural diversity ----------------
print('\n=== A. teacher action-sequence diversity across the 50 matches ===')
div = []
for k in (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30):
    seqs = set()
    for mid in order:
        d = M[mid]
        ts = 1 - d['match']['home_side']
        tr = tracks(d, ts)
        seq = tuple(tuple(action_seq(tr, s, k)) for s in (0, 1))
        seqs.add(seq)
    div.append(dict(k=k, n_distinct=len(seqs)))
    print(f'  first {k:2d} ticks: {len(seqs):2d} distinct joint teacher action sequences')
# per-tick action entropy (teacher slot0)
ent = []
for k in range(1, 16):
    c = Counter()
    for mid in order:
        d = M[mid]
        ts = 1 - d['match']['home_side']
        tr = tracks(d, ts)
        sq = action_seq(tr, 0, k)
        c[sq[-1]] += 1
    p = np.array(list(c.values()), float); p /= p.sum()
    H = float(-(p * np.log(p)).sum())
    ent.append(dict(tick=k, n_actions=len(c), entropy=H, dist=dict(c)))
    print(f'  tick {k}: distinct actions {len(c)}, entropy {H:.3f}, {dict(c)}')
# teacher first move / first shoot tick distribution
first_move = []
for mid in order:
    d = M[mid]
    ts = 1 - d['match']['home_side']
    tr = tracks(d, ts)
    sq = action_seq(tr, 0, 20)
    fm = next((i + 1 for i, a in enumerate(sq) if a in ('up', 'down', 'left', 'right')), 99)
    fs = next((i + 1 for i, a in enumerate(sq) if a.startswith('shoot')), 99)
    first_move.append((fm, fs))
fm = Counter(a for a, b in first_move)
fs = Counter(b for a, b in first_move)
print('  teacher assault first-move tick dist:', dict(sorted(fm.items())))
print('  teacher assault first-shoot tick dist:', dict(sorted(fs.items())))

# ---------------- Part B: own-model features + clustering ----------------
print('\n=== B. own model (714a) behaviour features ===')
import extract_teacher_behaviour as E


def own_features(mid):
    d = M[mid]
    hs = d['match']['home_side']
    fake = dict(d)
    # reuse extract_one by faking the "teacher" as the home side is impossible (asserts).
    # -> implement a light version: mirror E.tank_feats by swapping role via a shim.
    return None


def side_features(d, side):
    """Re-implemented (mirrors extract_teacher_behaviour but for an arbitrary side)."""
    frames = d['frames']
    tside = side
    if tside == 1:
        spawn = {0: (13, 10), 1: (13, 4)}; enemy_hq, own_hq = (0, 7), (14, 7)
    else:
        spawn = {0: (1, 4), 1: (1, 10)}; enemy_hq, own_hq = (14, 7), (0, 7)

    def fwd_of(x):
        return (13 - x) if tside == 1 else (x - 1)

    tr = tracks(d, tside)
    L = len(frames)
    f = {}
    for s in (0, 1):
        ts = tr[s]
        alive = [bool(ts[i]['alive']) for i in range(L)]
        acts = []
        for i in range(1, L):
            if alive[i] or alive[i - 1]:
                acts.append(ts[i]['last_action'])
        n = max(len(acts), 1)
        c = Counter(acts)
        f[f's{s}_guard'] = c['guard'] / n
        f[f's{s}_move'] = sum(v for kk, v in c.items() if kk in ('up', 'down', 'left', 'right')) / n
        f[f's{s}_shoot'] = (c['shoot_assault'] + c['shoot_sniper']) / n
        f[f's{s}_sa'] = c['shoot_assault'] / n
        f[f's{s}_ss'] = c['shoot_sniper'] / n
        fwd_act = 'left' if tside == 1 else 'right'
        f[f's{s}_fwdfrac'] = c[fwd_act] / n
        seq = [(i, ts[i]['x'], ts[i]['y']) for i in range(1, L) if alive[i]]
        fwds = [fwd_of(x) for _, x, _ in seq]
        den = [abs(x - enemy_hq[0]) + abs(y - enemy_hq[1]) for _, x, y in seq]
        don = [abs(x - own_hq[0]) + abs(y - own_hq[1]) for _, x, y in seq]
        ns = max(len(seq), 1)
        f[f's{s}_mean_fwd'] = float(np.mean(fwds)) if fwds else 0.0
        f[f's{s}_max_fwd'] = float(np.max(fwds)) if fwds else 0.0
        f[f's{s}_min_d_enemy'] = float(np.min(den)) if den else 99.0
        f[f's{s}_min_d_own'] = float(np.min(don)) if don else 99.0
        f[f's{s}_frac_enemy_half'] = sum(1 for v in fwds if v >= 7) / ns
        f[f's{s}_frac_center'] = sum(1 for _, x, y in seq if 6 <= x <= 8 and 6 <= y <= 8) / ns
        f[f's{s}_first_move'] = next((float(i) for i, x, y in seq if (x, y) != spawn[s]), 121.0)
        f[f's{s}_first_enemy_half'] = next((float(i) for i, x, y in seq if fwd_of(x) >= 7), 121.0)
        f[f's{s}_ticks_at_spawn'] = float(sum(1 for _, x, y in seq if (x, y) == spawn[s]))
        f[f's{s}_path_len'] = float(sum(abs(ts[i]['x'] - ts[i - 1]['x']) for i in range(2, L)
                                        if alive[i] and alive[i - 1]))
    ds = []
    for i in range(1, L):
        if tr[0][i]['alive'] and tr[1][i]['alive']:
            ds.append(abs(tr[0][i]['x'] - tr[1][i]['x']) + abs(tr[0][i]['y'] - tr[1][i]['y']))
    f['pair_mean_dist'] = float(np.mean(ds)) if ds else 0.0
    f['pair_min_dist'] = float(np.min(ds)) if ds else 0.0
    return f


own_rows = [side_features(M[mid], M[mid]['match']['home_side']) for mid in order]
own_keys = list(own_rows[0].keys())
X_own = np.array([[r[k] for k in own_keys] for r in own_rows], float)
Z = StandardScaler().fit_transform(X_own)
own_res = {}
for k in (2, 3, 4):
    km = KMeans(n_clusters=k, n_init=50, random_state=0).fit(Z)
    lab = km.labels_
    sil = float(silhouette_score(Z, lab))
    tab = np.zeros((k, 2), int)
    for c in range(k):
        tab[c, 0] = int(((lab == c) & (y == 1)).sum())
        tab[c, 1] = int(((lab == c) & (y == 0)).sum())
    chi2, p, dof, exp = stats.chi2_contingency(tab)
    own_res[k] = dict(sil=sil, table=tab.tolist(), p_chi=float(p), ari=float(adjusted_rand_score(lab, y)),
                      labels=[int(v) for v in lab])
    print(f'  own k={k}: sil={sil:.3f} chi2p={p:.3g} ARI={own_res[k]["ari"]:+.3f} table={tab.tolist()}')
# cluster purity vs W/L for k=2 (are the 2 own-behaviour modes the bimodality?)
k2 = own_res[2]['table']
print('  own k=2 win rates per cluster:', [round(k2[c][0] / max(sum(k2[c]), 1), 3) for c in range(2)])
# which features separate own clusters
lab = np.array(own_res[2]['labels'])
seps = []
for j, nm in enumerate(own_keys):
    a, b = X_own[lab == 0, j].mean(), X_own[lab == 1, j].mean()
    pooled = np.sqrt(0.5 * (X_own[lab == 0, j].var() + X_own[lab == 1, j].var())) + 1e-9
    seps.append((nm, float(a), float(b), float((b - a) / pooled)))
seps.sort(key=lambda t: -abs(t[3]))
print('  own cluster top separators:', [(n, round(d, 2)) for n, a, b, d in seps[:10]])

# ---------------- Part C: per-tick forward-progress bimodality ----------------
print('\n=== C. per-tick forward progress & bimodality (1-D 2-means) ===')


def progress_at(side_sel, t):
    vals = []
    for mid in order:
        d = M[mid]
        side = side_sel(d)
        tr = tracks(d, side)
        L = len(d['frames'])
        if t >= L:
            vals.append(np.nan); continue
        v = []
        for s in (0, 1):
            if tr[s][t]['alive']:
                spawn_x = 13 if side == 1 else 1
                v.append(abs(tr[s][t]['x'] - spawn_x))
        vals.append(float(np.mean(v)) if v else np.nan)
    return np.array(vals, float)


def bimod(v):
    ok = ~np.isnan(v)
    x = v[ok]
    if len(x) < 8:
        return None
    km = KMeans(n_clusters=2, n_init=50, random_state=0).fit(x.reshape(-1, 1))
    lab = km.labels_
    if len(set(lab)) < 2:
        return None
    sil = float(silhouette_score(x.reshape(-1, 1), lab))
    c0, c1 = x[lab == 0], x[lab == 1]
    gap = abs(c0.mean() - c1.mean())
    pooled = np.sqrt(0.5 * (c0.var() + c1.var())) + 1e-9
    lab_full = np.full(len(v), -1)
    lab_full[ok] = lab
    # association of the 2 groups with W/L
    tab = np.zeros((2, 2), int)
    for c in (0, 1):
        tab[c, 0] = int(((lab_full == c) & (y == 1)).sum())
        tab[c, 1] = int(((lab_full == c) & (y == 0)).sum())
    try:
        _, pf = stats.fisher_exact(tab)
        chi2, pc, _, _ = stats.chi2_contingency(tab)
    except Exception:
        pf, pc = float('nan'), float('nan')
    u, pmw = stats.mannwhitneyu(v[ok & (y == 1)], v[ok & (y == 0)])
    return dict(sil=sil, gap=float(gap), coh=float(gap / pooled), fisher=float(pf), chi2_p=float(pc),
                mwu_p=float(pmw), table=tab.tolist(),
                mean_W=float(v[ok & (y == 1)].mean()), mean_L=float(v[ok & (y == 0)].mean()))


rows = []
for t in (2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 25, 30):
    vo = progress_at(lambda d: d['match']['home_side'], t)
    vt = progress_at(lambda d: 1 - d['match']['home_side'], t)
    bo, bt = bimod(vo), bimod(vt)
    print(f'  t={t:2d} own: ' + (f"sil={bo['sil']:.3f} coh={bo['coh']:.2f} fish={bo['fisher']:.3g} mwu={bo['mwu_p']:.3g} W={bo['mean_W']:.2f} L={bo['mean_L']:.2f}" if bo else 'n/a')
          + ' | teacher: ' + (f"sil={bt['sil']:.3f} coh={bt['coh']:.2f} fish={bt['fisher']:.3g} mwu={bt['mwu_p']:.3g} W={bt['mean_W']:.2f} L={bt['mean_L']:.2f}" if bt else 'n/a'))
    rows.append(dict(t=t, own=bo, teacher=bt))

out = dict(div_prefix=div, teacher_action_entropy=ent,
           teacher_first_move=dict(fm), teacher_first_shoot=dict(fs),
           own_features=own_keys, own_X=X_own.tolist(), own_cluster=own_res,
           own_cluster_separators=[(n, a, b, d) for n, a, b, d in seps[:15]],
           progress_bimodality=rows)
json.dump(out, open(os.path.join(HERE, 'divergence_stats.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('\nsaved divergence_stats.json')
