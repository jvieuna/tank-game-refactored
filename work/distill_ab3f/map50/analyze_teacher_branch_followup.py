"""Follow-ups for t_8aa8da40:
(1) profile the FULL k=2/k=3 teacher clusters (what distinguishes them) + confound check
(2) teacher-behaviour horizon scan: for fixed windows [1,T], cluster + W/L association + LOO AUC
(3) own-model (714a) behaviour multimodality + per-tick divergence scan (exploratory)

READ-ONLY local replays. Output: teacher_branch_followup.json
"""
import json, os, warnings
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
X_all = np.array(D['X'], float)
res = np.array([m['res'] for m in D['meta']])
y = (res == 'W').astype(int)
meta = D['meta']
print('n', len(res), 'W', y.sum())

# ---------- (1) cluster profile ----------
def profile(cluster_key, k):
    lab = KMeans(n_clusters=k, n_init=50, random_state=0).fit(
        StandardScaler().fit_transform(X_all)).labels_
    Z = StandardScaler().fit_transform(X_all)
    rows = []
    for c in range(k):
        m = lab == c
        rows.append(dict(cluster=int(c), n=int(m.sum()), nW=int(y[m].sum()), nL=int((1 - y[m]).sum()),
                         win_rate=float(y[m].mean())))
    feats = []
    for j, nm in enumerate(names):
        a = X_all[lab == 0, j].mean()
        b = X_all[lab == 1, j].mean()
        pooled = np.sqrt(0.5 * (X_all[lab == 0, j].var() + X_all[lab == 1, j].var())) + 1e-9
        feats.append((nm, float(a), float(b), float((b - a) / pooled)))
    feats.sort(key=lambda t: -abs(t[3]))
    # confound: duration
    dur = np.array([m['n_frames'] for m in meta], float)
    for c in range(k):
        m = lab == c
        rows[c]['mean_frames'] = float(dur[m].mean())
        rows[c]['median_frames'] = float(np.median(dur[m]))
    u, p = stats.mannwhitneyu(dur[lab == 0], dur[lab == 1])
    return dict(k=k, rows=rows, top_sep=feats[:25], dur_mwu_p=float(p))


print('\n=== (1) FULL cluster profiles ===')
profiles = {}
for k in (2, 3):
    pr = profile('full', k)
    profiles[f'full_k{k}'] = pr
    print(f'k={k}:')
    for r in pr['rows']:
        print('   ', r)
    print('   top separators:', [(n, round(d, 2)) for n, a, b, d in pr['top_sep'][:12]])
    print('   duration MWU p =', pr['dur_mwu_p'])

# ---------- (2) horizon scan on teacher behaviour ----------
recs = [json.loads(l) for l in open(RAW, encoding='utf-8') if l.strip()]
matches = {}
for rec in recs:
    matches[rec['match_id']] = json.load(open(os.path.join(REPLAYS, rec['match_id'] + '.json'), encoding='utf-8'))


def tank_track(d, side):
    tr = {0: [], 1: []}
    for fr in d['frames']:
        for t in fr['tanks']:
            if t['side'] == side:
                tr[t['slot']].append(t)
    return tr


def horizon_feats(d, side, T):
    tr = tank_track(d, side)
    L = len(d['frames'])
    hi = min(T, L - 1)
    f = {}
    for s in (0, 1):
        ts = tr[s]
        acts = []
        for i in range(1, hi + 1):
            if ts[i]['alive']:
                acts.append(ts[i]['last_action'])
            elif ts[i - 1]['alive']:
                acts.append(ts[i]['last_action'])
        n = max(len(acts), 1)
        from collections import Counter
        c = Counter(acts)
        f[f's{s}_guard'] = c['guard'] / n
        f[f's{s}_move'] = sum(v for kk, v in c.items() if kk in ('up', 'down', 'left', 'right')) / n
        f[f's{s}_shoot'] = (c['shoot_assault'] + c['shoot_sniper']) / n
        f[f's{s}_sa'] = c['shoot_assault'] / n
        f[f's{s}_ss'] = c['shoot_sniper'] / n
        # forward progress
        fwd_act = ('left' if side == 1 else 'right')
        f[f's{s}_fwdfrac'] = c[fwd_act] / n
        xs = [ts[i]['x'] for i in range(1, hi + 1) if ts[i]['alive']]
        f[f's{s}_x_end'] = float(xs[-1]) if xs else 0.0
        f[f's{s}_x_min'] = float(min(xs)) if xs else 0.0
        f[f's{s}_x_max'] = float(max(xs)) if xs else 0.0
        f[f's{s}_dist_travelled'] = float(sum(abs(ts[i]['x'] - ts[i - 1]['x']) for i in range(2, hi + 1) if ts[i]['alive'] and ts[i - 1]['alive']))
    ds = []
    for i in range(1, hi + 1):
        if tr[0][i]['alive'] and tr[1][i]['alive']:
            ds.append(abs(tr[0][i]['x'] - tr[1][i]['x']) + abs(tr[0][i]['y'] - tr[1][i]['y']))
    f['pair_dist'] = float(np.mean(ds)) if ds else 0.0
    f['pair_max'] = float(np.max(ds)) if ds else 0.0
    return f


def loo_auc(Z, yy, C=0.05, n_perm=200, seed=0):
    loo = LeaveOneOut()
    pred = np.zeros(len(yy))
    for trn, te in loo.split(Z):
        clf = LogisticRegression(C=C, max_iter=1000)
        clf.fit(Z[trn], yy[trn])
        pred[te] = clf.predict_proba(Z[te])[:, 1]
    auc = roc_auc_score(yy, pred)
    rng = np.random.default_rng(seed)
    null = np.zeros(n_perm)
    for i in range(n_perm):
        yp = yy[rng.permutation(len(yy))]
        p2 = np.zeros(len(yy))
        for trn, te in loo.split(Z):
            clf = LogisticRegression(C=C, max_iter=1000)
            clf.fit(Z[trn], yp[trn])
            p2[te] = clf.predict_proba(Z[te])[:, 1]
        null[i] = roc_auc_score(yp, p2)
    return float(auc), float((1 + (null >= auc).sum()) / (n_perm + 1))


