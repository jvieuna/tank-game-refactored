#!/usr/bin/env python3
"""Pull frozen-set ONNX from server ladder/models into local workspace (read-only source).

Usage: python pull_models.py
Credentials read via work/v10ln5/scripts/rsh.py helpers (never printed).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import paramiko

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = HERE.parent
MODELS = WORK / "models"
MODELS.mkdir(parents=True, exist_ok=True)

# local_name -> server filename
PULL = {
    "tg__cand_best": "tg__cand_best.onnx",
    "tg__cand_e9": "tg__cand_e9.onnx",
    "ab3f_distill_bc__d00d1c": "ab3f_distill_bc__d00d1c.onnx",
    "tg__bc_best__299285": "tg__bc_best__299285.onnx",
    "tg__cand_e3": "tg__cand_e3.onnx",
    "tg__bc_best__01b3e0": "tg__bc_best__01b3e0.onnx",
    "tg__bc_best__f31180": "tg__bc_best__f31180.onnx",
    "tg__bc_best__2276e7": "tg__bc_best__2276e7.onnx",
    "tg__bc_best": "tg__bc_best.onnx",
    "tg__bc_best__dca1f2": "tg__bc_best__dca1f2.onnx",
    "tg__bc_best__f50099": "tg__bc_best__f50099.onnx",
    "tg__best__28cc37": "tg__best__28cc37.onnx",
}


def find_user() -> str:
    env = os.environ.get("TANKGO_USER")
    if env:
        return env
    for cand in [ROOT / "work" / "v10ln1" / "scripts" / "check_src_match.py"]:
        if cand.is_file():
            import re
            m = re.search(r'TANKGO_USER"\s*,\s*"([^"]+)"', cand.read_text(encoding="utf-8"))
            if m:
                return m.group(1)
    raise SystemExit("no ssh user found")


def find_pw() -> str:
    p = ROOT / "monitor/.secret.json"
    return json.loads(p.read_text(encoding="utf-8"))["password"]


def main():
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect("<SERVER>", port=20002, username=find_user(), password=find_pw(),
                allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
    sftp = cli.open_sftp()
    remote_dir = "/home/" + find_user() + "/tankgo/ladder/models"
    out = {}
    for name, fn in PULL.items():
        local = MODELS / (name + ".onnx")
        if local.is_file() and local.stat().st_size > 0:
            h = hashlib.sha256(local.read_bytes()).hexdigest()[:12]
            print(f"SKIP {name} exists sha12={h}")
            out[name] = {"sha12": h, "local": str(local), "remote": f"{remote_dir}/{fn}"}
            continue
        sftp.get(f"{remote_dir}/{fn}", str(local))
        h = hashlib.sha256(local.read_bytes()).hexdigest()[:12]
        print(f"GET  {name} sha12={h} size={local.stat().st_size}")
        out[name] = {"sha12": h, "local": str(local), "remote": f"{remote_dir}/{fn}"}
    sftp.close()
    cli.close()
    (WORK / "pulled_models.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
