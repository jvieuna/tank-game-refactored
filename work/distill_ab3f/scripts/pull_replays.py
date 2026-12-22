#!/usr/bin/env python3
"""Read-only pull of the kept replay gz files from bupt collector.

Streams a tar of the needed <match_id>.json.gz straight to stdout over SSH;
NO writes on the server, NO DB modification. SFTP/exec only reads files.
"""
import json
import os
import sys
import tarfile
import io

import paramiko

SC = r"work/distill_ab3f"
PW = json.load(open(r"monitor/.secret.json",
                    encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")
ids = json.load(open(SC + "/meta/kept_match_ids.json", encoding="utf-8"))
print(f"pulling {len(ids)} replay files", file=sys.stderr)

# Embed ids into a server-side python heredoc that streams a tar to stdout.
id_literal = repr(ids)
remote = f'''python3 - <<'PYEOF'
import sys, tarfile, io, gzip, os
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

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("<SERVER>", port=20002, username=USER, password=PW,
          allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
stdin, stdout, stderr = c.exec_command(remote, timeout=600)
raw = stdout.read()
err = stderr.read().decode("utf-8", "replace")
rc = stdout.channel.recv_exit_status()
print("remote stderr:", err.strip())
print("remote exit:", rc)
c.close()
if rc != 0:
    raise SystemExit(f"remote failed rc={rc}: {err[:500]}")
out_path = SC + "/replays/kept_replays.tar.gz"
open(out_path, "wb").write(raw)
print(f"wrote {out_path} ({len(raw)} bytes)")

# validate tar
with tarfile.open(out_path, "r:gz") as tf:
    members = tf.getmembers()
print(f"tar members: {len(members)} (expected {len(ids)})")
