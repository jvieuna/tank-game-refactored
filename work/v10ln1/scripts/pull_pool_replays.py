#!/usr/bin/env python3
"""V10Ln1 step 3b: read-only pull of the selected pool replay gz files.

Streams a gzip tar over SSH stdout; NOTHING is written on the server.
Local target: work/v10ln1/replays/pool_replays.tar.gz
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import paramiko

SC = Path(__file__).resolve().parent.parent
PW = json.loads((SC.parent.parent / "monitor/.secret.json").read_text(encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")

pool = json.loads((SC / "meta" / "pool_dump.json").read_text(encoding="utf-8"))
ids = list(dict.fromkeys(pool["pull_match_ids"]))
print(f"pulling {len(ids)} replay files", file=sys.stderr)

id_literal = repr(ids)
remote = f'''python3 - <<'PYEOF'
import sys, tarfile, io, os
ids = {id_literal}
base = os.path.expanduser("~/tankgo/collector/replays")
buf = io.BytesIO()
n = 0
missing = []
with tarfile.open(fileobj=buf, mode="w|gz") as tf:
    for mid in ids:
        p = os.path.join(base, mid + ".json.gz")
        if not os.path.isfile(p):
            missing.append(mid); continue
        with open(p, "rb") as f:
            data = f.read()
        ti = tarfile.TarInfo(mid + ".json.gz")
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
        n += 1
sys.stderr.write("TAR_FILES=%d MISSING=%d\\n" % (n, len(missing)))
if missing: sys.stderr.write("MISSING_SAMPLE=%s\\n" % repr(missing[:5]))
sys.stdout.buffer.write(buf.getvalue())
PYEOF
'''

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("<SERVER>", port=20002, username=USER, password=PW,
            allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
_, stdout, stderr = cli.exec_command(remote, timeout=1800)
raw = stdout.read()
err = stderr.read().decode("utf-8", "replace")
rc = stdout.channel.recv_exit_status()
print("remote stderr:", err.strip())
print("remote exit:", rc)
cli.close()
if rc != 0:
    raise SystemExit(f"remote failed rc={rc}: {err[:500]}")
out_path = SC / "replays" / "pool_replays.tar.gz"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_bytes(raw)
print(f"wrote {out_path} ({len(raw)} bytes)")
