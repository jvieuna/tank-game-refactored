"""Step 3b/4b: deeper tests.

- bootstrap CI for the within-vs-cross distance gap (how precisely is 'no effect' established)
- spawn-local window distance (5x5 around each spawn) -- does the terrain the model
  actually starts in differ between W and L?
- spawn openness features (open cells within radius r, distance to nearest obstacle)
- supervised classifier (logistic regression on the 225-cell grid, LOO-CV) + permutation test
- MDS 2-D projection figure, W/L different colours
"""
import json, os, warnings
warnings.filterwarnings('ignore')
import numpy as np
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.metrics import roc_auc_score
from sklearn.manifold import MDS
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
maps = json.load(open(os.path.join(HERE, 'maps.json'), encoding='utf-8'))
D = np.load(os.path.join(HERE, 'D_typed.npy'))
D_obst = np.load(os.path.join(HERE, 'D_obst.npy'))
D_steel = np.load(os.path.join(HERE, 'D_steel.npy'))
N = len(maps)
BS = maps[0]['board_size']
res = np.array([m['res_jsonl'] for m in maps])
isW, isL = res == 'W', res == 'L'
y = isW.astype(int)
margin = np.array([m['my_score'] - m['op_score'] for m in maps])
my_side = np.array([m['my_side'] for m in maps])
rng = np.random.default_rng(20261221)
out = {}

a, b = np.triu_indices(N, 1)
same = (isW[a] & isW[b]) | (isL[a] & isL[b])
cross = (isW[a] & isL[b]) | (isL[a] & isW[b])

# ---------- 1. bootstrap CI on the gap (within vs cross), resampling MAPS not pairs ----------
def gap(Dm):
    return Dm[a, b][cross].mean() - Dm[a, b][same].mean()

B = 5000
gaps = []
for _ in range(B):
    idx = rng.integers(0, N, N)
    Dw = D[np.ix_(idx, idx)]
    # exclude pairs where the SAME original map was drawn twice (distance 0 by construction);
    # including them would bias the within-group mean downwards and inflate the gap.
    same_draw = idx[a] == idx[b]
    w = isW[idx]; l = isL[idx]
    s = ((w[a] & w[b]) | (l[a] & l[b])) & ~same_draw
    c = ((w[a] & l[b]) | (l[a] & w[b])) & ~same_draw
    if s.sum() < 10 or c.sum() < 10:
        continue
    gaps.append(Dw[a, b][c].mean() - Dw[a, b][s].mean())
gaps = np.array(gaps)
obs = gap(D)
out['bootstrap_gap'] = dict(
    statistic='mean(cross) - mean(within) on typed-Hamming; bootstrap resamples MAPS (not pairs), '
              'self-pairs from duplicate draws excluded',
    observed=float(obs),
    ci95=[float(np.percentile(gaps, 2.5)), float(np.percentile(gaps, 97.5))],
    boot_sd=float(gaps.std(ddof=1)), n_boot=int(len(gaps)),
    within_group_sd=float(D[a, b][same].std(ddof=1)),
    frac_bootstrap_gap_below_observed=float(np.mean(gaps <= obs)),
    note='CI width vs within-group sd quantifies how large a layout separation would have to be '
         'to be detectable with 50 maps',
)

# ---------- 2. spawn-local window distance ----------
def window(m, cx, cy, r):
    g = m['grid']
    cells = []
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            x, yy = cx + dx, cy + dy
            cells.append(g[yy][x] if 0 <= x < BS and 0 <= yy < BS else -1)
    return cells

def window_matrix(r, which='my'):
    W = np.array([window(m, *(m['my_spawn'][0][:2] if which == 'my' else m['op_spawn'][0][:2]), r) for m in maps], dtype=np.int8)
    n = len(W)
    M = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            M[i, j] = M[j, i] = np.mean(W[i] != W[j])
    return M

