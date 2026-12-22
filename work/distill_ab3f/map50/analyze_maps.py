"""Step 2-4: layout distance matrix, group statistics, permutation tests, clustering.

Reads work/distill_ab3f/map50/maps.json (produced by extract_maps.py).
Writes work/distill_ab3f/map50/stats.json + console report.
"""
import json, os, itertools, random
import numpy as np
from scipy import stats
from scipy.cluster.hierarchy import linkage, fcluster, cophenet
from scipy.spatial.distance import squareform
from sklearn.metrics import silhouette_score, roc_auc_score, adjusted_rand_score
from sklearn.manifold import MDS

HERE = os.path.dirname(os.path.abspath(__file__))
MAPS = os.path.join(HERE, 'maps.json')
OUT = os.path.join(HERE, 'stats.json')
RNG = np.random.default_rng(20261221)
NPERM = 20000

maps = json.load(open(MAPS, encoding='utf-8'))
N = len(maps)
BS = maps[0]['board_size']
print(f'loaded {N} maps, board {BS}x{BS}')

# ---------- representations ----------
# (a) typed grid flattened (0 empty / 1 steel / 2 brick / 3 water) -> Hamming
TYPED = np.array([[v for row in m['grid'] for v in row] for m in maps], dtype=np.int8)
# (b) obstacle position set (any type) -> Jaccard
OBST = np.array([[1 if v != 0 else 0 for v in row] for row in TYPED], dtype=np.int8)
# (c) steel-only position set -> Jaccard (secondary: is the steel skeleton what matters?)
STEEL = np.array([[1 if v == 1 else 0 for v in row] for row in TYPED], dtype=np.int8)

def hamming_matrix(X):
    """fraction of the 225 cells whose type differs."""
    n = len(X)
    D = np.zeros((n, n))
    for a in range(n):
        for b in range(a + 1, n):
            d = np.mean(X[a] != X[b])
            D[a, b] = D[b, a] = d
    return D

def jaccard_matrix(X):
    """1 - |A n B| / |A u B| on the set of cells that are 1."""
    n = len(X)
    D = np.zeros((n, n))
    inter = X.astype(np.int32) @ X.astype(np.int32).T
    sizes = X.sum(axis=1).astype(np.int32)
    for a in range(n):
        for b in range(a + 1, n):
            u = sizes[a] + sizes[b] - inter[a, b]
            D[a, b] = D[b, a] = 1.0 - (inter[a, b] / u if u else 0.0)
    return D

D_typed = hamming_matrix(TYPED)     # PRIMARY
D_obst = jaccard_matrix(OBST)       # secondary
D_steel = jaccard_matrix(STEEL)     # secondary

res = np.array([m['res_jsonl'] for m in maps])
isW = res == 'W'
isL = res == 'L'
my_side = np.array([m['my_side'] for m in maps])
home_side = np.array([m['home_side'] for m in maps])
margin = np.array([m['my_score'] - m['op_score'] for m in maps])

# ---------- duplicate map check ----------
hashes = [m['map_hash'] for m in maps]
dups = len(hashes) - len(set(hashes))
print(f'unique map hashes: {len(set(hashes))}/{N} (duplicates: {dups})')
print(f'unique seeds: {len({m["seed"] for m in maps})}/{N}')

def group_stats(D, name):
    """mean pairwise distance within W, within L, between W and L."""
    iu = np.triu_indices(len(D), 1)
    i, j = iu
    ww = D[i[i < 0], :]  # placeholder
    a, b = iu
    same_W = (isW[a] & isW[b])
    same_L = (isL[a] & isL[b])
    cross = (isW[a] & isL[b]) | (isL[a] & isW[b])
    return dict(
        within_W=dict(mean=float(D[a, b][same_W].mean()), sd=float(D[a, b][same_W].std(ddof=1)), n=int(same_W.sum())),
        within_L=dict(mean=float(D[a, b][same_L].mean()), sd=float(D[a, b][same_L].std(ddof=1)), n=int(same_L.sum())),
        cross=dict(mean=float(D[a, b][cross].mean()), sd=float(D[a, b][cross].std(ddof=1)), n=int(cross.sum())),
        within_all=dict(mean=float(D[a, b][same_W | same_L].mean()), sd=float(D[a, b][same_W | same_L].std(ddof=1)), n=int((same_W | same_L).sum())),
    )

