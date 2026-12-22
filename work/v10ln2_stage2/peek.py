import json, pathlib, collections
p = pathlib.Path.home() / "tankgo/ladder/out_stage2/all.jsonl"
recs = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
print("RECORDS", len(recs))
nd = sum(1 for r in recs if r["draws"] > 0)
print("PAIRS_WITH_DRAWS", nd)
print("TOTAL_DRAWS", sum(r["draws"] for r in recs))
print("TOTAL_GAMES", sum(r["n"] for r in recs))
print("N_VALUES", collections.Counter(r["n"] for r in recs))
print("SAMPLE", json.dumps(recs[0], ensure_ascii=False))
# win rate distribution
wrs = sorted(r["wr_a"] for r in recs)
print("WR_MIN", wrs[0], "WR_MED", wrs[len(wrs)//2], "WR_MAX", wrs[-1])
print("WR==0.5 exactly:", sum(1 for w in wrs if abs(w-0.5) < 1e-9))
# how many pairs are "significant dominance" by wilson_lo>0.5
sig = sum(1 for r in recs if r["wilson_lo"] > 0.5)
print("PAIRS_WILSON_LO>0.5 (a dominates b):", sig)
sig_b = sum(1 for r in recs if r["wilson_hi"] < 0.5)
print("PAIRS_WILSON_HI<0.5 (b dominates a):", sig_b)
print("PAIRS_DECISIVE_NONE (0.5 inside CI):", len(recs)-sig-sig_b)
# distinct model count
names = set()
for r in recs:
    names.add(r["a"]); names.add(r["b"])
print("DISTINCT_MODELS", len(names))
