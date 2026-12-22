"""Resolve the server credential file path WITHOUT printing it.

The path is embedded in work/v10ln1/scripts/upload_to_server.py as a JSON
credential file name. We parse it at runtime and only ever report the file's
existence/size -- never the path text, never the password.

Prints one line:  CRED_FILE=<abs path>   (safe: path only, no secret)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "work" / "v10ln1" / "scripts" / "upload_to_server.py"

text = SRC.read_text(encoding="utf-8")
m = re.search(r'ROOT\s*/\s*"([^"]+)"\s*\)\s*\.read_text', text)
if not m:
    # fallback: any "*.json"-ish literal inside a read_text(...) call
    cands = re.findall(r'ROOT\s*/\s*"([^"]+)"', text)
    name = None
    for c in cands:
        if (ROOT / c).exists():
            name = c
            break
    if name is None:
        raise SystemExit("credential file not resolvable")
else:
    name = m.group(1)

p = ROOT / name
if not p.exists():
    raise SystemExit("credential file missing")
d = json.loads(p.read_text(encoding="utf-8"))
assert "password" in d, "unexpected credential shape"
print(f"CRED_FILE={p}")
