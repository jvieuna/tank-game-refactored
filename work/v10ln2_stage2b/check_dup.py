#!/usr/bin/env python3
"""Server-side: list qualified models with sha12; flag any sha equal to mixed_bc's."""
import hashlib
from pathlib import Path

Q = Path.home() / "tankgo/ladder/qualified.tsv"
MIXED = Path.home() / "tankgo/v10ln1/models/mixed_bc.onnx"

def sha12(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]

rows = []
for line in Q.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    parts = line.split("\t")
    if len(parts) != 2:
        parts = line.split(None, 1)
    if len(parts) != 2:
        continue
    name, path = parts[0].strip(), Path(parts[1].strip())
    rows.append((name, path, sha12(path) if path.is_file() else "MISSING"))

print("total qualified:", len(rows))
print("missing files:", [n for n, _, s in rows if s == "MISSING"])
ms = sha12(MIXED)
print("mixed_bc sha12:", ms)
dup = [(n, s) for n, _, s in rows if s == ms]
print("QUALIFIED MODELS WITH SAME SHA AS mixed_bc:", dup)
print("--- all rows (sha12 name) ---")
for n, p, s in sorted(rows, key=lambda r: (r[2], r[0])):
    print(f"{s}\t{n}")
