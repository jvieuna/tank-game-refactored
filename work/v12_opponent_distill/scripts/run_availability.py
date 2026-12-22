#!/usr/bin/env python3
"""Run the read-only server availability scan and save funnel_report.json locally."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "work" / "v10ln5" / "scripts"))
import rsh  # noqa: E402

SCRIPT = HERE / "availability_server.py"
OUT = HERE.parent / "funnel_report.json"


def main():
    import base64
    b64 = base64.b64encode(SCRIPT.read_bytes()).decode("ascii")
    # pass via base64 to avoid remote shell (zsh) parsing Python quotes
    cmd = f"echo {b64} | base64 -d | python3 -"
    cli = rsh.connect()
    _, so, se = cli.exec_command(cmd, timeout=7200)
    raw = so.read()
    err = se.read().decode("utf-8", "replace")
    rc = so.channel.recv_exit_status()
    cli.close()
    if err.strip():
        print(err, file=sys.stderr)
    if rc != 0:
        raise SystemExit(f"remote availability scan failed rc={rc}")
    data = json.loads(raw.decode("utf-8"))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    for t in data["targets"]:
        print(f"  {t['sha12']} {t['role']}: {t.get('availability')} "
              f"raw={t.get('raw_matches_with_replay')} la={t.get('replay_matches_with_last_action')} "
              f"samples={t.get('samples_with_last_action')} gated={t.get('after_static_gates')} "
              f"sel={t.get('selected_matches')} cap={t.get('cap_decision')}")


if __name__ == "__main__":
    main()
