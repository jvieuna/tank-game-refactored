"""V10Ln4-B融 local SSH driver.

Loads credentials from the project credential file (path resolved from the
V10Ln1 upload script) and the user from TANKGO_USER env or the same script.
Never prints the password.

Subcommands:
  run "<shell>"     -> print stdout/stderr/exit
  put <l> <r>
  get <r> <l>
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import paramiko

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
HOST, PORT = "<SERVER>", 20002


def _cred_path() -> Path:
    text = (ROOT / "work" / "v10ln1" / "scripts" / "upload_to_server.py").read_text(encoding="utf-8")
    for c in re.findall(r'ROOT\s*/\s*"([^"]+)"', text):
        p = ROOT / c
        if not p.is_file():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and "password" in d:
            return p
    raise SystemExit("credential file not found")


def _user() -> str:
    u = os.environ.get("TANKGO_USER")
    if u:
        return u
    text = (ROOT / "work" / "v10ln1" / "scripts" / "upload_to_server.py").read_text(encoding="utf-8")
    m = re.search(r'TANKGO_USER",\s*"([^"]+)"', text)
    return m.group(1)


def conn():
    pw = json.loads(_cred_path().read_text(encoding="utf-8"))["password"]
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=PORT, username=_user(), password=pw, allow_agent=False,
              look_for_keys=False, banner_timeout=30, timeout=60)
    return c


def remote_home(c) -> str:
    """Resolve the server $HOME over SSH (never hardcode the username)."""
    _, o, _ = c.exec_command("echo $HOME", timeout=30)
    return o.read().decode().strip()


def rp(c, rel: str) -> str:
    """Build an absolute remote path under the server $HOME."""
    if rel.startswith("/"):
        return rel
    return remote_home(c).rstrip("/") + "/" + rel.lstrip("/")


def main():
    cmd = sys.argv[1]
    c = conn()
    try:
        if cmd == "run":
            sh = sys.argv[2]
            _, out, err = c.exec_command(sh, timeout=7200)
            so = out.read().decode("utf-8", "replace")
            se = err.read().decode("utf-8", "replace")
            rc = out.channel.recv_exit_status()
            sys.stdout.write(so)
            if se.strip():
                sys.stdout.write("--- STDERR ---\n" + se)
            sys.stdout.write(f"--- exit={rc} ---\n")
        elif cmd == "put":
            sftp = c.open_sftp()
            sftp.put(sys.argv[2], rp(c, sys.argv[3]))
            sftp.close()
            print("put ok", sys.argv[3])
        elif cmd == "get":
            sftp = c.open_sftp()
            sftp.get(rp(c, sys.argv[2]), sys.argv[3])
            sftp.close()
            print("get ok", sys.argv[3])
        elif cmd == "pushrun":
            # put <local> <remote-rel-under-HOME> then run `python3 <remote>` there
            local, remote = sys.argv[2], sys.argv[3]
            rpath = rp(c, remote)
            sftp = c.open_sftp()
            sftp.put(local, rpath)
            sftp.close()
            _, out, err = c.exec_command(f"python3 {rpath}", timeout=7200)
            so = out.read().decode("utf-8", "replace")
            se = err.read().decode("utf-8", "replace")
            rc = out.channel.recv_exit_status()
            sys.stdout.write(so)
            if se.strip():
                sys.stdout.write("--- STDERR ---\n" + se)
            sys.stdout.write(f"--- exit={rc} ---\n")
        elif cmd == "pushrunsh":
            # put <local> <remote-rel-under-HOME> then run `bash <remote>` there
            local, remote = sys.argv[2], sys.argv[3]
            rpath = rp(c, remote)
            sftp = c.open_sftp()
            sftp.put(local, rpath)
            sftp.close()
            _, out, err = c.exec_command(f"bash {rpath}", timeout=7200)
            so = out.read().decode("utf-8", "replace")
            se = err.read().decode("utf-8", "replace")
            rc = out.channel.recv_exit_status()
            sys.stdout.write(so)
            if se.strip():
                sys.stdout.write("--- STDERR ---\n" + se)
            sys.stdout.write(f"--- exit={rc} ---\n")
        elif cmd == "putmkdir":
            # put <local> <remote-rel-under-HOME>; mkdir -p its parent first
            local, remote = sys.argv[2], sys.argv[3]
            rpath = rp(c, remote)
            _, o, e = c.exec_command(f"mkdir -p $(dirname {rpath})", timeout=60)
            o.read(); e.read()
            sftp = c.open_sftp()
            sftp.put(local, rpath)
            sftp.close()
            print("put ok", rpath)
    finally:
        c.close()


if __name__ == "__main__":
    main()
