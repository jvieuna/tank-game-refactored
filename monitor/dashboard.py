#!/usr/bin/env python3
"""TankGo 训练进程监看 dashboard。

本地 Web 服务，通过 SSH 拉教学服务器上被手动登记进程的：
  - 存活状态（pid 是否还在）
  - 日志进度（用任务里配的 progress_regex 从日志尾部抓 [cur/total]）
  - 最近几行日志

任务不自动发现，全部手动登记在 tasks.json。通过 /add 页面或 POST /api/tasks 添加。

启动：
    uv run --with flask --with paramiko python dashboard.py
    然后浏览器打开 http://127.0.0.1:8899
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import paramiko
from flask import Flask, jsonify, request, Response

HERE = Path(__file__).resolve().parent
TASKS_FILE = HERE / "tasks.json"
SECRET_FILE = HERE / ".secret.json"

app = Flask(__name__)

# 状态缓存：task_id -> 最新探测结果
_lock = threading.Lock()
_state: dict[str, dict] = {}
_hist: dict[str, list] = {}  # task_id -> [(ts, cur, total)] 用于算速度/ETA


def load_tasks():
    if not TASKS_FILE.exists():
        return []
    return json.loads(TASKS_FILE.read_text(encoding="utf-8")).get("tasks", [])


def save_tasks(tasks):
    TASKS_FILE.write_text(json.dumps({"tasks": tasks}, ensure_ascii=False, indent=2),
                          encoding="utf-8")


def get_password():
    if SECRET_FILE.exists():
        return json.loads(SECRET_FILE.read_text(encoding="utf-8")).get("password", "")
    return os.environ.get("TANKGO_SSH_PASS", "")


def connect(host, port, user):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, int(port), user, get_password(), timeout=15,
              allow_agent=False, look_for_keys=False, banner_timeout=15)
    return c


def probe(task):
    """连服务器，返回该任务的最新状态。"""
    tid = task["id"]
    host = task["host"]
    port = task["port"]
    user = task["user"]
    pid_file = task["pid_file"]
    log_path = task["log_path"]
    prog_re = task.get("progress_regex")

    res = {"id": tid, "alive": False, "pid": None, "cur": None, "total": None,
           "pct": None, "log_tail": [], "error": None, "ts": time.time(),
           "eta_sec": None, "rate": None}
    try:
        c = connect(host, port, user)
        # 一条命令取：pid、进程是否活、日志尾、进度
        cmd = (
            "PID=$(cat {pidf} 2>/dev/null | head -1); "
            "echo \"PID=$PID\"; "
            "if [ -n \"$PID\" ] && kill -0 \"$PID\" 2>/dev/null; then echo ALIVE=1; else echo ALIVE=0; fi; "
            "echo '===LOGBEGIN==='; "
            "tail -c 8000 {log} 2>/dev/null; "
            "echo '===LOGEND==='"
        ).format(pidf=pid_file, log=log_path)
        i, o, e = c.exec_command(cmd, timeout=25)
        out = o.read().decode(errors="replace")
        c.close()

        # 解析
        pidm = re.search(r"PID=(\S*)", out)
        if pidm and pidm.group(1):
            res["pid"] = pidm.group(1)
        res["alive"] = "ALIVE=1" in out
        logtxt = ""
        if "===LOGBEGIN===" in out and "===LOGEND===" in out:
            logtxt = out.split("===LOGBEGIN===", 1)[1].split("===LOGEND===", 1)[0]
        lines = [ln for ln in logtxt.strip().splitlines() if ln.strip()]
        res["log_tail"] = lines[-6:]

        # 进度：从头扫，取最后一个匹配
        if prog_re and lines:
            pat = re.compile(prog_re)
            last = None
            for ln in lines:
                m = pat.search(ln)
                if m:
                    last = m
            if last:
                groups = last.groups()
                if len(groups) >= 2:
                    res["cur"] = int(groups[0])
                    res["total"] = int(groups[1])
                elif len(groups) == 1:
                    res["cur"] = int(groups[0])
                    res["total"] = task.get("total_updates")
                if res["cur"] is not None and res["total"]:
                    res["pct"] = round(res["cur"] / res["total"] * 100, 1)
                    # 速度 + ETA（用历史）
                    with _lock:
                        h = _hist.setdefault(tid, [])
                        h.append((res["ts"], res["cur"]))
                        h[:] = h[-30:]
                        if len(h) >= 2 and h[-1][0] > h[0][0]:
                            dcur = h[-1][1] - h[0][1]
                            dt = h[-1][0] - h[0][0]
                            if dcur > 0 and dt > 0:
                                rate = dcur / dt  # updates/sec
                                res["rate"] = round(rate * 60, 2)  # per min
                                remain = res["total"] - res["cur"]
                                res["eta_sec"] = int(remain / rate) if rate > 0 else None
    except Exception as ex:
        res["error"] = f"{type(ex).__name__}: {ex}"

    with _lock:
        _state[tid] = res
    return res


def probe_all():
    tasks = load_tasks()
    for t in tasks:
        try:
            probe(t)
        except Exception as ex:
            with _lock:
                _state[t["id"]] = {"id": t["id"], "error": str(ex), "ts": time.time()}


def poller():
    while True:
        try:
            probe_all()
        except Exception:
            pass
        time.sleep(8)


@app.route("/api/tasks")
def api_tasks():
    return jsonify(load_tasks())


@app.route("/api/tasks", methods=["POST"])
def api_add_task():
    body = request.get_json(force=True)
    req = ["id", "name", "host", "port", "user", "pid_file", "log_path"]
    for k in req:
        if k not in body:
            return jsonify({"ok": False, "error": f"missing field: {k}"}), 400
    tasks = load_tasks()
    if any(t["id"] == body["id"] for t in tasks):
        return jsonify({"ok": False, "error": "id exists"}), 409
    tasks.append({k: body[k] for k in req} | {"progress_regex": body.get("progress_regex"),
                                             "total_updates": body.get("total_updates"),
                                             "note": body.get("note", "")})
    save_tasks(tasks)
    probe_all()
    return jsonify({"ok": True})


@app.route("/api/tasks/<tid>", methods=["DELETE"])
def api_del_task(tid):
    tasks = [t for t in load_tasks() if t["id"] != tid]
    save_tasks(tasks)
    with _lock:
        _state.pop(tid, None)
        _hist.pop(tid, None)
    return jsonify({"ok": True})


@app.route("/api/status")
def api_status():
    tasks = load_tasks()
    with _lock:
        data = []
        for t in tasks:
            s = dict(_state.get(t["id"], {"id": t["id"], "error": "not probed yet"}))
            s["name"] = t["name"]
            s["progress_regex"] = t.get("progress_regex")
            data.append(s)
    return jsonify(data)


@app.route("/api/refresh")
def api_refresh():
    probe_all()
    return api_status()


@app.route("/")
def index():
    return Response(HTML, mimetype="text/html")


HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TankGo 训练监看</title>
<style>
  :root{--bg:#0e1116;--card:#171c24;--fg:#e6edf3;--dim:#8b949e;--accent:#3fb950;--warn:#d29922;--err:#f85149;--bar:#238636;--bar-bg:#21262d;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;padding:24px}
  h1{font-size:18px;font-weight:600;margin:0 0 4px}
  .sub{color:var(--dim);font-size:12px;margin-bottom:20px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px}
  .card{background:var(--card);border:1px solid #21262d;border-radius:10px;padding:16px}
  .row{display:flex;justify-content:space-between;align-items:center}
  .name{font-weight:600;font-size:15px}
  .badge{font-size:11px;padding:2px 8px;border-radius:20px;font-weight:600}
  .b-alive{background:#12261a;color:var(--accent)}
  .b-done{background:#1c2333;color:#58a6ff}
  .b-dead{background:#2d1214;color:var(--err)}
  .b-err{background:#2d2412;color:var(--warn)}
  .bar-wrap{background:var(--bar-bg);border-radius:6px;height:22px;margin:12px 0 8px;overflow:hidden;position:relative}
  .bar{height:100%;background:linear-gradient(90deg,#238636,#3fb950);width:0;transition:width .6s ease;border-radius:6px}
  .bar.done{background:linear-gradient(90deg,#1f6feb,#58a6ff)}
  .bar-txt{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;text-shadow:0 1px 2px #000}
  .meta{display:flex;gap:16px;color:var(--dim);font-size:12px;margin-bottom:8px}
  .meta b{color:var(--fg);font-weight:600}
  pre{background:#0b0e13;border:1px solid #21262d;border-radius:6px;padding:8px;margin:8px 0 0;font-size:11px;line-height:1.45;color:#adbac7;overflow:auto;max-height:110px;white-space:pre-wrap;word-break:break-all}
  .err{color:var(--err);font-size:12px}
  form{background:var(--card);border:1px solid #21262d;border-radius:10px;padding:16px;margin-top:24px;display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
  form h2{grid-column:1/-1;font-size:14px;margin:0 0 4px}
  input{background:#0b0e13;border:1px solid #30363d;border-radius:6px;padding:7px 9px;color:var(--fg);font-size:13px;width:100%}
  input::placeholder{color:#484f58}
  .full{grid-column:1/-1}
  button{grid-column:1/-1;justify-self:start;background:#238636;border:0;color:#fff;padding:8px 20px;border-radius:6px;font-size:13px;cursor:pointer;font-weight:600}
  button:hover{background:#2ea043}
  .del{background:none;border:0;color:#484f58;cursor:pointer;font-size:12px;padding:2px 6px}
  .del:hover{color:var(--err)}
  #tick{color:#484f58;font-size:11px;margin-top:8px}
</style>
</head>
<body>
<h1>TankGo 训练监看</h1>
<div class="sub">手动登记的教学服务器进程 · 通过 SSH 拉日志/存活 · 每 8 秒刷新</div>
<div class="grid" id="grid"></div>
<div id="tick"></div>

<form id="addform">
  <h2>手动添加任务</h2>
  <input name="id" placeholder="id (唯一, 如 ppo_v2_split)" required>
  <input name="name" placeholder="显示名 (如 PPO · split 双兵种)" required>
  <input name="host" placeholder="host (<SERVER>)" value="<SERVER>" required>
  <input name="port" placeholder="port (20002)" value="20002" required>
  <input name="user" placeholder="user (学号)" required>
  <input name="pid_file" placeholder="pid 文件 (~/tankgo/runs/xx.pid)" required>
  <input name="log_path" placeholder="日志路径 (~/tankgo/runs/xx.log)" required class="full">
  <input name="progress_regex" placeholder="进度正则 (如 \[u(\d+)/(\d+)\])" class="full">
  <input name="note" placeholder="备注 (可选)" class="full">
  <button type="submit">添加</button>
</form>

<script>
function badge(s){
  if(s.error) return '<span class="badge b-err">ERROR</span>';
  if(s.alive) return '<span class="badge b-alive">RUNNING</span>';
  if(s.pct!=null && s.pct>=100) return '<span class="badge b-done">DONE</span>';
  if(s.pid) return '<span class="badge b-dead">STOPPED</span>';
  return '<span class="badge b-err">NO PID</span>';
}
function fmtDur(sec){
  if(sec==null) return '—';
  sec=Math.round(sec); let h=Math.floor(sec/3600),m=Math.floor(sec%3600/60),s=sec%60;
  if(h) return h+'h'+m+'m'; if(m) return m+'m'+s+'s'; return s+'s';
}
function render(items){
  const g=document.getElementById('grid');
  if(!items.length){g.innerHTML='<div class="sub">还没有任务。用下面表单添加。</div>';return;}
  g.innerHTML=items.map(s=>{
    const pct=s.pct!=null?Math.min(100,s.pct):0;
    const done=pct>=100;
    const barCls='bar'+(done?' done':'');
    const barTxt=s.pct!=null?`${s.cur}/${s.total} · ${pct}%`:(s.alive?'运行中(无进度)':'—');
    const meta=`
      <div class="meta">
        <span>PID <b>${s.pid||'—'}</b></span>
        <span>速度 <b>${s.rate!=null?s.rate+'/min':'—'}</b></span>
        <span>剩余 <b>${fmtDur(s.eta_sec)}</b></span>
      </div>`;
    const log=(s.log_tail&&s.log_tail.length)?`<pre>${s.log_tail.map(x=>x.replace(/[<>&]/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;'}[c]))).join('\n')}</pre>`:'';
    const err=s.error?`<div class="err">${s.error}</div>`:'';
    return `<div class="card">
      <div class="row"><span class="name">${s.name}</span>
        <span>${badge(s)} <button class="del" data-id="${s.id}" title="移除">✕</button></span></div>
      <div class="bar-wrap"><div class="${barCls}" style="width:${pct}%"></div><div class="bar-txt">${barTxt}</div></div>
      ${meta}${err}${log}
    </div>`;
  }).join('');
  g.querySelectorAll('.del').forEach(b=>b.onclick=async()=>{
    if(confirm('移除 '+b.dataset.id+' ?')){await fetch('/api/tasks/'+b.dataset.id,{method:'DELETE'});refresh();}
  });
}
async function refresh(){
  try{
    const r=await fetch('/api/status'); const d=await r.json(); render(d);
    document.getElementById('tick').textContent='最后刷新 '+new Date().toLocaleTimeString();
  }catch(e){document.getElementById('tick').textContent='刷新失败: '+e;}
}
document.getElementById('addform').onsubmit=async(ev)=>{
  ev.preventDefault();
  const fd=new FormData(ev.target);
  const body={}; fd.forEach((v,k)=>{if(v!=='')body[k]=v;});
  const r=await fetch('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const j=await r.json();
  if(!j.ok){alert('添加失败: '+(j.error||''));return;}
  ev.target.reset(); await fetch('/api/refresh'); refresh();
};
refresh(); setInterval(refresh, 8000);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    # 先探一遍
    probe_all()
    threading.Thread(target=poller, daemon=True).start()
    print("Dashboard: http://127.0.0.1:8899")
    app.run(host="127.0.0.1", port=8899, threaded=True)
