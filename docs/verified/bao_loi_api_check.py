#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bao_loi_api_check — MỌI kiểu hỏng khi gọi máy chủ đều phải KẾT THÚC và NÓI RA (Chromium).

════════════════════════════════════════════════════════════════════════════
CON BUG PHÉP KIỂM NÀY CANH ("không xếp chuyến xe được", 12/2026)
════════════════════════════════════════════════════════════════════════════

Trang /vc là trang www: `frappe.call` ở đó (frappe/website/js/website.js) không báo lỗi về cho app. Frappe tới 16.49: KHÔNG báo
kiểu nào, kể cả lỗi kiểm tra bình thường của frappe.throw ("Quá tải 124%…"); từ 16.50 chỉ báo riêng HTTP 417 (frappe.throw).
Mọi kiểu khác — 403 hết phiên đăng nhập, 403 guard của chính app ("Chỉ Điều Phối Vận Chuyển được phép…"), 400 mã bảo mật
(CSRF) cũ, 500 (vd. cập nhật quên migrate, thiếu cột), 502 lúc máy chủ khởi động lại, mất mạng — bản nào cũng không gọi gì cả. Promise của lib/api.js treo mãi: nút "Lưu & Xuất chuyến" khoá luôn, bấm nữa không ăn, không một chữ báo; mở màn thì
khung tải xoay mãi. Người dùng chỉ biết nói "không xếp chuyến được".

NAY: `call` luôn kết thúc với câu tiếng Việt đúng chuyện gì; mã bảo mật cũ thì lấy mã mới rồi gọi lại MỘT lần (không mất
đơn đã chọn); hết phiên thì hiện thanh "đăng nhập lại" và giữ nguyên việc đang làm.

Thân phản hồi giả ở đây là thân THẬT chụp từ Frappe 16.68 + ERPNext 16.64 (người dùng portal, không có traceback).
`frappe.call` giả đi đúng thứ tự của website.js + jQuery: always (process_response) → .fail → statusCode. 417 có ba kiểu theo
mã nguồn thật các bản: "417" (16.50 trở lên, gọi error), "417-cu" (16.0 – 16.49, không gọi gì), "417-cb" (kiểu ghi trong lời
chú của website.js 16.68: gọi cả callback, tưởng nhầm là thành công).

Chạy KHÔNG cần bench (cần playwright + Chromium ở /opt/pw-browsers); không có trình duyệt thì BỎ QUA (thoát 0):
    python3 docs/verified/bao_loi_api_check.py
