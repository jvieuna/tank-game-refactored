"""tank-game/inbox 目录 watchdog：有新 .md 就打印通知，增量防重复。
常驻进程，每 5 秒扫一次。状态文件记已见文件。
"""
import time
from pathlib import Path

INBOX = Path(r"inbox")
STATE = Path(__file__).with_name("inbox_watch_seen.txt")


def scan(seen):
    if not INBOX.exists():
        return seen
    for f in sorted(INBOX.glob("*.md")):
        if f.name in seen:
            continue
        head = ""
        try:
            for ln in f.read_text(encoding="utf-8").splitlines():
                if ln.startswith("# "):
                    head = ln[2:].strip()
                    break
        except Exception:
            head = "(读取失败)"
        print(f"[INBOX 新消息] {time.strftime('%H:%M:%S')} {f.name}｜{head}｜{f}", flush=True)
        seen.add(f.name)
        with STATE.open("a", encoding="utf-8") as fh:
            fh.write(f.name + "\n")
    return seen


def main():
    seen = set()
    if STATE.exists():
        seen = {ln.strip() for ln in STATE.read_text(encoding="utf-8").splitlines() if ln.strip()}
    print(f"[watchdog] 启动，监视 {INBOX}，已见 {len(seen)} 条", flush=True)
    while True:
        try:
            seen = scan(seen)
        except Exception as e:
            print(f"[watchdog] 扫描异常（继续）：{e}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
