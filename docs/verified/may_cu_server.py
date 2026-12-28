#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Máy chủ THỬ cho may_cu_ui_check.mjs: trang /vc thật, không cần bench.

  · GET  /vc                     → render CHÍNH vanchuyen/www/vc.html với context của CHÍNH vanchuyen/www/vc.py (người đủ mọi vai:
                                   thấy đủ mọi màn); "templates/web.html" là khung rỗng có phần CSS nền của Frappe
  · GET  /vc-assets/…            → vanchuyen/asset_renderer.py thật, qua `page_renderer` trong hooks.py
  · GET  /assets/vanchuyen/…     → tệp trong vanchuyen/public, giữ một năm như nginx của bench
  · POST /api/method/…           → {}: câu trả lời mẫu nằm ở phía trình duyệt (may_cu_ui_check.mjs)

Đứng ở bản chép nào thì phục vụ mã của bản chép đó: may_cu_ui_check.mjs chép vanchuyen/ và docs/verified/ ra thư mục tạm rồi sửa
mã ngay trong đó để giả một lần cập nhật.

    python3 -B docs/verified/may_cu_server.py [cổng]
"""

import json
import os
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import jinja2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_gia  # noqa: E402
import desk_icon_check as D  # noqa: E402

fr = D.nap_frappe_gia()
D.STATE["roles"] = {"du@x": ["System Manager", "Điều Phối Vận Chuyển", "Lái Xe"]}
D.STATE["si_write"] = {"du@x"}
fr.session.user = "du@x"
fr.utils.get_fullname = lambda _u: "Người Thử"
asset_gia.cai()
WWW = D.nap_vc()

# Khung web.html của Frappe rút gọn + phần CSS nền (website.bundle.css) mà portal dựa vào + chỗ của biểu tượng Font Awesome (tải từ
# CDN, ở đây không có)
KHUNG = """<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<style>*, ::before, ::after { box-sizing: border-box; } body { margin: 0; } p, dl { margin: 0 0 1rem; } h1, h2, h3 { margin: 0 0 .5rem; }
label { display: inline-block; margin-bottom: .5rem; } .fas { display: inline-block; width: 1.15em; height: 1em; }</style>
<title>{% block title %}{% endblock %}</title>{% block head_include %}{% endblock %}</head>
<body>{% block page_content %}{% endblock %}</body></html>"""
ENV = jinja2.Environment(
    loader=jinja2.ChoiceLoader([jinja2.DictLoader({"templates/web.html": KHUNG}),
                                jinja2.FileSystemLoader(os.path.join(D.APP, "www"))]),
    undefined=jinja2.DebugUndefined, autoescape=True)
PUBLIC = os.path.join(D.APP, "public")
KIEU = {".js": "application/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
KHOA = threading.Lock()


def trang():
    ctx = types.SimpleNamespace()
    WWW.get_context(ctx)
    return ENV.get_template("vc.html").render(**vars(ctx))


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_a):
        pass

    def _tra(self, ma, than, dau):
        self.send_response(ma)
        for k, v in dau.items():
            if k.lower() != "content-length":
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(than)))
        self.end_headers()
        self.wfile.write(than)

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/vc":
            with KHOA:
                s = trang()
            # iPhone dưới iOS 16.4 không hiểu import map: trang còn dùng thì ở đây coi như không có
            s = s.replace('type="importmap"', 'type="khong-hieu"')
            return self._tra(200, s.encode(), {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"})
        with KHOA:
            r = asset_gia.tra(p, {k: v for k, v in self.headers.items() if k.lower() == "if-none-match"} and
                              {"If-None-Match": self.headers["If-None-Match"]})
        if r is not None:
            return self._tra(r.status_code, asset_gia.than(r), dict(r.headers.items()))
        t = os.path.normpath(os.path.join(PUBLIC, p.removeprefix("/assets/vanchuyen/")))
        if p.startswith("/assets/vanchuyen/") and t.startswith(PUBLIC + os.sep) and os.path.isfile(t):
            with open(t, "rb") as f:
                return self._tra(200, f.read(), {"Content-Type": KIEU.get(os.path.splitext(t)[1], "application/octet-stream"),
                                                 "Cache-Control": "max-age=31536000"})
        return self._tra(404, b"404", {"Content-Type": "text/plain", "Cache-Control": "no-store"})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self._tra(200, json.dumps({"message": {}}).encode(), {"Content-Type": "application/json", "Cache-Control": "no-store"})


if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 0), H)
    s.daemon_threads = True
    print(f"may_cu_server: http://127.0.0.1:{s.server_address[1]}", flush=True)
    s.serve_forever()