def perm_test(D, nperm=NPERM, seed=20261221):
    """Permutation test on the 'within-group mean < between-group mean' contrast.

    Statistic T = mean(between) - mean(within-pairs). Under H0 (label W/L unrelated
    to layout) the W/L labels are exchangeable across the 50 maps, so we permute the
    labels and recompute T. Two-sided p plus the one-sided 'within < between' p.
    Also runs the same test on the raw W-in vs L-in vs cross contrast:
    T2 = cross - (|W|*within_W + |L|*within_L)/(|W|+|L|)  (weighted mean of within).
    """
    rng = np.random.default_rng(seed)
    nW, nL = int(isW.sum()), int(isL.sum())
    n = len(D)
    a, b = np.triu_indices(n, 1)
    def stat(lab):
        w = lab == 'W'; l = lab == 'L'
        sw = D[a, b][(w[a] & w[b])]
        sl = D[a, b][(l[a] & l[b])]
        cr = D[a, b][((w[a] & l[b]) | (l[a] & w[b]))]
        within = (sw.sum() + sl.sum()) / (len(sw) + len(sl))
        return cr.mean() - within, sw.mean(), sl.mean(), cr.mean()
    obs, ww, ll, cc = stat(res)
    cnt_ge = 0; cnt_le = 0; null = []
    labels = res.copy()
    for _ in range(nperm):
        rng.shuffle(labels)
        t = stat(labels)[0]
        null.append(t)
        if t >= obs: cnt_ge += 1
        if t <= obs: cnt_le += 1
    null = np.array(null)
    return dict(
        obs_T=float(obs), within_W=float(ww), within_L=float(ll), cross=float(cc),
        p_one_sided_within_lt_between=float((cnt_ge + 1) / (nperm + 1)),
        p_two_sided=float((min(cnt_ge, cnt_le) + 1) / (nperm + 1) * 2),
        null_mean=float(null.mean()), null_sd=float(null.std(ddof=1)), nperm=nperm,
    )

def mw_test(D):
    """Mann-Whitney U on the two samples of pairwise distances."""
    a, b = np.triu_indices(len(D), 1)
    within = D[a, b][(isW[a] & isW[b]) | (isL[a] & isL[b])]
    cross = D[a, b][(isW[a] & isL[b]) | (isL[a] & isW[b])]
    u, p = stats.mannwhitneyu(within, cross, alternative='two-sided')
    u1, p1 = stats.mannwhitneyu(within, cross, alternative='less')
    # Cliff's delta / rank-biserial
    delta = 1 - 2 * u / (len(within) * len(cross))
    return dict(U=float(u), p_two_sided=float(p), p_one_sided_within_lt_cross=float(p1),
                cliffs_delta=float(delta), n_within=int(len(within)), n_cross=int(len(cross)))

def clustering(D, name):
    """Hierarchical clustering: does it recover the W/L split?"""
    cond = squareform(D, checks=False)
    Z = linkage(cond, method='average')
    coph, _ = cophenet(Z, cond)
    out = dict(method='average-linkage on the distance matrix', cophenetic_corr=float(coph))
    for k in (2, 3, 4):
        lab = fcluster(Z, k, criterion='maxclust')
        if len(set(lab)) < 2:
            continue
        try:
            sil = float(silhouette_score(D, lab, metric='precomputed'))
        except Exception as e:
            sil = None
            out.setdefault('silhouette_errors', {})[f'k={k}'] = repr(e)[:120]
        ari = float(adjusted_rand_score(res, np.where(isW, 'W', 'L')))
        # per-k ARI vs the W/L partition
        ari_k = float(adjusted_rand_score(np.where(isW, 'W', 'L'), lab))
        # purity of each cluster w.r.t. W/L
        table = {}
        for c in sorted(set(lab)):
            sel = lab == c
            table[int(c)] = dict(n=int(sel.sum()), W=int((sel & isW).sum()), L=int((sel & isL).sum()))
        out[f'k={k}'] = dict(silhouette=sil, ari_vs_WL=ari_k, clusters=table)
    out['ari_partition_vs_itself'] = float(adjusted_rand_score(res, np.where(isW, 'W', 'L')))
    return out, Z

