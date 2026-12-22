#!/usr/bin/env python3
"""Read-only pull of selected replay gz files from server collector.

Streams a tar of the exact <match_id>.json.gz files listed in funnel_report.json
over SSH; NO writes on the server, NO DB modification.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SC = HERE.parent
ROOT = SC.parents[1]
sys.path.insert(0, str(ROOT / "work" / "v10ln5" / "scripts"))
import rsh  # noqa: E402

REMOTE_PY = r'''
import base64, io, json, os, sys, tarfile
ids = json.loads(base64.b64decode(sys.argv[1]).decode("utf-8"))
base = os.path.expanduser("~/tankgo/collector/replays")
buf = io.BytesIO()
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
sys.stderr.write("TAR_FILES=%d MISSING=%d\n" % (len(ids) - len(missing), len(missing)))
if missing: sys.stderr.write("MISSING_SAMPLE=%s\n" % repr(missing[:10]))
sys.stdout.buffer.write(buf.getvalue())
'''


def main():
    d = json.loads((SC / "funnel_report.json").read_text(encoding="utf-8"))
    ids = sorted({mid for t in d["targets"] for mid in t.get("pull_match_ids", [])})
    print(f"unique selected matches: {len(ids)}", flush=True)
    b64_ids = base64.b64encode(json.dumps(ids).encode("utf-8")).decode("ascii")
    b64_py = base64.b64encode(REMOTE_PY.encode("utf-8")).decode("ascii")
    cmd = f"python3 -c \"import base64;exec(base64.b64decode('{b64_py}'))\" {b64_ids}"
    cli = rsh.connect()
    _, so, se = cli.exec_command(cmd, timeout=7200)
    raw = so.read()
    err = se.read().decode("utf-8", "replace")
    rc = so.channel.recv_exit_status()
    cli.close()
    print(err.strip(), file=sys.stderr)
    if rc != 0:
        raise SystemExit(f"remote tar failed rc={rc}")
    tar_path = SC / "replays" / "selected_replays.tar.gz"
    tar_path.parent.mkdir(parents=True, exist_ok=True)
    tar_path.write_bytes(raw)
    files_dir = SC / "replays" / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "r:gz") as tf:
        names = tf.getnames()
        tf.extractall(files_dir)
    print(f"wrote {tar_path} ({len(raw)} bytes), extracted {len(names)} gz files to {files_dir}")


if __name__ == "__main__":
    main()
