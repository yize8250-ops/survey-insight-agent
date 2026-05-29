from __future__ import annotations

import http.server
import socketserver
from pathlib import Path


PORT = 8000
ROOT = Path(__file__).parent / "web"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)


if __name__ == "__main__":
    with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"问卷洞察智能体已启动：http://127.0.0.1:{PORT}")
        httpd.serve_forever()
