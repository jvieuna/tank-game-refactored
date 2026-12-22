"""Extra analyses for t_8aa8da40 (server-side, CPU-only, nice'd).

(1) Teacher full-window cluster sensitivity: drop outcome-contaminated features
    (kills / damage / hit counts) and re-run structure + association.
(2) Own-model (714a) behaviour: early-window (t<=10) predictability of W/L,
    and the "two-mode" characterisation (push vs camp).
(3) First-divergence scan: per tick, test W vs L difference in own forward progress
    (permutation test) and in teacher forward progress -> earliest significant tick.
(4) Teacher early divergence: is teacher behaviour different between W and L games
    before any score difference could matter?

Output: extra_stats.json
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
X = np.array(D['X'], float)
meta = D['meta']
res = np.array([m['res'] for m in meta])
y = (res == 'W').astype(int)
recs = [json.loads(l) for l in open(RAW, encoding='utf-8') if l.strip()]
order = [r['match_id'] for r in recs]
M = {mid: json.load(open(os.path.join(REPLAYS, mid + '.json'), encoding='utf-8')) for mid in order}
early_idx = [i for i, n in enumerate(names) if n.startswith('e0_') or n.startswith('e1_') or n.startswith('e_')]
full_idx = [i for i in range(len(names)) if i not in early_idx]
print('n', len(y), 'W', int(y.sum()))


def sweep(Xs, tag, n_perm=1000):
    Z = StandardScaler().fit_transform(Xs)
    out = {}
    for k in (2, 3, 4):
        km = KMeans(n_clusters=k, n_init=50, random_state=0).fit(Z)
        lab = km.labels_
        tab = np.zeros((k, 2), int)
        for c in range(k):
            tab[c, 0] = int(((lab == c) & (y == 1)).sum())
            tab[c, 1] = int(((lab == c) & (y == 0)).sum())
        chi2, p, dof, exp = stats.chi2_contingency(tab)
        pf = float(stats.fisher_exact(tab)[1]) if k == 2 else None
        out[k] = dict(sil=float(silhouette_score(Z, lab)), p_chi=float(p), p_fisher=pf,
                      ari=float(adjusted_rand_score(lab, y)), table=tab.tolist())
        print(f'  [{tag}] k={k} sil={out[k]["sil"]:.3f} chi2p={p:.3g} fisher={pf} ARI={out[k]["ari"]:+.3f} table={tab.tolist()}')
    # structure permutation (column-wise) for k=2..4, max silhouette
    rng = np.random.default_rng(0)
    obs = max(out[k]['sil'] for k in (2, 3, 4))
    null = np.zeros(n_perm)
    Zp = Z.copy()
    for i in range(n_perm):
        for j in range(Z.shape[1]):
            Zp[:, j] = Z[rng.permutation(len(Z)), j]
        best = max(float(silhouette_score(Zp, KMeans(n_clusters=k, n_init=5, random_state=0).fit(Zp).labels_))
                   for k in (2, 3, 4))
        null[i] = best
    pstruct = float((1 + (null >= obs).sum()) / (n_perm + 1))
    print(f'  [{tag}] structure: obs_max_sil={obs:.3f} null_mean={null.mean():.3f} q95={np.quantile(null,0.95):.3f} p={pstruct:.4f}')
    out['structure'] = dict(obs=obs, null_mean=float(null.mean()), null_q95=float(np.quantile(null, 0.95)), p=pstruct)
    return out


print('\n=== (1) teacher cluster sensitivity to outcome-contaminated features ===')
BAD = ('kills', 'damage', 'hit', 'shot_attempts', 'shot_target')
clean_idx = [i for i in full_idx if not any(b in names[i] for b in BAD)]
clean_names = [names[i] for i in clean_idx]
print('  dropped features:', [n for n in names if any(b in n for b in BAD)])
res_clean = sweep(X[:, clean_idx], 'teacher FULL clean')
res_full = sweep(X[:, full_idx], 'teacher FULL all')
res_early = sweep(X[:, early_idx], 'teacher EARLY(1-10)')

# ---- own model features (mirror of side_features) ----
def tracks(d, side):
    tr = {0: [], 1: []}
    for fr in d['frames']:
        for t in fr['tanks']:
            if t['side'] == side:
                tr[t['slot']].append(t)
    return tr


def side_features(d, side, max_tick=None):
    tside = side
    if tside == 1:
        spawn = {0: (13, 10), 1: (13, 4)}; enemy_hq, own_hq = (0, 7), (14, 7)
    else:
        spawn = {0: (1, 4), 1: (1, 10)}; enemy_hq, own_hq = (14, 7), (0, 7)

    def fwd_of(x):
        return (13 - x) if tside == 1 else (x - 1)

    tr = tracks(d, tside)
    L = len(d['frames'])
    hi = L - 1 if max_tick is None else min(max_tick, L - 1)
    f = {}
    for s in (0, 1):
        ts = tr[s]
        alive = [bool(ts[i]['alive']) for i in range(L)]
        acts = [ts[i]['last_action'] for i in range(1, hi + 1) if alive[i] or alive[i - 1]]
        n = max(len(acts), 1)
        c = Counter(acts)
        f[f's{s}_guard'] = c['guard'] / n
        f[f's{s}_move'] = sum(v for kk, v in c.items() if kk in ('up', 'down', 'left', 'right')) / n
        f[f's{s}_shoot'] = (c['shoot_assault'] + c['shoot_sniper']) / n
        f[f's{s}_sa'] = c['shoot_assault'] / n
        f[f's{s}_ss'] = c['shoot_sniper'] / n
        fwd_act = 'left' if tside == 1 else 'right'
        f[f's{s}_fwdfrac'] = c[fwd_act] / n
        seq = [(i, ts[i]['x'], ts[i]['y']) for i in range(1, hi + 1) if alive[i]]
        fwds = [fwd_of(x) for _, x, _ in seq]
        ns = max(len(seq), 1)
        f[f's{s}_mean_fwd'] = float(np.mean(fwds)) if fwds else 0.0
        f[f's{s}_max_fwd'] = float(np.max(fwds)) if fwds else 0.0
        f[f's{s}_min_d_enemy'] = float(min(abs(x - enemy_hq[0]) + abs(y - enemy_hq[1]) for _, x, y in seq)) if seq else 99.0
        f[f's{s}_frac_enemy_half'] = sum(1 for v in fwds if v >= 7) / ns
        f[f's{s}_first_move'] = next((float(i) for i, x, y in seq if (x, y) != spawn[s]), 121.0)
        f[f's{s}_first_enemy_half'] = next((float(i) for i, x, y in seq if fwd_of(x) >= 7), 121.0)
        f[f's{s}_ticks_at_spawn'] = float(sum(1 for _, x, y in seq if (x, y) == spawn[s]))
    ds = [abs(tr[0][i]['x'] - tr[1][i]['x']) + abs(tr[0][i]['y'] - tr[1][i]['y'])
          for i in range(1, hi + 1) if tr[0][i]['alive'] and tr[1][i]['alive']]
    f['pair_mean_dist'] = float(np.mean(ds)) if ds else 0.0
    f['pair_min_dist'] = float(np.min(ds)) if ds else 0.0
    return f


own_full = [side_features(M[mid], M[mid]['match']['home_side']) for mid in order]
own_early = [side_features(M[mid], M[mid]['match']['home_side'], max_tick=10) for mid in order]
ok = list(own_full[0].keys())
oke = list(own_early[0].keys())
Xown_full = np.array([[r[k] for k in ok] for r in own_full], float)
Xown_early = np.array([[r[k] for k in oke] for r in own_early], float)


def loo_auc(Xs, yy, C=0.05, n_perm=300, seed=0):
    Z = StandardScaler().fit_transform(Xs)
    loo = LeaveOneOut()
    pred = np.zeros(len(yy))
    for trn, te in loo.split(Z):
        clf = LogisticRegression(C=C, max_iter=2000)
        clf.fit(Z[trn], yy[trn])
        pred[te] = clf.predict_proba(Z[te])[:, 1]
    auc = roc_auc_score(yy, pred)
    rng = np.random.default_rng(seed)
    null = np.zeros(n_perm)
    for i in range(n_perm):
        yp = yy[rng.permutation(len(yy))]
        p2 = np.zeros(len(yy))
        for trn, te in loo.split(Z):
            clf = LogisticRegression(C=C, max_iter=2000)
            clf.fit(Z[trn], yp[trn])
            p2[te] = clf.predict_proba(Z[te])[:, 1]
        null[i] = roc_auc_score(yp, p2)
    return float(auc), float((1 + (null >= auc).sum()) / (n_perm + 1)), float(null.mean())


print('\n=== (2) own-model behaviour ===')
own_sweep_full = sweep(Xown_full, 'own FULL')
own_sweep_early = sweep(Xown_early, 'own EARLY(1-10)')
a1, p1, n1 = loo_auc(Xown_full, y)
print(f'  own FULL LOO AUC={a1:.3f} (p={p1:.3f}, null mean {n1:.3f})')
a2, p2_, n2 = loo_auc(Xown_early, y)
print(f'  own EARLY(1-10) LOO AUC={a2:.3f} (p={p2_:.3f}, null mean {n2:.3f})')
# own mode characterisation
lab = KMeans(n_clusters=2, n_init=50, random_state=0).fit(StandardScaler().fit_transform(Xown_full)).labels_
for c in (0, 1):
    m = lab == c
    print(f'  own mode {c}: n={m.sum()} winrate={y[m].mean():.3f} mean_fwd_s0={Xown_full[m, ok.index("s0_mean_fwd")].mean():.2f} '
          f'mean_fwd_s1={Xown_full[m, ok.index("s1_mean_fwd")].mean():.2f} '
          f'guard_s0={Xown_full[m, ok.index("s0_guard")].mean():.2f} '
          f'frac_enemy_half_s0={Xown_full[m, ok.index("s0_frac_enemy_half")].mean():.2f} '
          f'first_enemy_half={Xown_full[m, ok.index("s0_first_enemy_half")].mean():.1f}')
own_modes = {int(c): dict(n=int((lab == c).sum()), winrate=float(y[lab == c].mean()),
                          mean_fwd_s0=float(Xown_full[lab == c, ok.index("s0_mean_fwd")].mean()),
                          mean_fwd_s1=float(Xown_full[lab == c, ok.index("s1_mean_fwd")].mean()),
                          guard_s0=float(Xown_full[lab == c, ok.index("s0_guard")].mean()),
                          frac_enemy_half_s0=float(Xown_full[lab == c, ok.index("s0_frac_enemy_half")].mean()),
                          first_enemy_half_s0=float(Xown_full[lab == c, ok.index("s0_first_enemy_half")].mean()),
                          labels=[int(v) for v in lab]) for c in (0, 1)}

print('\n=== (3) first-divergence scan (per-tick permutation test on forward progress) ===')


def progress(side_sel, t):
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
                v.append(abs(tr[s][t]['x'] - (13 if side == 1 else 1)))
        vals.append(float(np.mean(v)) if v else np.nan)
    return np.array(vals, float)


def perm_test(v, n_perm=5000, seed=0):
    ok = ~np.isnan(v)
    x = v[ok]
    a = x[y[ok] == 1]; b = x[y[ok] == 0]
    obs = abs(a.mean() - b.mean())
    rng = np.random.default_rng(seed)
    yy = y[ok].copy()
    cnt = 0
    for _ in range(n_perm):
        yp = rng.permutation(yy)
        aa = x[yp == 1]; bb = x[yp == 0]
        if abs(aa.mean() - bb.mean()) >= obs - 1e-12:
            cnt += 1
    return float(obs), float((1 + cnt) / (n_perm + 1)), float(a.mean()), float(b.mean()), int(ok.sum())


scan = []
for t in range(2, 26):
    vo = progress(lambda d: d['match']['home_side'], t)
    vt = progress(lambda d: 1 - d['match']['home_side'], t)
    o1, p1, mW, mL, n = perm_test(vo)
    o2, p2, mW2, mL2, n2 = perm_test(vt)
    scan.append(dict(t=t, own=dict(gap=o1, p=p1, mean_W=mW, mean_L=mL, n=n),
                     teacher=dict(gap=o2, p=p2, mean_W=mW2, mean_L=mL2, n=n2)))
    flag = ''
    if p1 < 0.05 and all(s['own']['p'] >= 0.05 for s in scan[:-1]):
        flag = '  <== first own divergence (p<0.05)'
    if p2 < 0.05 and all(s['teacher']['p'] >= 0.05 for s in scan[:-1]):
        flag += '  <== first teacher divergence (p<0.05)'
    print(f'  t={t:2d} own gap={o1:.2f} p={p1:.4f} (W {mW:.2f} L {mL:.2f}) | teacher gap={o2:.2f} p={p2:.4f} (W {mW2:.2f} L {mL2:.2f}){flag}')

print('\n=== (4) teacher early divergence (ticks 1..10 actions, W vs L) ===')
early_stats = []
for s in (0, 1):
    for act in ('guard', 'move', 'shoot_assault', 'shoot_sniper'):
        vals = []
        for mid in order:
            d = M[mid]
            ts = 1 - d['match']['home_side']
            tr = tracks(d, ts)
            L = len(d['frames'])
            hi = min(10, L - 1)
            acts = [tr[s][i]['last_action'] for i in range(1, hi + 1) if tr[s][i]['alive'] or tr[s][i - 1]['alive']]
            n = max(len(acts), 1)
            if act == 'move':
                v = sum(1 for a in acts if a in ('up', 'down', 'left', 'right')) / n
            else:
                v = sum(1 for a in acts if a == act) / n
            vals.append(v)
        vals = np.array(vals)
        u, p = stats.mannwhitneyu(vals[y == 1], vals[y == 0])
        early_stats.append(dict(slot=s, act=act, mean_W=float(vals[y == 1].mean()), mean_L=float(vals[y == 0].mean()), mwu_p=float(p)))
        print(f'  slot{s} {act:14s} W={vals[y == 1].mean():.3f} L={vals[y == 0].mean():.3f} MWU p={p:.3f}')

out = dict(teacher_full_all=res_full, teacher_full_clean=res_clean, teacher_early=res_early,
           clean_features=clean_names,
           own_full=own_sweep_full, own_early=own_sweep_early,
           own_loo_auc_full=dict(auc=a1, p=p1, null_mean=n1),
           own_loo_auc_early=dict(auc=a2, p=p2_, null_mean=n2),
           own_modes=own_modes, own_feature_names=ok,
           divergence_scan=scan, teacher_early_action_tests=early_stats)
json.dump(out, open(os.path.join(HERE, 'extra_stats.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nsaved extra_stats.json')