def auc_1nn(D):
    """Leave-one-out nearest-centroid style separation: can layout alone predict W/L?

    decision_i = mean_{j in L, j!=i} d(i,j) - mean_{j in W, j!=i} d(i,j)
    positive => map i is on average CLOSER to W maps than to L maps => predicts W.
    AUC is computed on that decision score against the true W/L label, so AUC=0.5 means
    layout carries no W/L information and AUC=1.0 means perfectly separated.
    """
    y = isW.astype(int)
    dec = np.zeros(len(D))
    for i in range(len(D)):
        wmask = isW.copy(); wmask[i] = False
        lmask = isL.copy(); lmask[i] = False
        dec[i] = D[i][lmask].mean() - D[i][wmask].mean()
    try:
        auc = float(roc_auc_score(y, dec))
    except Exception:
        auc = None
    loo_acc = float(np.mean([(dec[i] > 0) == (y[i] == 1) for i in range(len(y))]))
    return dict(auc=auc, loo_nearest_group_accuracy=loo_acc,
                majority_baseline=float(max(y.mean(), 1 - y.mean())),
                mean_decision_W=float(dec[y == 1].mean()), mean_decision_L=float(dec[y == 0].mean()),
                decision_sd=float(dec.std(ddof=1)))

report = {}
for name, D in [('typed_hamming', D_typed), ('obstacle_jaccard', D_obst), ('steel_jaccard', D_steel)]:
    g = group_stats(D, name)
    report[name] = dict(groups=g, perm=perm_test(D), mw=mw_test(D), auc=auc_1nn(D))
    cl, Z = clustering(D, name)
    report[name]['cluster'] = cl
    if name == 'typed_hamming':
        np.save(os.path.join(HERE, 'D_typed.npy'), D)
        np.save(os.path.join(HERE, 'D_obst.npy'), D_obst)
        np.save(os.path.join(HERE, 'D_steel.npy'), D_steel)
        np.save(os.path.join(HERE, 'Z_typed.npy'), Z)

# ---------- supplementary ----------
supp = {}
# home_side / my_side vs result
tab = {}
for s in sorted(set(my_side.tolist())):
    sel = my_side == s
    tab[f'my_side={s}'] = dict(n=int(sel.sum()), W=int((sel & isW).sum()), L=int((sel & isL).sum()),
                               winrate=float(isW[sel].mean()))
supp['my_side_vs_result'] = tab
ct = np.array([[int(((my_side == s) & (isW)).sum()), int(((my_side == s) & (isL)).sum())] for s in sorted(set(my_side.tolist()))])
if ct.shape == (2, 2):
    chi2, pchi, dof, _ = stats.chi2_contingency(ct)
    orr, pf = stats.fisher_exact(ct)
    supp['my_side_chi2'] = dict(chi2=float(chi2), p=float(pchi), fisher_p=float(pf), table=ct.tolist())
# are my spawns and opponent spawns 180-degree rotations of each other?
spawn_sym = []
for m in maps:
    if not m['my_spawn'] or not m['op_spawn']:
        spawn_sym.append(None); continue
    b = BS - 1
    rot = sorted([(b - x, b - y) for x, y in m['op_spawn']])
    spawn_sym.append(rot == sorted(m['my_spawn']))
supp['spawns_180_rotation_of_each_other'] = dict(n_checked=sum(1 for v in spawn_sym if v is not None),
                                                n_true=int(sum(1 for v in spawn_sym if v)), all_true=all(v for v in spawn_sym if v is not None))
# map-distance vs score margin correlation
iu = np.triu_indices(N, 1)
a, b = iu
# per-map "weirdness": mean distance to the other 49 maps
weird = np.array([(D_typed[i].sum()) / (N - 1) for i in range(N)])
r1, p1 = stats.pearsonr(weird, margin)
r2, p2 = stats.spearmanr(weird, margin)
supp['map_weirdness_vs_margin'] = dict(definition='per-map mean Hamming distance to the other 49 maps',
                                       pearson_r=float(r1), pearson_p=float(p1),
                                       spearman_rho=float(r2), spearman_p=float(p2))
# within-W weirdness vs within-L weirdness
u, pu = stats.mannwhitneyu(weird[isW], weird[isL], alternative='two-sided')
supp['weirdness_W_vs_L'] = dict(mean_W=float(weird[isW].mean()), mean_L=float(weird[isL].mean()),
                                U=float(u), p=float(pu))
