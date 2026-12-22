"""Cluster teacher behaviour features + association with W/L + LOO predictability.

t_8aa8da40 · preregistered in reports/PREREGISTER-BIMODALITY-MECHANISM.md.
Read-only local data.
"""
import json, os, sys, time
import numpy as np
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.metrics import silhouette_score, adjusted_rand_score, roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneOut

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, 'teacher_behaviour.json'), encoding='utf-8'))
names = D['feature_names']
X_all = np.array(D['X'], dtype=float)
res = np.array([m['res'] for m in D['meta']])
y = (res == 'W').astype(int)
print('n =', len(res), 'W', int(y.sum()), 'L', int((1 - y).sum()))

KS = [2, 3, 4, 5]


def cluster_sweep(X, seed=0):
    Z = StandardScaler().fit_transform(X)
    out = {}
    for k in KS:
        km = KMeans(n_clusters=k, n_init=50, random_state=seed).fit(Z)
        lab = km.labels_
        sil = silhouette_score(Z, lab)
        # association vs W/L
        tab = np.zeros((k, 2), dtype=int)
        for c in range(k):
            tab[c, 0] = int(((lab == c) & (y == 1)).sum())
            tab[c, 1] = int(((lab == c) & (y == 0)).sum())
        chi2, p_chi, dof, exp = stats.chi2_contingency(tab)
        if k == 2:
            _, p_fish = stats.fisher_exact(tab)
        else:
            p_fish = None
        ari = adjusted_rand_score(lab, y)
        out[k] = dict(sil=float(sil), labels=[int(x) for x in lab],
                      table=tab.tolist(), chi2=float(chi2), p_chi=float(p_chi),
                      p_fisher=(float(p_fish) if p_fish is not None else None),
                      ari=float(ari), n_min_cluster=int(np.min(tab.sum(1))))
    return out, Z


def perm_structure(Z, n_perm=2000, seed=0):
    """Column-wise independent permutation null for max silhouette over k=2..5."""
    rng = np.random.default_rng(seed)
    obs_best = None
    obs_sils = {}
    for k in KS:
        km = KMeans(n_clusters=k, n_init=20, random_state=0).fit(Z)
        s = silhouette_score(Z, km.labels_)
        obs_sils[k] = float(s)
    obs_best = max(obs_sils.values())
    null_best = np.zeros(n_perm)
    null_k2 = np.zeros(n_perm)
    Zp = Z.copy()
    n, p = Z.shape
    for i in range(n_perm):
        for j in range(p):
            Zp[:, j] = Z[rng.permutation(n), j]
        best = -1.0
        s2 = 0.0
        for k in KS:
            km = KMeans(n_clusters=k, n_init=5, random_state=0).fit(Zp)
            s = silhouette_score(Zp, km.labels_)
            if k == 2:
                s2 = s
            if s > best:
                best = s
        null_best[i] = best
        null_k2[i] = s2
    p_best = float((1 + (null_best >= obs_best).sum()) / (n_perm + 1))
    p_k2 = float((1 + (null_k2 >= obs_sils[2]).sum()) / (n_perm + 1))
    return dict(obs_sils=obs_sils, obs_best=float(obs_best),
                null_best_mean=float(null_best.mean()), null_best_sd=float(null_best.std()),
                null_best_q95=float(np.quantile(null_best, 0.95)),
                p_best=p_best, p_k2=p_k2,
                null_k2_mean=float(null_k2.mean()), null_k2_q95=float(np.quantile(null_k2, 0.95)))


def ward_check(X, y):
    Z = StandardScaler().fit_transform(X)
    from scipy.spatial.distance import pdist
    from scipy.cluster.hierarchy import linkage, cophenet
    res = {}
    for k in KS:
        ac = AgglomerativeClustering(n_clusters=k, linkage='ward').fit(Z)
        lab = ac.labels_
        sil = silhouette_score(Z, lab)
        tab = np.zeros((k, 2), dtype=int)
        for c in range(k):
            tab[c, 0] = int(((lab == c) & (y == 1)).sum())
            tab[c, 1] = int(((lab == c) & (y == 0)).sum())
        chi2, p, dof, exp = stats.chi2_contingency(tab)
        res[k] = dict(sil=float(sil), ari=float(adjusted_rand_score(lab, y)), p_chi=float(p),
                      table=tab.tolist(), labels=[int(v) for v in lab])
    Zc = linkage(Z, method='ward')
    coph = cophenet(Zc, pdist(Z))[0]
    res['cophenetic'] = float(coph)
    return res


def loo_logreg_auc(Z, y, C=0.1):
    loo = LeaveOneOut()
    pred = np.zeros(len(y))
    for tr, te in loo.split(Z):
        clf = LogisticRegression(C=C, max_iter=500, solver='lbfgs')
        clf.fit(Z[tr], y[tr])
        pred[te] = clf.predict_proba(Z[te])[:, 1]
    auc = roc_auc_score(y, pred)
    return float(auc), pred


def perm_auc(Z, y, n_perm=500, seed=0, C=0.1):
    rng = np.random.default_rng(seed)
    obs, _ = loo_logreg_auc(Z, y, C)
    null = np.zeros(n_perm)
    for i in range(n_perm):
        yp = y[rng.permutation(len(y))]
        null[i], _ = loo_logreg_auc(Z, yp, C)
    p = float((1 + (null >= obs).sum()) / (n_perm + 1))
    return dict(auc=obs, p=p, null_mean=float(null.mean()), null_sd=float(null.std()),
                null_q95=float(np.quantile(null, 0.95)))


def run_group(label, feat_names, do_perm=2000, n_perm_auc=500):
    idx = [names.index(k) for k in feat_names]
    X = X_all[:, idx]
    Z = StandardScaler().fit_transform(X)
    print(f'\n==== {label}: {len(feat_names)} features ====')
    sweep, Zz = cluster_sweep(X)
    for k in KS:
        s = sweep[k]
        print(f'  k={k} sil={s["sil"]:.3f} chi2 p={s["p_chi"]:.3g} fisher={s["p_fisher"]} ARI={s["ari"]:+.3f} table={s["table"]} minsz={s["n_min_cluster"]}')
    perm = perm_structure(Z, n_perm=do_perm)
    print('  perm structure:', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in perm.items()})
    ward = ward_check(X, y)
    for k in KS:
        w = ward[k]
        print(f'  ward k={k} sil={w["sil"]:.3f} ARI={w["ari"]:+.3f} p={w["p_chi"]:.3g} table={w["table"]}')
    print('  ward cophenetic', round(ward['cophenetic'], 3))
    pauc = perm_auc(Z, y, n_perm=n_perm_auc)
    print('  LOO LR AUC:', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in pauc.items()})
    return dict(feature_group=label, n_features=len(feat_names), features=feat_names,
                kmeans=sweep, perm=perm, ward=ward, loo_logreg_auc=pauc)


if __name__ == '__main__':
    groups = D['feature_groups']
    t0 = time.time()
    out = {}
    out['full'] = run_group('FULL (all-match teacher behaviour, primary)', groups['full'])
    out['early'] = run_group('EARLY (ticks 1-10 teacher behaviour)', groups['early'])
    out['meta'] = D['meta']
    out['res'] = res.tolist()
    json.dump(out, open(os.path.join(HERE, 'teacher_branch_stats.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\nsaved teacher_branch_stats.json  elapsed %.1fs' % (time.time() - t0))
