"""Generic SSH command runner via paramiko (Windows has no sshpass).

Usage: python ssh_run.py HOST PORT USER "remote command"
Password comes from env var TANKGO_PW (never argv, never printed).
"""
import os
import sys

import paramiko

host, port, user, command = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
password = os.environ["TANKGO_PW"]
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, port=port, username=user, password=password,
               allow_agent=False, look_for_keys=False, banner_timeout=20, timeout=30)
stdin, stdout, stderr = client.exec_command(command, timeout=3600)
out = stdout.read().decode("utf-8", "replace")
err = stderr.read().decode("utf-8", "replace")
code = stdout.channel.recv_exit_status()
print("=== STDOUT ===")
print(out)
print("=== STDERR ===")
print(err)
print(f"=== EXIT {code} ===")
client.close()
sys.exit(code)