# margin vs pairwise distance regression (are closer maps closer games?)
mm = np.abs(margin)
marg_pairs = (mm[a] + mm[b]) / 2
r3, p3 = stats.pearsonr(D_typed[a, b], marg_pairs)
r4, p4 = stats.spearmanr(D_typed[a, b], marg_pairs)
supp['pairwise_distance_vs_mean_abs_margin'] = dict(pearson_r=float(r3), pearson_p=float(p3),
                                                   spearman_rho=float(r4), spearman_p=float(p4))
# obstacle-count only baseline: does the (steel,brick,water) triple separate W/L? (task says already ruled out; reproduce as sanity)
trips = [(m['steel'], m['brick'], m['water']) for m in maps]
uniq = sorted(set(trips))
D_trip = np.zeros((N, N))
for i in range(N):
    for j in range(N):
        D_trip[i, j] = 0.0 if trips[i] == trips[j] else 1.0
supp['obstacle_count_only_perm'] = perm_test(D_trip, nperm=2000)
report['_supplementary'] = supp
report['_meta'] = dict(n_maps=N, n_W=int(isW.sum()), n_L=int(isL.sum()),
                       unique_maps=len(set(hashes)), unique_seeds=len({m['seed'] for m in maps}),
                       sym180_all=all(m['sym180'] for m in maps),
                       walls_union_all=all(m['walls_union_ok'] for m in maps),
                       res_jsonl_matches_replay=all(m['res_jsonl'] == m['res_replay'] for m in maps),
                       obstacle_triples={str(k): int(sum(1 for t in trips if t == k)) for k in uniq})

json.dump(report, open(OUT, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)

# ---------- print ----------
def fmt(g):
    return (f"within_W={g['within_W']['mean']:.4f}+-{g['within_W']['sd']:.4f}(n={g['within_W']['n']}) "
            f"within_L={g['within_L']['mean']:.4f}+-{g['within_L']['sd']:.4f}(n={g['within_L']['n']}) "
            f"cross={g['cross']['mean']:.4f}+-{g['cross']['sd']:.4f}(n={g['cross']['n']}) "
            f"within_all={g['within_all']['mean']:.4f}")

for name in ('typed_hamming', 'obstacle_jaccard', 'steel_jaccard'):
    r = report[name]
    print(f'\n=== {name} ===')
    print('  ', fmt(r['groups']))
    print(f"   perm: obs_T(cross-within)={r['perm']['obs_T']:+.5f} null={r['perm']['null_mean']:+.5f}+-{r['perm']['null_sd']:.5f}"
          f" p1(within<cross)={r['perm']['p_one_sided_within_lt_between']:.4f} p2={r['perm']['p_two_sided']:.4f}")
    print(f"   MWU: U={r['mw']['U']:.0f} p2={r['mw']['p_two_sided']:.4f} p1={r['mw']['p_one_sided_within_lt_cross']:.4f} cliff={r['mw']['cliffs_delta']:+.4f}")
    print(f"   nearest-group: auc={r['auc']['auc']:.4f} loo_acc={r['auc']['loo_nearest_group_accuracy']:.3f} baseline={r['auc']['majority_baseline']:.3f}"
          f" dec_W={r['auc']['mean_decision_W']:+.5f} dec_L={r['auc']['mean_decision_L']:+.5f}")
    c = r['cluster']
    print(f"   cluster: cophenetic={c['cophenetic_corr']:.4f}")
    for k in (2, 3, 4):
        kk = f'k={k}'
        if kk in c:
            sil_s = 'n/a' if c[kk]['silhouette'] is None else f"{c[kk]['silhouette']:.4f}"
            print(f"     {kk}: silhouette={sil_s} ARI_vs_WL={c[kk]['ari_vs_WL']:+.4f} clusters={c[kk]['clusters']}")

print('\n=== supplementary ===')
print('my_side vs result:', supp['my_side_vs_result'])
print('my_side chi2/fisher:', supp['my_side_chi2'])
print('spawns 180-rot of each other:', supp['spawns_180_rotation_of_each_other'])
print('weirdness vs margin:', supp['map_weirdness_vs_margin'])
print('weirdness W vs L:', supp['weirdness_W_vs_L'])
print('pairwise dist vs mean |margin|:', supp['pairwise_distance_vs_mean_abs_margin'])
print('obstacle-count-only perm (sanity):', supp['obstacle_count_only_perm']['obs_T'],
      'p1=', supp['obstacle_count_only_perm']['p_one_sided_within_lt_between'])
print('\nmeta:', report['_meta'])
print('\nwrote', OUT)