for r in (2, 3):
    for which in ('my', 'op'):
        M = window_matrix(r, which)
        s = (isW[a] & isW[b]) | (isL[a] & isL[b])
        c = (isW[a] & isL[b]) | (isL[a] & isW[b])
        # permutation p
        cnt = 0
        obsg = M[a, b][c].mean() - M[a, b][s].mean()
        lab = res.copy()
        for _ in range(5000):
            rng.shuffle(lab)
            w2 = lab == 'W'; l2 = lab == 'L'
            s2 = (w2[a] & w2[b]) | (l2[a] & l2[b])
            c2 = (w2[a] & l2[b]) | (l2[a] & w2[b])
            if M[a, b][c2].mean() - M[a, b][s2].mean() >= obsg:
                cnt += 1
        out[f'spawn_window_r{r}_{which}'] = dict(
            mean_within=float(M[a, b][s].mean()), mean_cross=float(M[a, b][c].mean()),
            gap=float(obsg), p_one_sided=float((cnt + 1) / 5001))

# ---------- 3. spawn openness features ----------
def openness(m, side, rmax=6):
    g = np.array(m['grid'])
    spawns = m['my_spawn'] if side == 'my' else m['op_spawn']
    walls = (g != 0)
    feats = {}
    for k, (x, yy, cls) in enumerate(sorted(spawns, key=lambda t: (t[2] != 'assault', t[1]))):
        open_cnt = {}
        for r in range(1, rmax + 1):
            c = 0
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    xx, y2 = x + dx, yy + dy
                    if 0 <= xx < BS and 0 <= y2 < BS and not walls[y2][xx]:
                        c += 1
            open_cnt[r] = c
        # nearest obstacle by Chebyshev distance
        dmin = 99
        for wy in range(BS):
            for wx in range(BS):
                if walls[wy][wx]:
                    dmin = min(dmin, max(abs(wx - x), abs(wy - yy)))
        tag = 'assault' if cls == 'assault' else 'sniper'
        feats[tag + '_open_r2'] = open_cnt[2]
        feats[tag + '_open_r3'] = open_cnt[3]
        feats[tag + '_open_r4'] = open_cnt[4]
        feats[tag + '_dist_wall'] = dmin
    return feats

feat_rows = [openness(m, 'my') for m in maps]
keys = sorted(feat_rows[0].keys())
out['spawn_openness'] = {}
for k in keys:
    v = np.array([f[k] for f in feat_rows], dtype=float)
    u, p = stats.mannwhitneyu(v[isW], v[isL], alternative='two-sided')
    out['spawn_openness'][k] = dict(mean_W=float(v[isW].mean()), mean_L=float(v[isL].mean()),
                                    U=float(u), p=float(p))

# ---------- 4. supervised classifier on the raw grid + permutation test ----------
X = np.array([[vv for row in m['grid'] for vv in row] for m in maps], dtype=float)
# one-hot encode cell types so the linear model can use them
def onehot(Xi):
    cols = []
    for t in (0, 1, 2, 3):
        cols.append((Xi == t).astype(float))
    return np.hstack(cols)

Xo = onehot(X)
loo = LeaveOneOut()
def cv_auc(Xd, yv):
    clf = LogisticRegression(max_iter=2000, C=0.05)
    prob = cross_val_predict(clf, Xd, yv, cv=loo, method='predict_proba')[:, 1]
    return float(roc_auc_score(yv, prob)), prob

auc_obs, prob_obs = cv_auc(Xo, y)
cnt = 0
null_aucs = []
lab = y.copy()
for _ in range(1000):
    rng.shuffle(lab)
    au, _ = cv_auc(Xo, lab)
    null_aucs.append(au)
    if au >= auc_obs:
        cnt += 1
