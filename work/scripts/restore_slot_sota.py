#!/usr/bin/env python
"""714a / 714b 共享账号「槽位归属」收兵脚本。

背景
----
714a（yolo 线，TG-54BF）与 714b（yolo2 线，TG-FD2B）是多人共享的线上账号：
  * 槽位上留着自己项目的实验模型 = 策略白送（任何挑战者都能拿去对打）；
  * 多人同时发起对局 = 稳定窗口判据永远过不了；
  * rating 只允许外部 ranked:true 影响，本项目只打 ranked:false。

所以：用完账号必须把 assault / sniper 两槽恢复成该号自己的 SOTA。

用法
----
    python restore_slot_sota.py --check              # 只读探测两号：两槽 sha / 进行中对局 / rating-games
    python restore_slot_sota.py --restore 714a      # 上传 714a 的 SOTA（已是 SOTA 则只 report）
    python restore_slot_sota.py --restore 714b --sota <path>   # 须由归属方(yolo2)指定 SOTA 后才可用

纪律（硬约束）
--------------
  * 本脚本 **不发起任何对局**（不 POST /api/matches），绝不打 ranked；
  * 凭据运行时从 tank-game 侧只读引用，**不打印、不落盘、不进文档**；
  * 714b 的 SOTA 源本脚本 **不硬编码**：未显式给 --sota 时只 report 当前模型并提示归属方；
  * --restore 在两槽已是目标 SOTA 时只 report，不重复上传。

输出：JSON 到 stdout。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import requests

BASE = "https://<SERVER>:20150"  # http 会 301 并丢 POST body，必须 https

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # tank-game

ACCOUNTS = {
    "714a": {
        "team_code": "TG-54BF",
        "owner": "yolo 线",
        "sota_path": Path(
            r"tank-game-yolo/outbox/SOTA/SOTA.onnx"
        ),
        "sota_sha12": "9d99f6de3024",
        "sota_note": "tank-game-yolo/outbox/SOTA/SOTA.onnx",
    },
    "714b": {
        "team_code": "TG-FD2B",
        "owner": "yolo2 线",
        # 本卡不硬编码 714b 的 SOTA 源：须由归属方(yolo2)确认后再补
        "sota_path": None,
        "sota_sha12": None,
        "sota_note": "未硬编码——须归属方(yolo2)指定",
    },
}

# 凭据候选来源：唯一源头在 tank-game 本项目内，兄弟项目一律只读引用、不留副本
# （不在这里写死文件名——用 glob 找，避免路径改名后静默失效）
CRED_GLOBS = [
    "monitor/.secret.json",
    "monitor/*secret*.json",
    "*.secret.json",
    "*secret*.json",
    ".secret.json",
]


def cred_candidates() -> list:
    out = []
    for pat in CRED_GLOBS:
        for p in sorted(ROOT.glob(pat)):
            if p.is_file() and p not in out:
                out.append(p)
    return out


class Abort(Exception):
    pass


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def find_credential_file() -> Path:
    """找到凭据文件（只返回路径，不返回内容、不打印）。"""
    for cand in cred_candidates():
        try:
            d = json.loads(cand.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("password"):
            return cand
    raise Abort(
        "未找到凭据来源文件（在本项目内 glob："
        + ", ".join(CRED_GLOBS)
        + "）。凭据必须留在 tank-game 项目内，不要在兄弟项目放副本。"
    )


def load_password() -> str:
    path = find_credential_file()
    pw = (json.loads(path.read_text(encoding="utf-8")) or {}).get("password")
    if not pw:
        raise Abort("凭据文件里没有 'password' 键")
    return pw  # 只在内存里流转，不打印、不写盘


class Api:
    """登录 + 上传；只读探测走公开接口，不登录。"""

    def __init__(self, username: str, password: str | None = None) -> None:
        self.username = username
        self.s = requests.Session()
        self.token = None
        if password is not None:
            self.login(password)

    def login(self, password: str) -> None:
        r = self.s.post(
            f"{BASE}/api/auth/login",
            json={"username": self.username, "password": password},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        tok = data.get("token") or data.get("access_token")
        if not tok:
            raise Abort(f"login({self.username}) 未返回 token")
        self.token = tok
        self.s.headers["Authorization"] = f"Bearer {tok}"

    def me(self) -> dict:
        r = self.s.get(f"{BASE}/api/auth/me", timeout=30)
        r.raise_for_status()
        return r.json()

    def upload(self, tank_class: str, model: Path) -> int:
        with model.open("rb") as f:
            r = self.s.post(
                f"{BASE}/api/student/model",
                params={"tank_class": tank_class},
                files={"file": (model.name, f, "application/octet-stream")},
                timeout=180,
            )
        r.raise_for_status()
        return r.status_code


def leaderboard() -> list:
    r = requests.get(f"{BASE}/api/overview", timeout=30)
    r.raise_for_status()
    return r.json().get("leaderboard", [])


def live_matches() -> list:
    r = requests.get(f"{BASE}/api/matches", timeout=30)
    r.raise_for_status()
    return r.json().get("live_matches") or []


def account_state(username: str) -> dict:
    team = next((t for t in leaderboard() if t.get("username") == username), None)
    if team is None:
        raise Abort(f"leaderboard 里找不到 username={username}")
    models = team.get("models") or {}
    slots = {}
    for cls in ("assault", "sniper"):
        m = models.get(cls) or {}
        sha = m.get("sha256") or ""
        slots[cls] = {
            "sha256": sha,
            "sha12": sha[:12],
            "filename": m.get("filename"),
            "status": m.get("status"),
            "input_mode": m.get("input_mode"),
            "updated_at": m.get("updated_at"),
        }
    tid = team.get("id")
    live = [m for m in live_matches() if tid in (m.get("home_team_id"), m.get("away_team_id"))]
    meta = ACCOUNTS[username]
    return {
        "account": username,
        "owner": meta["owner"],
        "team_id": tid,
        "team_code": team.get("team_code"),
        "rating": team.get("rating"),
        "games": team.get("games"),
        "wins": team.get("wins"),
        "losses": team.get("losses"),
        "slots": slots,
        "assault_sha12": slots["assault"]["sha12"],
        "sniper_sha12": slots["sniper"]["sha12"],
        "slot_filenames": sorted({slots["assault"]["filename"], slots["sniper"]["filename"]}),
        "live_matches_count": len(live),
        "live_match_ids": [m.get("id") for m in live],
        "live_ranked": any(bool(m.get("ranked")) for m in live),
        "sota_source": meta["sota_note"],
    }


def resolve_sota(username: str, override: str | None) -> tuple[Path | None, str | None]:
    """返回 (模型路径, 期望 sha12)；714b 未指定时返回 (None, None) → 只 report。"""
    meta = ACCOUNTS[username]
    if override:
        return Path(override), None
    if meta["sota_path"] is not None:
        return meta["sota_path"], meta["sota_sha12"]
    return None, None


def do_restore(username: str, state: dict, override: str | None) -> dict:
    model, expect_sha12 = resolve_sota(username, override)
    if model is None:
        state["action"] = (
            "report-only (该号 SOTA 源未硬编码：须归属方指定目标模型后再恢复；本脚本不擅自覆盖)"
        )
        state["needs_owner_input"] = True
        return state
    if not model.is_file():
        raise Abort(f"SOTA 模型不存在: {model}")
    sha = sha256_file(model)
    state["sota_path"] = str(model)
    state["sota_sha256"] = sha
    state["sota_sha12"] = sha[:12]
    if expect_sha12 and sha[:12] != expect_sha12:
        raise Abort(f"SOTA sha12 不符: 实际 {sha[:12]} != 期望 {expect_sha12}，拒绝上传")

    if state["assault_sha12"] == sha[:12] and state["sniper_sha12"] == sha[:12]:
        state["action"] = "already-sota (两槽已是目标 SOTA，只 report 不上传)"
        state["slots_are_sota"] = True
        return state
    state["slots_are_sota"] = False

    if state["live_matches_count"]:
        log(f"警告：{username} 有 {state['live_matches_count']} 场进行中对局 "
            f"{state['live_match_ids']}，上传会改变在用模型 —— 确认后再继续")

    api = Api(username, load_password())
    log(f"[login {username}] OK")
    me = api.me()
    team = me.get("team") or {}
    if team.get("team_name") != username or team.get("team_code") != ACCOUNTS[username]["team_code"]:
        raise Abort(f"身份不符: {team.get('team_name')}/{team.get('team_code')}")

    for cls in ("assault", "sniper"):
        code = api.upload(cls, model)
        log(f"[upload {username} {cls}] HTTP {code}")
    time.sleep(2)

    after = account_state(username)
    state["after_restore"] = after
    if after["assault_sha12"] != sha[:12] or after["sniper_sha12"] != sha[:12]:
        raise Abort(
            f"上传后两槽 sha 不符: assault={after['assault_sha12']} "
            f"sniper={after['sniper_sha12']} vs {sha[:12]}"
        )
    if after["rating"] != state["rating"] or after["games"] != state["games"]:
        log(f"注意：rating/games 变化 {state['rating']}/{state['games']} -> "
            f"{after['rating']}/{after['games']}（本脚本不创建对局，变化应来自外部）")
    state["action"] = "restored (两槽已恢复为该号 SOTA)"
    return state


def main() -> int:
    ap = argparse.ArgumentParser(
        description="714a/714b 槽位收兵：--check 只读探测 / --restore <account> 恢复 SOTA")
    ap.add_argument("--check", action="store_true", help="只读探测两号槽位 sha / 进行中对局 / rating-games")
    ap.add_argument("--restore", choices=sorted(ACCOUNTS), help="上传该号 SOTA 到两槽")
    ap.add_argument("--sota", default=None, help="显式指定 SOTA 模型路径（714b 须由归属方给出）")
    args = ap.parse_args()
    if not args.check and not args.restore:
        ap.error("必须给 --check 或 --restore <account>")

    result = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "api_base": BASE,
        "note": "只读探测用公开接口；--restore 才登录上传；本脚本从不创建对局",
    }
    if args.restore:
        st = account_state(args.restore)
        result[args.restore] = do_restore(args.restore, st, args.sota)
    else:
        for acct in sorted(ACCOUNTS):
            st = account_state(acct)
            st["action"] = "report-only (--check: 只读，不登录、不上传)"
            result[acct] = st
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Abort as exc:
        log(f"[ABORT] {exc}")
        raise SystemExit(2)
