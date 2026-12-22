#!/usr/bin/env python3
"""TankGo 离线回放本地服务器（仅标准库，绑定 127.0.0.1）。

- 静态服务本目录：offline.html / app.offline.js / scene.js / vendor/three/ / styles.css
- .json.gz 回放自动加 Content-Encoding: gzip，浏览器 fetch().json() 透明解压
- 不访问线上 API，不写任何数据

用法：
    python serve.py                 # http://127.0.0.1:8765/offline.html
    python serve.py --port 9000
    python serve.py --replay replays/xxx.json.gz   # 打印可直接打开的 URL
"""

import argparse
import functools
import http.server
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))


class ReplayIndexHandler(http.server.SimpleHTTPRequestHandler):
    """把 /replays/ 目录页里的 .json/.json.gz 链接改成 offline.html?replay=...

    默认 SimpleHTTPRequestHandler 的目录索引直接链到文件本身 →
    点击后浏览器显示/下载 JSON，而不是进入回放界面。
    """

    def list_directory(self, path):
        from html import escape
        try:
            names = os.listdir(path)
        except OSError:
            return self.send_error(404, "No permission to list directory")
        names.sort(key=lambda n: n.lower())
        displaypath = escape(urllib.parse.unquote(self.path), quote=True)
        rows = []
        for name in names:
            if name.startswith('.'):
                continue
            full = os.path.join(path, name)
            if os.path.isdir(full):
                href = urllib.parse.quote(name) + '/'
                label = name + '/'
            elif name.lower().endswith(('.json', '.json.gz')):
                rel = urllib.parse.quote('/replays/' + name, safe='/')
                href = '/offline.html?replay=' + rel
                label = '▶ ' + name
            else:
                href = urllib.parse.quote(name)
                label = name
            rows.append(f'<li><a href="{href}">{escape(label)}</a></li>')
        body = ('<!DOCTYPE html><html><head><meta charset="utf-8">'
                '<title>回放列表</title></head><body>'
                f'<h2>回放列表 · {displaypath}</h2><ul>' + ''.join(rows) +
                '</ul><p><a href="/offline.html">← 回 viewer</a></p></body></html>')
        data = body.encode('utf-8', 'surrogateescape')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)
        return None


class OfflineHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # 只对 /replays/ 目录索引用自定义 handler；其余走静态服务
        super().__init__(*args, **kwargs)

    def list_directory(self, path):
        return ReplayIndexHandler.list_directory(self, path)

    def guess_type(self, path):
        if path.lower().endswith(".json.gz"):
            return "application/json"
        return super().guess_type(path)

    def end_headers(self):
        if urllib.parse.urlsplit(self.path).path.lower().endswith(".json.gz"):
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description="TankGo 离线回放本地服务器")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    parser.add_argument("--bind", default="127.0.0.1", help="监听地址（默认 127.0.0.1，仅本机）")
    parser.add_argument("--replay", default=None, help="可选：启动时打印该回放的观看链接")
    args = parser.parse_args()

    handler = functools.partial(OfflineHandler, directory=ROOT)
    server = http.server.ThreadingHTTPServer((args.bind, args.port), handler)
    base = f"http://{args.bind}:{args.port}"
    print(f"离线回放已就绪: {base}/offline.html", flush=True)
    print(f"回放目录(点文件即可改 URL 参数): {base}/replays/", flush=True)
    if args.replay:
        quoted = urllib.parse.quote(args.replay.replace("\\", "/"), safe="/")
        print(f"直接观看: {base}/offline.html?replay={quoted}", flush=True)
    print("Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