null_aucs = np.array(null_aucs)
out['supervised_grid_classifier'] = dict(
    model='LogisticRegression(C=0.05, max_iter=2000) on one-hot 225 cells, LOO-CV',
    observed_auc=auc_obs, null_mean=float(null_aucs.mean()), null_sd=float(null_aucs.std(ddof=1)),
    p_one_sided=float((cnt + 1) / 1001), n_perm=1000,
    loo_accuracy=float(np.mean((prob_obs > 0.5) == (y == 1))),
    majority_baseline=float(max(y.mean(), 1 - y.mean())),
)

# Classical MDS / PCoA computed directly from the distance matrix (deterministic,
# exact for the Euclidean part):  D2 = -0.5 * J D^2 J ,  J = I - 11'/n
def classical_mds(Dm, dim=2):
    n = Dm.shape[0]
    D2 = Dm ** 2
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ D2 @ J
    w, V = np.linalg.eigh(B)
    order = np.argsort(w)[::-1]
    w, V = w[order], V[:, order]
    pos = np.clip(w[:dim], 0, None)
    X = V[:, :dim] * np.sqrt(pos)
    evr = float(pos.sum() / max(w[w > 0].sum(), 1e-12))
    return X, evr, w[:6]

XY, EVR, EIG = classical_mds(D)
stress_note = f'classical MDS (PCoA), var explained by 2 axes = {EVR:.3f}'
mds_stress = None
fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
ax = axes[0]
for lab_, color, marker in (('W', '#1f77b4', 'o'), ('L', '#d62728', 's')):
    sel = res == lab_
    ax.scatter(XY[sel, 0], XY[sel, 1], c=color, marker=marker, s=70, alpha=0.85,
               edgecolors='white', linewidths=0.8, label=f'{lab_} (n={int(sel.sum())})')
ax.set_title(f'PCoA of typed-Hamming layout distance ({stress_note})')
ax.set_xlabel('MDS dim 1'); ax.set_ylabel('MDS dim 2'); ax.legend(); ax.grid(alpha=0.25)

# panel 2: within vs cross distance distributions
ax = axes[1]
ax.hist(D[a, b][same], bins=28, alpha=0.6, color='#7f7f7f', density=True, label=f'within-group (n={int(same.sum())})')
ax.hist(D[a, b][cross], bins=28, alpha=0.6, color='#ff7f0e', density=True, label=f'cross W-L (n={int(cross.sum())})')
ax.axvline(D[a, b][same].mean(), color='#333333', ls='--', lw=1.4)
ax.axvline(D[a, b][cross].mean(), color='#b35900', ls='--', lw=1.4)
ax.set_title('Pairwise layout distance: within vs cross (fully overlapping)')
ax.set_xlabel('typed-Hamming distance'); ax.set_ylabel('density'); ax.legend(); ax.grid(alpha=0.25)
plt.tight_layout()
figp = os.path.join(HERE, 'mds_wl.png')
plt.savefig(figp, dpi=150)
out['figure'] = figp
out['mds'] = dict(note=stress_note, eig_top=EIG.tolist(), explained_var_ratio_2d=EVR,
                  coords=XY.tolist(), res=res.tolist(), my_side=my_side.tolist())

json.dump(out, open(os.path.join(HERE, 'stats_deep.json'), 'w', encoding='utf-8'), indent=2, ensure_ascii=False)

print('bootstrap gap:', json.dumps(out['bootstrap_gap'], indent=2))
print('\nspawn window:')
for k in ('spawn_window_r2_my', 'spawn_window_r3_my', 'spawn_window_r2_op', 'spawn_window_r3_op'):
    print(' ', k, out[k])
print('\nspawn openness (W vs L):')
for k, v in out['spawn_openness'].items():
    print(f"  {k:22s} W={v['mean_W']:.2f} L={v['mean_L']:.2f} p={v['p']:.4f}")
print('\nsupervised classifier:', json.dumps(out['supervised_grid_classifier'], indent=2))
print('\nMDS:', stress_note, '-> saved', figp)