print('\n=== (2) teacher horizon scan (windows [1,T]) ===')
scan = []
HOR = [3, 5, 8, 10, 12, 15, 20, 25, 30]
for T in HOR:
    rows = []
    for rec in recs:
        d = matches[rec['match_id']]
        tside = 1 - d['match']['home_side']
        rows.append(horizon_feats(d, tside, T))
    keys = list(rows[0].keys())
    X = np.array([[r[k] for k in keys] for r in rows], float)
    Z = StandardScaler().fit_transform(X)
    res_k = {}
    for k in (2, 3):
        km = KMeans(n_clusters=k, n_init=30, random_state=0).fit(Z)
        lab = km.labels_
        sil = float(silhouette_score(Z, lab))
        tab = np.zeros((k, 2), int)
        for c in range(k):
            tab[c, 0] = int(((lab == c) & (y == 1)).sum())
            tab[c, 1] = int(((lab == c) & (y == 0)).sum())
        chi2, p, dof, exp = stats.chi2_contingency(tab)
        pf = float(stats.fisher_exact(tab)[1]) if k == 2 else None
        res_k[k] = dict(sil=sil, p_chi=float(p), p_fisher=pf, ari=float(adjusted_rand_score(lab, y)),
                        table=tab.tolist())
    auc, pauc = loo_auc(Z, y)
    scan.append(dict(T=T, cluster=res_k, loo_auc=auc, loo_auc_p=pauc))
    print(f' T={T:3d} sil2={res_k[2]["sil"]:.3f} chi2p={res_k[2]["p_chi"]:.3g} fisher={res_k[2]["p_fisher"]} '
          f'ARI2={res_k[2]["ari"]:+.3f} | sil3={res_k[3]["sil"]:.3f} chi2p3={res_k[3]["p_chi"]:.3g} '
          f'| LOO AUC={auc:.3f} (p={pauc:.3f})')

# ---------- (3) own-model behaviour multimodality + per-tick divergence ----------
print('\n=== (3) own model (714a) behaviour & per-tick divergence ===')
own = []
for rec in recs:
    d = matches[rec['match_id']]
    hside = d['match']['home_side']
    tr = tank_track(d, hside)
    L = len(d['frames'])
    acts = []
    for i in range(1, L):
        for s in (0, 1):
            if tr[s][i]['alive'] or tr[s][i - 1]['alive']:
                acts.append(tr[s][i]['last_action'])
    from collections import Counter
    c = Counter(acts)
    n = max(len(acts), 1)
    own.append(dict(guard=c['guard'] / n,
                    move=sum(v for kk, v in c.items() if kk in ('up', 'down', 'left', 'right')) / n,
                    shoot=(c['shoot_assault'] + c['shoot_sniper']) / n,
                    n_frames=L))
own = np.array([[o['guard'], o['move'], o['shoot']] for o in own])
ow = y == 1
for j, nm in enumerate(['own_guard_frac', 'own_move_frac', 'own_shoot_frac']):
    u, p = stats.mannwhitneyu(own[ow, j], own[~ow, j])
    print(f'  {nm}: W={own[ow, j].mean():.3f} L={own[~ow, j].mean():.3f} MWU p={p:.3f}')
Zown = StandardScaler().fit_transform(own)
km = KMeans(n_clusters=2, n_init=30, random_state=0).fit(Zown)
print('  own k=2 cluster sil=', round(float(silhouette_score(Zown, km.labels_)), 3),
      ' table=', [int(((km.labels_ == c) & (y == 1)).sum()) for c in range(2)],
      [int(((km.labels_ == c) & (y == 0)).sum()) for c in range(2)])
# per-tick: distance of own tank x-positions from spawn at tick t, W vs L
tick_prof = []
for t in (5, 10, 15, 20, 25, 30):
    xs = []
    for rec in recs:
        d = matches[rec['match_id']]
        hside = d['match']['home_side']
        tr = tank_track(d, hside)
        L = len(d['frames'])
        if t >= L:
            xs.append(np.nan); continue
        vals = []
        for s in (0, 1):
            if tr[s][t]['alive']:
                vals.append(abs(tr[s][t]['x'] - (1 if hside == 0 else 13)))
        xs.append(float(np.mean(vals)) if vals else np.nan)
    xs = np.array(xs, float)
    ok = ~np.isnan(xs)
    u, p = stats.mannwhitneyu(xs[ok & ow], xs[ok & ~ow])
    tick_prof.append(dict(t=t, mean_progress_W=float(xs[ok & ow].mean()),
                          mean_progress_L=float(xs[ok & ~ow].mean()), mwu_p=float(p), n=int(ok.sum())))
    print(f'  tick {t}: own advance-from-spawn W={xs[ok & ow].mean():.2f} L={xs[ok & ~ow].mean():.2f} MWU p={p:.3f} (n={ok.sum()})')

out = dict(profiles=profiles, horizon_scan=scan,
           own_cluster=dict(sil=float(silhouette_score(Zown, km.labels_)),
                            labels=[int(v) for v in km.labels_],
                            table=[[int(((km.labels_ == c) & (y == 1)).sum()), int(((km.labels_ == c) & (y == 0)).sum())] for c in range(2)]),
           own_tick_progress=tick_prof)
json.dump(out, open(os.path.join(HERE, 'teacher_branch_followup.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('\nsaved teacher_branch_followup.json')
