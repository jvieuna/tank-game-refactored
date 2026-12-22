#!/usr/bin/env python3
"""V10Ln1: create the server workspace ~/tankgo/v10ln1/ and upload what the eval needs.

- local train/src/tankgo_rl  -> server ~/tankgo/v10ln1/train/src/tankgo_rl  (fresh, ours)
- local models (onnx)        -> server ~/tankgo/v10ln1/models/<name>
Upload is SFTP put (server-side write into OUR OWN dir only; no other dir touched).
"""
from __future__ import annotations

import hashlib
import json
import os
import posixpath
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / "work" / "v10ln1"
PW = json.loads((ROOT / "monitor/.secret.json").read_text(encoding="utf-8"))["password"]
USER = os.environ.get("TANKGO_USER", "s2025213066")
REMOTE_ROOT = "~/tankgo/v10ln1"

MODELS = {
    # name -> local path
    "residual_fusion_ppo.onnx": "outputs/residual_fusion_ppo.onnx",
    "rule_rush.onnx": "outputs/rule_rush.onnx",
    "rule_defend.onnx": "outputs/rule_defend.onnx",
    "rule_sniper_suppress.onnx": "outputs/rule_sniper_suppress.onnx",
    "koth_aggressive.onnx": "outputs/koth_aggressive.onnx",
    "teacher_crit_faithful.onnx": "outputs/teacher/teacher_crit_faithful.onnx",
    "teacher_combined.onnx": "outputs/teacher/teacher_combined.onnx",
    "teacher_crit_sniper.onnx": "outputs/teacher/teacher_crit_sniper.onnx",
    "teacher_home_camp.onnx": "outputs/teacher/teacher_home_camp.onnx",
    "goodd_assault.onnx": "outputs/goodd/baseline_assault.onnx",
    "goodd_sniper.onnx": "outputs/goodd/baseline_sniper.onnx",
    "mixed_bc.onnx": "work/v10ln1/runs/mixed_bc/bc_best.onnx",
    "prev_ab3f_bc.onnx": "work/distill_ab3f/runs/ab3f_bc/bc_best.onnx",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect("<SERVER>", port=20002, username=USER, password=PW,
                allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
    _, so, se = cli.exec_command("echo $HOME", timeout=30)
    home = so.read().decode().strip()
    cli.close()
    remote_base = posixpath.join(home, "tankgo", "v10ln1")
    sftp_cmd = f"mkdir -p {remote_base}/train/src/tankgo_rl {remote_base}/models {remote_base}/eval {remote_base}/scripts"

    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect("<SERVER>", port=20002, username=USER, password=PW,
                allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
    _, so, se = cli.exec_command(sftp_cmd, timeout=60)
    so.read(); err = se.read().decode("utf-8", "replace")
    if so.channel.recv_exit_status() != 0:
        raise SystemExit("mkdir failed: " + err)

    sftp = cli.open_sftp()

    def put(local: Path, remote: str):
        sftp.put(str(local), remote)
        return sha(local)

    manifest = {"remote_base": remote_base, "src_files": [], "models": {}}
    src_root = ROOT / "train" / "src" / "tankgo_rl"
    for p in sorted(src_root.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        rel = str(p.relative_to(src_root)).replace("\\", "/")
        remote = posixpath.join(remote_base, "train/src/tankgo_rl", rel)
        d = posixpath.dirname(remote)
        try:
            sftp.mkdir(d)
        except IOError:
            pass
        h = put(p, remote)
        manifest["src_files"].append({"rel": rel, "sha256": h})
    for name, rel in MODELS.items():
        lp = ROOT / rel
        if not lp.exists():
            print("MISSING LOCAL MODEL", rel)
            continue
        remote = posixpath.join(remote_base, "models", name)
        h = put(lp, remote)
        manifest["models"][name] = {"local": rel, "sha256": h,
                                    "bytes": lp.stat().st_size}
        print(f"model {name} {lp.stat().st_size/1e6:.1f}MB sha={h[:12]}")
    sftp.close()
    cli.close()
    (HERE / "meta" / "server_upload_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"uploaded {len(manifest['src_files'])} src files, "
          f"{len(manifest['models'])} models -> {remote_base}")


if __name__ == "__main__":
    main()
