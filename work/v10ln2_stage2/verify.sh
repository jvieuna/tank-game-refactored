echo "--- qualified path check ---"
python3 - <<'PY'
import pathlib
p = pathlib.Path.home() / "tankgo/ladder/qualified.tsv"
lines = [l for l in p.read_text().splitlines() if l.strip()]
bad = []
no_tab = 0
for l in lines:
    parts = l.split("\t")
    if len(parts) < 2:
        no_tab += 1
        bad.append(("NO_TAB", l))
        continue
    mp = pathlib.Path(parts[1])
    if not mp.is_file():
        bad.append(("MISSING", l))
print("QUALIFIED_LINES", len(lines))
print("NO_TAB", no_tab)
print("BAD_PATHS", len(bad))
for b in bad[:10]:
    print("BAD", b)
PY
echo "--- ladder_full.py argparse ---"
grep -nE 'add_argument|stage2|def main' ~/tankgo/ladder/ladder_full.py | head -50
echo "--- running stage2 procs ---"
ps -ef | grep '[l]adder_full' || echo NONE
echo "--- python deps ---"
python3 -c "import torch,onnxruntime,numpy; print('torch',torch.__version__,'ort',onnxruntime.__version__,'numpy',numpy.__version__)"
