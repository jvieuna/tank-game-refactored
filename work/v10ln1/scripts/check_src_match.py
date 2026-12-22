#!/usr/bin/env python3
"""Compare local train/src/tankgo_rl file list + sha256 against a server copy.

Usage:
  uv run --with paramiko python work/v10ln1/scripts/check_src_match.py <server_src_path>
Prints: SERVER_ONLY / LOCAL_ONLY / DIFFERENT / IDENTICAL counts and lists.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT / "train" / "src" / "tankgo_rl"
PW = json.loads((ROOT / "monitor/.secret.json").read_text(encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")
SRCPATH = sys.argv[1] if len(sys.argv) > 1 else "~/tankgo/c/train/src/tankgo_rl"


def local_map():
    out = {}
    for p in sorted(LOCAL.rglob("*.py")):
        rel = str(p.relative_to(LOCAL)).replace("\\", "/")
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


remote_code = f'''
import hashlib, json, os
base = os.path.expanduser("{SRCPATH}")
out = {{}}
for root, dirs, files in os.walk(base):
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    for fn in files:
        if not fn.endswith(".py"):
            continue
        p = os.path.join(root, fn)
        rel = os.path.relpath(p, base)
        with open(p, "rb") as f:
            out[rel] = hashlib.sha256(f.read()).hexdigest()
print(json.dumps(out))
'''

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("<SERVER>", port=20002, username=USER, password=PW,
            allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
_, so, se = cli.exec_command(f"python3 - <<'PYEOF'\n{remote_code}\nPYEOF", timeout=120)
out = so.read().decode("utf-8", "replace")
err = se.read().decode("utf-8", "replace")
rc = so.channel.recv_exit_status()
cli.close()
if rc != 0:
    print("remote failed", rc, err[:400])
    raise SystemExit(1)
remote = json.loads(out.strip().splitlines()[-1])
local = local_map()
server_only = sorted(set(remote) - set(local))
local_only = sorted(set(local) - set(remote))
different = sorted(k for k in set(local) & set(remote) if local[k] != remote[k])
same = sorted(k for k in set(local) & set(remote) if local[k] == remote[k])
res = {"server_path": SRCPATH, "n_local": len(local), "n_server": len(remote),
       "identical": len(same), "different": len(different),
       "server_only": server_only, "local_only": local_only,
       "different_files": different}
Path(ROOT / "work" / "v10ln1" / "meta" / "src_match.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=2))
