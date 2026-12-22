"""Remote helper for t_8aa8da40 (teaching server).

Credentials: TANKGO_USER env + TANKGO_PW_FILE env (JSON with 'password'); never printed.
Usage:
  python remote.py run "<shell cmd>"          # run command, print stdout/stderr
  python remote.py put <local> <remote>       # upload file
  python remote.py get <remote> <local>       # download file
"""
import json, os, sys
import paramiko

HOST, PORT = '<SERVER>', 20002


def conn():
    user = os.environ['TANKGO_USER']
    pw = json.load(open(os.environ['TANKGO_PW_FILE'], encoding='utf-8'))['password']
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=PORT, username=user, password=pw, allow_agent=False,
              look_for_keys=False, banner_timeout=30, timeout=60)
    return c


def main():
    cmd = sys.argv[1]
    c = conn()
    if cmd == 'run':
        sh = sys.argv[2]
        _, out, err = c.exec_command(sh, timeout=7200)
        so = out.read().decode('utf-8', 'replace')
        se = err.read().decode('utf-8', 'replace')
        rc = out.channel.recv_exit_status()
        print(so)
        if se.strip():
            print('--- STDERR ---')
            print(se)
        print(f'--- exit={rc} ---')
    elif cmd == 'put':
        sftp = c.open_sftp()
        sftp.put(sys.argv[2], sys.argv[3])
        print('put ok', sys.argv[3])
    elif cmd == 'get':
        sftp = c.open_sftp()
        sftp.get(sys.argv[2], sys.argv[3])
        print('get ok', sys.argv[3])
    c.close()


if __name__ == '__main__':
    main()