"""

import json
import os
import re
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thu_hoi_ui_check import PUB, build_page_body, chromium_path, make_handler  # noqa: E402

TT = {"user": "tt@x", "full_name": "Tổ Trưởng", "is_dieu_phoi": True, "is_lai_xe": True, "is_dieu_hanh": False,
      "is_admin": False, "csrfToken": "cu"}
DH = dict(TT, user="dh@x", is_dieu_phoi=False, is_lai_xe=False, is_dieu_hanh=True)


def sm(msg, title="Message"):
    return json.dumps([json.dumps({"message": msg, "as_table": False, "title": title, "indicator": "red", "raise_exception": 1},
                                  ensure_ascii=False)], ensure_ascii=False)


# Thân phản hồi THẬT (Frappe 16.68, người dùng portal)
KHACH = (403, {"exc_type": "PermissionError", "_server_messages": sm(
    "<p>You are not permitted to access this resource. Login to access</p><div>Function <strong>vanchuyen.api.dieu_phoi.save_trip"
    "</strong> is not whitelisted.</div>", "Method Not Allowed")})
GUARD = (403, {"exc_type": "PermissionError", "_server_messages": sm("Chỉ Điều Phối Vận Chuyển được phép thao tác này.")})
CSRF = (400, {"exc_type": "CSRFTokenError", "_server_messages": sm("Invalid Request")})
DB500 = (500, {"exc_type": "OperationalError"})
KIEM_TRA = (417, {"exc_type": "ValidationError", "_server_messages": sm("Quá tải 124% (ngưỡng chặn 110%): 14.9 m³ vượt thể tích khả dụng 12 m³. Giảm bớt đơn.")})

XE = [{"name": "34C-12345", "make": "Hyundai", "model": "HD72", "custom_the_tich_kha_dung": 18.5, "canh_bao": []}]
LAI = [{"name": "HR-DRI-1", "full_name": "Lái xe Nam", "cell_number": "0901", "custom_user": "lx@x"}]
DON = [{"name": "SI-1", "khach_hang": "Lotte Mart", "dia_chi": "Số 1, Hải Dương", "po": "PO-1", "tinh": "Hải Dương", "tong_kien": 25,
        "hop_le": 0, "the_tich_lo": 6.2, "da_xep": 0, "con_lai": 25, "nguyen_lo": 0, "dang_giu": 0, "the_tich_con_lai": 6.2,
        "gui_xe": 0, "ghi_chu_npp": None, "ghi_chu_giao": None, "posting_date": "2026-12-28"}]
CHUYEN = {"name": "CX-2026-0001", "ngay_giao": "2026-12-29", "trang_thai": "Đang giao", "docstatus": 1, "lai_xe": "HR-DRI-1",
          "ten_lai_xe": "Lái xe Nam", "xe": "34C-12345", "tong_don": 1, "tong_kien": 25, "tong_the_tich": 6.2, "ti_le_tai": 33,
          "tong_cuoc": 0, "stops": [], "stops_total": 1, "stops_giao": 0, "can_complete": False}
TOT = {"get_drivers": LAI, "get_vehicles": XE, "get_pool": {"rows": DON, "total": 1, "page": 1, "page_size": 30},
       "get_trips": [], "save_trip": dict(CHUYEN, docstatus=0, trang_thai="Nháp"), "submit_trip": CHUYEN}

LOG = []  # (kịch bản, cmd, token) mỗi POST


class Trang(make_handler(build_page_body())):
    def _kb(self):
        q = parse_qs(urlparse(self.headers.get("Referer") or "").query)
        try:
            return json.loads(q["ctx"][0]).get("kb", "")
        except (KeyError, ValueError):
            return ""

    def _json(self, ma, d):
        self._send(ma, json.dumps(d, ensure_ascii=False), "application/json")

    def do_GET(self):
        p, kb = urlparse(self.path).path, self._kb()
        if p == "/mock.js":
            return self._send(200, MOCK_JS, "text/javascript")
        if p == "/login":
            return self._send(200, "<title>Đăng nhập</title>LOGIN", "text/html; charset=utf-8")
        if p == "/vc":  # trang tải lại lấy mã bảo mật mới
            u = "khac@x" if kb == "csrf-khac" else "tt@x"
            return self._send(200, f'<script>window.VC_CONTEXT = {{"user": "{u}", "csrfToken": "moi"}};</script>', "text/html; charset=utf-8")
        if p == "/api/method/frappe.auth.get_logged_user":
            return self._json(*KHACH) if kb in ("het-phien", "logout-het-phien") else self._json(200, {"message": "tt@x"})
        return super().do_GET()

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(n) if n else b""
        p, kb, tok = urlparse(self.path).path, self._kb(), self.headers.get("X-Frappe-CSRF-Token") or ""
        if p == "/api/method/vanchuyen.api.thu.tai_len":  # thử `upload`
            LOG.append((kb, "tai_len", tok))
            return self._json(*CSRF) if tok != "moi" else self._json(200, {"message": {"ok": 1}})
        cmd = (parse_qs(raw.decode("utf-8", "replace")).get("cmd") or [""])[0].rsplit(".", 1)[-1]
        LOG.append((kb, cmd, tok))
        dich = {"save_trip", "submit_trip"} if not kb.startswith("mo-") else {"get_pool", "get_invoices_dieu_phoi"}
        if cmd == "logout":
            return self._json(*KHACH) if kb == "logout-het-phien" else self._json(200, {})
        if cmd in dich:
            if kb == "het-phien":
                return self._json(*KHACH)
            if kb in ("guard", "mo-guard"):
                return self._json(*GUARD)
            if kb in ("csrf", "csrf-khac") and tok != "moi" or kb == "csrf-mai":
                return self._json(*CSRF)
            if kb in ("500", "mo-500"):
                return self._json(*DB500)
            if kb == "502":
                return self._send(502, "<html>502 Bad Gateway</html>", "text/html")
            if kb in ("417", "417-cu", "417-cb"):
                return self._json(*KIEM_TRA)
            if kb == "treo":
                time.sleep(4)
                return None  # máy chủ không bao giờ trả lời: trang đã thôi đợi, cứ đóng kết nối
        if cmd in TOT:
            return self._json(200, {"message": TOT[cmd]})
        return self._json(200, {"message": []})


# frappe.call của trang www (website.js 16.68): cùng tiêu đề, cùng thân, cùng thứ tự gọi lại như jQuery.
MOCK_JS = r"""
(function () {
  const KB = (window.VC_CONTEXT || {}).kb; // "417-cu": Frappe 16.0–16.49 không có 417 · "417-cb": gọi cả callback
  window.__calls = []; window.__popup = [];
  window.frappe = {
    csrf_token: "cu",
    msgprint: (m) => window.__popup.push(typeof m === "string" ? m : JSON.stringify(m)),
    call(opts) {
      window.__calls.push(opts.method);
      const body = new URLSearchParams({ cmd: opts.method });
      for (const [k, v] of Object.entries(opts.args || {})) if (v !== undefined) body.set(k, typeof v === "object" ? JSON.stringify(v) : v);
      const x = new XMLHttpRequest(), ds = [];
      const jq = { always(f) { ds.push([1, 1, f]); return jq; }, done(f) { ds.push([1, 0, f]); return jq; }, fail(f) { ds.push([0, 1, f]); return jq; } };
      x.open("POST", "/");
      x.setRequestHeader("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8");
      x.setRequestHeader("X-Frappe-CSRF-Token", window.frappe.csrf_token);
      x.setRequestHeader("Accept", "application/json, text/javascript, */*; q=0.01");
      const xong = (st) => {
        let d; try { d = JSON.parse(x.responseText); } catch (e) { d = undefined; }
        const xhr = { status: st, responseText: x.responseText, responseJSON: d };
        const ok = st >= 200 && st < 300 && d !== undefined;
        ds.forEach(([tot, hong, f]) => (ok ? tot : hong) && f(ok ? d : xhr));       // done / fail / always theo thứ tự nối
        const ma = { 404: () => window.frappe.msgprint("Not found"), 403: () => window.frappe.msgprint("Not permitted"),
          417: () => { if (KB === "417-cu") return; if (KB === "417-cb" && opts.callback) opts.callback(d); if (opts.error) opts.error(d); },
          200: () => { if (opts.callback) opts.callback(d); } };
        if (ma[st] && (st !== 200 || ok)) ma[st]();                                  // statusCode: SAU done / fail
      };
      x.onload = () => xong(x.status); x.onerror = () => xong(0);
      const kq = jq.always((d) => { const s = d && d._server_messages; if (s && s !== "[]") window.frappe.msgprint(s); }); // process_response
      x.send(body);
      return kq;
    },
  };
})();
"""

DOC = """() => ({
  toast: [...document.querySelectorAll('.vc-toast, #rvhg-toast')].map((t) => t.textContent.trim()).filter(Boolean),
  khoa: document.querySelector('#vc-b-submit') ? document.querySelector('#vc-b-submit').disabled : null,
  thanh: document.querySelector('#vc-het-phien') ? document.querySelector('#vc-het-phien').textContent : null,
  xuong: document.querySelectorAll('.vc-skeleton').length, view: document.querySelector('#vc-view').textContent.replace(/\\s+/g, ' ').trim(),
})"""


def _bo_qua(msg):
    print("=" * 82 + f"\n  ⚠ BỎ QUA — {msg}\n" + "=" * 82 + "\nKẾT QUẢ: BỎ QUA — không có trình duyệt, KHÔNG kết luận gì")
    return 0


def run(pw, exe, root, ok, bad):
    build = re.search(r'const BUILD = "([^"]+)"', open(os.path.join(PUB, "shell.js"), encoding="utf-8").read()).group(1)
    b = pw.chromium.launch(executable_path=exe)

    def expect(label, cond, detail=""):
        (ok if cond else bad).append(label + (f"  ({detail})" if detail else ""))

    def mo(kb, hash_="#/xep-chuyen", ctx=TT, chan=None, dong_ho=False):
        c = b.new_context(viewport={"width": 1280, "height": 900})
        p = c.new_page()
        p.set_default_timeout(4000)
        if dong_ho:
            p.clock.install()
        if chan:
            def h(r):
                if r.request.method == "POST" and chan in (r.request.post_data or ""):
                    return r.abort()
                r.continue_()
            p.route("**/*", h)
        p.goto(f"{root}/page?ctx={json.dumps(dict(ctx, kb=kb, shellBuild=build))}{hash_}")
        return c, p

    def luu(kb, **kw):
        """Chọn xe, lái xe, đơn rồi bấm Lưu & Xuất; trả (trạng thái màn, số lần gọi save_trip, trang, ngữ cảnh)."""
        LOG[:] = [x for x in LOG if x[0] != kb]
        c, p = mo(kb, **kw)
        p.wait_for_selector("[data-xe]")
        p.click("[data-xe]")
        p.click("[data-laixe]")
        p.click("[data-add]")
        p.click("#vc-b-submit")
        if kw.get("dong_ho"):
            p.wait_for_timeout(300)
            p.clock.fast_forward(151000)
        p.wait_for_timeout(900)
        return p.evaluate(DOC), sum(1 for x in LOG if x[0] == kb and x[1] == "save_trip"), p, c

    def co(d, chu):
        return any(chu in t for t in d["toast"])

    d, n, p, c = luu("")
    expect("bình thường: xuất chuyến được, một lần gọi", co(d, "Đã xuất chuyến CX-2026-0001") and d["khoa"] is False and n == 1, str(d["toast"]))
    c.close()

    d, n, p, c = luu("het-phien")
    expect("hết phiên: nút Lưu mở lại, câu 'Phiên đăng nhập đã hết hạn', không gọi lại vô ích",
           d["khoa"] is False and co(d, "Phiên đăng nhập đã hết hạn") and n == 1, f"{d['toast']} · khoá {d['khoa']} · {n} lần")
    expect("hết phiên: thanh đăng nhập lại, đơn đã chọn còn nguyên trên màn", bool(d["thanh"]) and "Đơn đã chọn (1)" in d["view"], str(d["thanh"]))
    if d["thanh"]:
        p.click("#vc-het-phien")
        p.wait_for_timeout(300)
        expect("bấm thanh: ra trang đăng nhập, quay về đúng màn", p.url.endswith("/login?redirect-to=%2Fvc%23%2Fxep-chuyen"), p.url)
    c.close()

    d, n, p, c = luu("guard")
    expect("guard của app chặn (403): hiện đúng câu của máy chủ, KHÔNG nói nhầm là hết phiên",
           d["khoa"] is False and co(d, "Chỉ Điều Phối Vận Chuyển được phép thao tác này.") and not d["thanh"], f"{d['toast']} · {d['thanh']}")
    c.close()

    d, n, p, c = luu("csrf")
    expect("mã bảo mật cũ: tự lấy mã mới, gọi lại đúng một lần, xuất chuyến được (không mất đơn đã chọn)",
           co(d, "Đã xuất chuyến") and d["khoa"] is False and n == 2, f"{d['toast']} · {n} lần")
    c.close()
    d, n, p, c = luu("csrf-khac")
    expect("mã cũ mà máy đã đăng nhập người KHÁC: không gọi lại thay người đó, báo tải lại trang",
           co(d, "mã bảo mật đã cũ") and n == 1 and d["khoa"] is False, f"{d['toast']} · {n} lần")
    c.close()
    d, n, p, c = luu("csrf-mai")
    expect("mã mới vẫn bị từ chối: dừng sau MỘT lần gọi lại, báo tải lại trang",
           co(d, "mã bảo mật đã cũ") and n == 2 and d["khoa"] is False, f"{d['toast']} · {n} lần")
    c.close()

    d, n, p, c = luu("500")
    expect("máy chủ lỗi 500: nút mở lại, nói rõ kèm loại lỗi cho quản trị",
           d["khoa"] is False and co(d, "Máy chủ gặp lỗi (500 OperationalError)"), str(d["toast"]))
    c.close()
    d, n, p, c = luu("502")
    expect("502 (đang khởi động lại): nút mở lại, bảo đợi rồi bấm lại", d["khoa"] is False and co(d, "đang khởi động lại"), str(d["toast"]))
    c.close()
    d, n, p, c = luu("", chan="cmd=vanchuyen.api.dieu_phoi.save_trip")
    expect("mất mạng: nút mở lại, bảo kiểm tra mạng", d["khoa"] is False and co(d, "Không có kết nối tới máy chủ"), str(d["toast"]))
    c.close()
    d, n, p, c = luu("treo", dong_ho=True)
    expect("máy chủ không trả lời quá 2 phút rưỡi: thôi đợi, nút mở lại, nói ra",
           d["khoa"] is False and co(d, "Máy chủ không trả lời"), f"{d['toast']} · khoá {d['khoa']}")
    c.close()

    for kb, ten in (("417", "Frappe 16.50 trở lên"), ("417-cu", "Frappe 16.0–16.49 (không báo gì)"), ("417-cb", "bản gọi cả callback")):
        d, n, p, c = luu(kb)
        expect(f"lỗi kiểm tra (quá tải) — {ten}: hiện câu của máy chủ, KHÔNG báo đã xuất chuyến",
               co(d, "Quá tải 124%") and not co(d, "Đã xuất chuyến") and d["khoa"] is False, str(d["toast"]))
        c.close()

    # Lúc MỞ màn: phải ra chữ, không xoay mãi
    c, p = mo("mo-500")
    p.wait_for_timeout(900)
    d = p.evaluate(DOC)
    expect("mở Xếp chuyến lúc máy chủ lỗi 500: 'Không tải được dữ liệu' + loại lỗi, không xoay mãi",
           d["xuong"] == 0 and "Không tải được dữ liệu" in d["view"] and "500 OperationalError" in d["view"], d["view"][:120])
    c.close()
    c, p = mo("", chan="cmd=vanchuyen.api.dieu_phoi.get_pool")
    p.wait_for_timeout(900)
    d = p.evaluate(DOC)
    expect("mở Xếp chuyến lúc mất mạng: báo kiểm tra mạng, không xoay mãi",
           d["xuong"] == 0 and "Không có kết nối tới máy chủ" in d["view"], d["view"][:120])
    c.close()
    for kb, chu in (("mo-500", "500 OperationalError"), ("mo-guard", "Chỉ Điều Phối")):
        c, p = mo(kb, hash_="#/dieu-phoi", ctx=DH)
        p.wait_for_timeout(1200)
        d = p.evaluate(DOC)
        expect(f"màn Điều hành cũng nói ra ({chu}), không '[object Object]'",
               co(d, chu) and "[object Object]" not in " ".join(d["toast"]), str(d["toast"])[:160])
        c.close()

    # Hợp đồng của `call`: lỗi nào cũng có `message` sẵn (nơi đọc thẳng e.message, vd. màn Điều hành, không ra "[object Object]")
    c, p = mo("guard")
    p.wait_for_selector("[data-xe]")
    r = p.evaluate("""async (base) => { const m = await import(base + '/lib/api.js');
      const het = new Promise((_, r) => setTimeout(() => r(new Error('TREO — không bao giờ kết thúc')), 3000));
      try { await Promise.race([m.call('vanchuyen.api.dieu_phoi.save_trip'), het]); return 'KHÔNG lỗi'; } catch (e) { return e.message || String(e); } }""",
                   p.evaluate("[...document.scripts].map((s) => s.src).find((s) => s.includes('shell.js')).replace(/\\/shell\\.js.*$/, '')"))
    expect("lỗi có `message` sẵn là câu của máy chủ", r == "Chỉ Điều Phối Vận Chuyển được phép thao tác này.", str(r))
    c.close()

    # upload (ảnh chứng từ / đính kèm) + đăng xuất
    c, p = mo("")
    p.wait_for_selector("[data-xe]")
    LOG[:] = [x for x in LOG if x[1] != "tai_len"]
    r = p.evaluate("""async (base) => { const m = await import(base + '/lib/api.js');
      try { return JSON.stringify(await m.upload('vanchuyen.api.thu.tai_len', new File(['x'], 'a.jpg'))); } catch (e) { return 'LOI ' + m.errText(e); } }""",
                   p.evaluate("[...document.scripts].map((s) => s.src).find((s) => s.includes('shell.js')).replace(/\\/shell\\.js.*$/, '')"))
    expect("tải ảnh khi mã bảo mật cũ: tự lấy mã mới, tải lại được", r == '{"ok":1}' and sum(1 for x in LOG if x[1] == "tai_len") == 2, str(r))
    p.route("**/api/method/vanchuyen.api.thu.tai_len", lambda rt: rt.abort())
    r = p.evaluate("""async (base) => { const m = await import(base + '/lib/api.js');
      try { return JSON.stringify(await m.upload('vanchuyen.api.thu.tai_len', new File(['x'], 'a.jpg'))); } catch (e) { return m.errText(e); } }""",
                   p.evaluate("[...document.scripts].map((s) => s.src).find((s) => s.includes('shell.js')).replace(/\\/shell\\.js.*$/, '')"))
    expect("tải ảnh khi mất mạng: câu tiếng Việt, không 'Failed to fetch'", r == "Không có kết nối tới máy chủ — kiểm tra mạng rồi bấm lại.", str(r))
    c.close()
    c, p = mo("logout-het-phien")
    p.wait_for_selector("[data-xe]")
    p.click("#vc-account")
    p.click("#vc-logout")
    p.wait_for_timeout(500)
    expect("đăng xuất khi phiên đã hết: vẫn ra trang đăng nhập", "/login" in p.url, p.url)
    c.close()
    b.close()


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return _bo_qua("chưa cài `playwright`")
    exe = chromium_path()
    if not exe:
        return _bo_qua("không tìm thấy Chromium ở /opt/pw-browsers")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Trang)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ok, bad = [], []
    try:
        with sync_playwright() as pw:
            try:
                run(pw, exe, "http://127.0.0.1:%d" % srv.server_address[1], ok, bad)
            except Exception as e:  # noqa: BLE001 — kẹt bước nào thì nói bước đó
                bad.append(f"kịch bản dừng giữa chừng: {type(e).__name__}: {str(e).splitlines()[0]}")
    finally:
        srv.shutdown()
    print("=" * 82 + "\nBÁO LỖI KHI GỌI MÁY CHỦ — portal thật, máy chủ giả trả thân phản hồi thật\n" + "=" * 82)
    for x in ok:
        print("  ✅ " + x)
    for x in bad:
        print("  ❌ " + x)
    print("=" * 82)
    print(f"KẾT QUẢ: ĐỎ — {len(bad)} mục" if bad else f"KẾT QUẢ: ĐẠT {len(ok)}/{len(ok)} — mọi kiểu hỏng đều kết thúc và nói ra, "
          "nút Lưu không bao giờ khoá chết, mã bảo mật cũ tự chữa")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
