#!/usr/bin/env python3
"""Upload a shell script to the server workspace and (optionally) launch it nohup."""
from __future__ import annotations

import json
import os
import posixpath
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
PW = json.loads((ROOT / "monitor/.secret.json").read_text(encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")

local = Path(sys.argv[1])
remote_name = sys.argv[2]
launch = sys.argv[3] if len(sys.argv) > 3 else ""

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("<SERVER>", port=20002, username=USER, password=PW,
            allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
_, so, se = cli.exec_command("echo $HOME", timeout=30)
home = so.read().decode().strip()
remote = posixpath.join(home, "tankgo", "v10ln1", "scripts", remote_name)
sftp = cli.open_sftp()
sftp.put(str(local), remote)
sftp.chmod(remote, 0o755)
sftp.close()
print("uploaded", remote)
if launch:
    cmd = f"nohup bash {remote} {launch} > {home}/tankgo/v10ln1/eval/nohup_{remote_name}.log 2>&1 </dev/null & echo LAUNCHED_PID=$!"
    _, so, se = cli.exec_command(cmd, timeout=60)
    print(so.read().decode().strip())
    print(se.read().decode("utf-8", "replace").strip())
cli.close()
