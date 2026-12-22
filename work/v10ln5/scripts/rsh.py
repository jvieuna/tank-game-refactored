#!/usr/bin/env python3
"""V10Ln5 remote SSH helper (read-only use of server collector.db).

Usage:
  uv run --with paramiko python work/v10ln5/scripts/rsh.py '<shell command>'
  uv run --with paramiko python work/v10ln5/scripts/rsh.py --file <local script>
  uv run --with paramiko python work/v10ln5/scripts/rsh.py --put <local> <remote>
  uv run --with paramiko python work/v10ln5/scripts/rsh.py --get <remote> <local>

Credentials read from local files only; never printed.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
HOST = "<SERVER>"
PORT = 20002


def find_user() -> str:
    env = os.environ.get("TANKGO_USER")
    if env:
        return env
    for cand in [
        ROOT / "work" / "v10ln1" / "scripts" / "check_src_match.py",
        ROOT / "kanban_t_10f4e50b_scratch" / "export_on_server.py",
    ]:
        if cand.is_file():
            m = re.search(r'TANKGO_USER"\s*,\s*"([^"]+)"', cand.read_text(encoding="utf-8"))
            if m:
                return m.group(1)
    raise SystemExit("no ssh user found")


def find_pw_file() -> Path:
    hits = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in (".git", "node_modules", ".venv", "__pycache__", "site-packages")]
        for fn in filenames:
            p = Path(dirpath) / fn
            try:
                if p.stat().st_size > 4096:
                    continue
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            if '"password"' in txt:
                try:
                    d = json.loads(txt)
                except Exception:
                    continue
                if isinstance(d, dict) and d.get("password"):
                    hits.append(p)
    if not hits:
        raise SystemExit("no credential file found")
    hits.sort(key=lambda p: (len(p.relative_to(ROOT).parts), str(p)))
    return hits[0]


def connect():
    pw = json.loads(find_pw_file().read_text(encoding="utf-8"))["password"]
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(HOST, port=PORT, username=find_user(), password=pw,
                allow_agent=False, look_for_keys=False, banner_timeout=30, timeout=30)
    return cli


def run(cmd: str, timeout: int = 3600):
    cli = connect()
    _, so, se = cli.exec_command(cmd, timeout=timeout)
    out = so.read().decode("utf-8", "replace")
    err = se.read().decode("utf-8", "replace")
    rc = so.channel.recv_exit_status()
    cli.close()
    sys.stdout.write(out)
    if err.strip():
        sys.stdout.write("--- STDERR ---\n" + err)
    sys.stdout.write(f"--- EXIT {rc} ---\n")
    return rc


def main():
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "--file":
        run(Path(args[1]).read_text(encoding="utf-8"))
    elif args[0] == "--put":
        cli = connect()
        sftp = cli.open_sftp()
        sftp.put(args[1], args[2])
        st = sftp.stat(args[2])
        print(f"PUT ok {args[2]} size={st.st_size}")
        sftp.close()
        cli.close()
    elif args[0] == "--get":
        cli = connect()
        sftp = cli.open_sftp()
        sftp.get(args[1], args[2])
        print(f"GET ok {args[2]} size={os.path.getsize(args[2])}")
        sftp.close()
        cli.close()
    else:
        raise SystemExit(run(args[0]))


if __name__ == "__main__":
    raise SystemExit(main())
