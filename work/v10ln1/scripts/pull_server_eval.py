#!/usr/bin/env python3
"""Pull the server eval results back to the local work/v10ln1/eval_server/ dir."""
from __future__ import annotations

import json
import os
import posixpath
import stat
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "work" / "v10ln1"
PW = json.loads((ROOT / "monitor/.secret.json").read_text(encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")
REMOTE_EVAL = "~/tankgo/v10ln1/eval"
LOCAL = HERE / "eval_server"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("<SERVER>", port=20002, username=USER, password=PW,
            allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
_, so, se = cli.exec_command("echo $HOME", timeout=30)
home = so.read().decode().strip()
cli.close()

base = posixpath.join(home, "tankgo", "v10ln1", "eval")
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("<SERVER>", port=20002, username=USER, password=PW,
            allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
sftp = cli.open_sftp()
n = 0
for folder in ("eval100", "eval_diag"):
    try:
        names = sftp.listdir(posixpath.join(base, folder))
    except IOError:
        continue
    LOCAL.joinpath(folder).mkdir(parents=True, exist_ok=True)
    for nm in names:
        if not nm.endswith(".json"):
            continue
        rp = posixpath.join(base, folder, nm)
        lp = LOCAL / folder / nm
        sftp.get(rp, str(lp))
        n += 1
        print("got", folder, nm)
# logs
try:
    sftp.get(posixpath.join(base, "nohup_eval_server.sh.log"),
             str(LOCAL / "nohup_eval_server.sh.log"))
except IOError:
    pass
sftp.close()
cli.close()
print(f"pulled {n} json files -> {LOCAL}")
