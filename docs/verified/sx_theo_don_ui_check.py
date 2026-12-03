#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sx_theo_don_ui_check — MÀN "SX theo đơn" chạy thật trong Chromium (portal /vc thật, server giả).

`sx_theo_don_check` canh phần tính (lọc đơn, quy đổi thùng/hộp, gom nhóm, Excel/phiếu).
Bộ này canh cái người điều hành BẤM: shell.js + import map của vc.html + shell.css thật,
chỉ `frappe.call` là giả — trả đúng hình dạng JSON của
`vanchuyen.api.sx_theo_don.get_don_cong`.

════════════════════════════════════════════════════════════════════════════
NHỮNG ĐIỀU MÀN HÌNH HỨA
════════════════════════════════════════════════════════════════════════════

1. Tab "SX theo đơn" có trên menu của Điều hành, sáng khi đang mở; người không có vai
   trò Điều hành mở link thì bị chặn (không gọi server).
2. Danh sách đơn nháp đã tick "Cộng đơn": đếm đúng, mỗi đơn có ô chọn, tên khách / PO
   hiện NGUYÊN VĂN (không chạy HTML).
3. Ba kiểu cộng: Theo ngày (mặc định, mỗi ngày một bảng + TỔNG CỘNG), Theo khách hàng,
   Theo đơn chọn (chỉ các đơn đã tick; chưa tick thì nói rõ). Tick / "Chọn tất cả" cập
   nhật ngay, nút đổi chữ "Bỏ chọn tất cả".
4. Lọc ngày gửi đúng tham số lên server; đơn đã tick mà không còn trong danh sách mới
   thì bỏ tick.
5. Xuất Excel: thư viện chỉ tải KHI BẤM; 3 sheet, đúng tên file theo kiểu cộng.
   In phiếu tổng: phiếu đúng tiêu đề, kiểu cộng, số đơn. In chi tiết đơn: đúng các đơn của
   phiếu tổng, mỗi đơn một khối; "Mỗi đơn 1 trang" thì đơn thứ hai trở đi sang trang mới, và
   lựa chọn đó nhớ qua lần tải lại; tên khách / PO có HTML in nguyên văn.
6. Lỗi server / không có đơn / quá giới hạn: nói rõ, không vỡ màn.
7. Đổi ngày khi lượt trước còn đang tải: kết quả CŨ không đè kết quả mới. Rời màn khi
   đang tải: không vẽ đè lên màn khác, không lỗi.
8. Điện thoại 390px: bảng thành thẻ, trang không cuộn ngang; máy tính 1280px cũng vậy.
   Không lỗi JS / console / HTTP.

Chạy KHÔNG cần bench (cần `pip install playwright`; Chromium có sẵn ở /opt/pw-browsers):
    python3 docs/verified/sx_theo_don_ui_check.py [--shots THƯ_MỤC]
Không có trình duyệt thì BỎ QUA (thoát 0).
"""

import json
import os
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thu_hoi_ui_check import PUB, build_page_parts, chromium_path, make_handler  # noqa: E402

XLSX_URL = "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"
DIEU_HANH = {"user": "dh@x", "full_name": "Điều hành", "is_dieu_hanh": True, "is_dieu_phoi": False,
             "is_lai_xe": False, "is_admin": False, "assetVersion": "1"}
LAI_XE = {"user": "lx@x", "full_name": "Hùng", "is_lai_xe": True, "driver_name": "DRV-A", "assetVersion": "1"}


def it(code, name, qty, uom, qc):
    return {"item_code": code, "item_name": name, "qty": qty, "uom": uom, "quycach": qc}


CTY = "Công ty cổ phần Hoàng Giang"
DON = [
    {"name": "HD-0001", "customer": "LOTTE", "customer_name": "Lotte Mart", "posting_date": "2026-11-25", "po": "P1",
     "noi_giao": "Lotte Nam Sài Gòn", "company": CTY,
     "items": [it("BDX900", "Bánh Rồng Vàng 900g", 3, "Thùng", 10), it("BDX600", "Bánh Rồng Vàng 600g", 5, "Hộp", 12)]},
    {"name": "HD-0002", "customer": "COOP", "customer_name": "Coopmart", "posting_date": "2026-11-25", "po": "P2",
     "noi_giao": "Co.opMart Hà Đông", "company": CTY,
     "items": [it("BDX900", "Bánh Rồng Vàng 900g", 1.5, "Thùng", 10), it("BDX600", "Bánh Rồng Vàng 600g", 10, "Hộp", 12)]},
    {"name": "HD-0003", "customer": "LOTTE", "customer_name": "Lotte Mart", "posting_date": "2026-11-26", "po": "P3",
     "noi_giao": "Lotte Đà Nẵng", "company": CTY,
     "items": [it("CP360", "Chocopie 360g", 2.5, "Thùng", 0), it("KEO", "Kẹo gói", 120, "Cái", 24),
               it("BDX900", "Bánh Rồng Vàng 900g", 4, "", 10), it("BDX600", "Bánh Rồng Vàng 600g", 2, "Hộp", 12)]},
    {"name": "HD-0004", "customer": "XSS", "customer_name": "<b>Siêu thị X</b>", "posting_date": "2026-11-27",
     "po": "<i>PO-4</i>", "noi_giao": "Kho X", "company": CTY,
     "items": [it("BDX900", "Bánh Rồng Vàng 900g", 2, "Thùng", 10)]},
]

# frappe.call giả. ctx.mock: "" bình thường · "loi" server báo lỗi · "rong" không có đơn ·
# "cat" quá giới hạn · "cham" lượt KHÔNG lọc ngày trả chậm (600ms), lượt có lọc trả nhanh.
MOCK_JS = r"""
(function(){
  const LOG = window.__calls = [];
  const DON = %s;
  const che = (window.VC_CONTEXT || {}).mock || "";
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const H = {
    "vanchuyen.api.sx_theo_don.get_don_cong": (a) => {
      if (che === "loi") throw { _server_messages: JSON.stringify([JSON.stringify({ message:
        "Sales Invoice chưa có trường custom_cộng_đơn (ô tick <b>“Cộng đơn”</b>)." })]) };
      if (che === "rong") return { orders: [], bi_cat: false, gioi_han: 1000 };
      const rows = DON.filter((o) => (!a.tu_ngay || o.posting_date >= a.tu_ngay) && (!a.den_ngay || o.posting_date <= a.den_ngay));
      return { orders: clone(rows), bi_cat: che === "cat", gioi_han: 1000 };
    },
  };
  window.frappe = { csrf_token: "x", call({ method, args, callback, error }) {
    LOG.push({ method, args: clone(args || {}) });
    const tre = che === "cham" ? ((args || {}).tu_ngay ? 30 : 600) : 5;
    setTimeout(() => {
      const h = H[method];
      if (!h) { error && error({ message: "no mock " + method }); return; }
      let kq;
      try { kq = h(args || {}); } catch (e) { error && error(e); return; }
      callback({ message: kq });
    }, tre);
  } };
})();
""" % json.dumps(DON, ensure_ascii=False)

# SheetJS giả (chặn CDN): ghi lại sheet / tên file để soi.
XLSX_GIA = """window.XLSX = { utils: {
  book_new: () => ({ sheets: [] }),
  aoa_to_sheet: (aoa) => ({ aoa }),
  book_append_sheet: (wb, ws, ten) => wb.sheets.push({ ten, aoa: ws.aoa, cols: ws["!cols"] }),
}, writeFile: (wb, file) => { window.__xlsx = { file, sheets: wb.sheets }; } };"""

# Chặn hộp thoại in (cả trong khung in): đếm số lần gọi.
IN_GIA = "window.print = function () { try { window.top.__da_in = (window.top.__da_in || 0) + 1; } catch (e) {} };"

DOC_JS = """(() => {
  const q = (s) => document.querySelector(s), txt = (s) => (q(s) ? q(s).textContent.replace(/\\s+/g, ' ').trim() : null);
  return {
    hash: location.hash, title: txt('#vc-title'), n: txt('#sx-n'), kpi: txt('#sx-kpi'),
    nav_sang: !!q('.vc-desktop-nav a[data-nav="/sx-theo-don"].vc-active'),
    so_o: document.querySelectorAll('#sx-ds .sx-check').length,
    da_tick: [...document.querySelectorAll('#sx-ds .sx-check')].filter((c) => c.checked).map((c) => c.dataset.n),
    chip: txt('#sx-che-do .vc-chip-btn.active[aria-pressed="true"]'), chips: [...document.querySelectorAll('#sx-che-do [data-k]')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim()),
    nhom: [...document.querySelectorAll('#sx-cong .sx-nhom-title')].map((e) => e.textContent.replace(/\\s+/g, ' ').trim()),
    cong_cuoi: [...document.querySelectorAll('#sx-cong .sx-nhom')].slice(-1).map((g) =>
      [...g.querySelectorAll('tr.sx-tot td')].map((td) => td.textContent.trim()))[0] || [],
    ds: txt('#sx-ds'), cong: txt('#sx-cong'), view: txt('#vc-view'),
    nut_chon: txt('#sx-chon-het'), canh_bao: !!q('#sx-cong .sx-note'),
    the_html: q('#sx-ds b, #sx-ds i:not(.fas)') ? q('#sx-ds b, #sx-ds i:not(.fas)').outerHTML : null,
    cuon_ngang: [document.documentElement.scrollWidth, document.documentElement.clientWidth],
    goi: (window.__calls || []).filter((c) => c.method === 'vanchuyen.api.sx_theo_don.get_don_cong').map((c) => c.args),
  };
})()"""


# Khung in của "In chi tiết đơn": các khối đơn, có ngắt trang trước mỗi khối không.
CT_JS = """(() => { const f = document.getElementById('sx-print-frame'); if (!f) return null;
  const d = f.contentDocument, ct = [...d.querySelectorAll('.ct')];
  return { text: d.body.innerText, mot_trang: d.body.classList.contains('mot-trang'),
    khoi: ct.map((k) => k.querySelector('.ct-hd b').textContent.trim()),
    ngat: ct.map((k) => d.defaultView.getComputedStyle(k).breakBefore) }; })()"""


def _bo_qua(msg):
    print("=" * 82)
    print("SX THEO ĐƠN (vanchuyen) — MÀN HÌNH THẬT TRONG CHROMIUM")
    print("=" * 82)
    print(f"  ⚠ BỎ QUA — {msg}")
    print("    Cài: pip install playwright  (Chromium đã có sẵn ở /opt/pw-browsers)")
    print("=" * 82)
    print("KẾT QUẢ: BỎ QUA — không có trình duyệt, KHÔNG kết luận gì")
    return 0


def make_sx_handler(imap, body):
    Base = make_handler(imap, body)

    class Handler(Base):
        def do_GET(self):
            if urlparse(self.path).path == "/mock.js":
                return self._send(200, MOCK_JS, "text/javascript")
            return super().do_GET()

    return Handler


def run(pw, exe, root, shots, ok, bad):
    shell = open(os.path.join(PUB, "shell.js"), encoding="utf-8").read()
    build = re.search(r'const BUILD = "([^"]+)"', shell).group(1)

    def expect(label, cond, detail=""):
        (ok if cond else bad).append(label + (f"  ({detail})" if detail else ""))

    browser = pw.chromium.launch(executable_path=exe)
    errs = []
    cdn = []

    def mo(ctx, hash_="#/sx-theo-don", mobile=False, mock="", cho=700):
        if mobile:
            c = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        else:
            c = browser.new_context(viewport={"width": 1280, "height": 900})
        c.add_init_script(IN_GIA)
        c.route(XLSX_URL, lambda r: (cdn.append(r.request.url), r.fulfill(status=200, content_type="text/javascript",
                                                                          body=XLSX_GIA)))
        pg = c.new_page()

        def on_console(msg):
            src = (msg.location or {}).get("url", "")
            if msg.type == "error" and not src.endswith("/favicon.ico"):
                errs.append(f"console: {msg.text} @ {src}")

        def on_response(r):
            if r.status >= 400 and not r.url.endswith("/favicon.ico"):
                errs.append(f"HTTP {r.status} {r.url}")

        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", on_console)
        pg.on("response", on_response)
        pg.on("dialog", lambda d: d.accept())
        pg.set_default_timeout(5000)
        pg.goto(f"{root}/page?ctx={json.dumps(dict(ctx, shellBuild=build, mock=mock))}{hash_}")
        if cho:
            pg.wait_for_timeout(cho)
        return c, pg

    def doc(pg):
        return pg.evaluate(DOC_JS)

    # 1–3. Máy tính: danh sách, mặc định Theo ngày
    c, p = mo(DIEU_HANH)
    d = doc(p)
    expect("tab 'SX theo đơn' sáng trên menu, tiêu đề đúng", d["nav_sang"] and d["title"] == "SX theo đơn", str(d["title"]))
    expect("danh sách: 4 đơn, mỗi đơn một ô chọn, chưa tick ô nào",
           d["n"] == "4" and d["so_o"] == 4 and not d["da_tick"], f"{d['n']} / {d['so_o']} / {d['da_tick']}")
    expect("dòng tóm tắt: 4 đơn · 4 mặt hàng · 13,5 thùng + 10 hộp lẻ",
           d["kpi"] == "4 đơn · 4 mặt hàng · 13,5 thùng + 10 hộp lẻ", d["kpi"])
    expect("tên khách / PO có thẻ HTML hiện NGUYÊN VĂN, không chạy",
           d["the_html"] is None and "<b>Siêu thị X</b>" in d["ds"] and "<i>PO-4</i>" in d["ds"], str(d["the_html"]))
    expect("đơn có ĐVT lạ: ô Thùng của đơn ghi kèm '120 Cái'", "+ 120 Cái" in d["ds"], d["ds"][:200])
    expect("mặc định 'Theo ngày': mỗi ngày một bảng, tăng dần, rồi TỔNG CỘNG",
           d["chip"].startswith("Theo ngày") and d["nhom"] == ["Ngày 25/11/2026 · 2 đơn", "Ngày 26/11/2026 · 1 đơn",
                                                              "Ngày 27/11/2026 · 1 đơn", "TỔNG CỘNG · 4 đơn"], str(d["nhom"]))
    expect("TỔNG CỘNG: 13,5 thùng · 10 hộp lẻ · 122 hộp quy đổi · 120 Cái để riêng",
           d["cong_cuoi"][:1] == ["Cộng"] and d["cong_cuoi"][4:8] == ["13,5", "10", "122", "120 Cái"], str(d["cong_cuoi"]))
    expect("có ĐVT lạ: hiện cảnh báo không quy thành thùng", d["canh_bao"])
    expect("chưa bấm Excel: KHÔNG tải thư viện Excel", not cdn, str(cdn))
    if shots:
        p.screenshot(path=os.path.join(shots, "sx_ngay_desk.png"), full_page=True)

    p.click('#sx-che-do [data-k="khach"]')
    d = doc(p)
    expect("'Theo khách hàng': mỗi khách một bảng + TỔNG CỘNG",
           d["chip"].startswith("Theo khách hàng") and sorted(d["nhom"][:-1]) == sorted(
               ["<b>Siêu thị X</b> · 1 đơn", "Coopmart · 1 đơn", "Lotte Mart · 2 đơn"]) and d["nhom"][-1] == "TỔNG CỘNG · 4 đơn",
           str(d["nhom"]))
    p.click('#sx-che-do [data-k="chon"]')
    d = doc(p)
    expect("'Theo đơn chọn' khi chưa tick: nói rõ chưa chọn, không bảng nào",
           not d["nhom"] and "Chưa chọn đơn nào" in d["cong"] and d["chips"][2] == "Theo đơn chọn (0)", d["cong"][:80])
    p.click("#sx-excel")
    p.wait_for_timeout(300)
    expect("chưa chọn đơn mà bấm Excel: không xuất, không tải thư viện",
           p.evaluate("window.__xlsx") is None and not cdn and "Chưa chọn đơn nào" in (p.text_content("body") or ""))
    p.click("#sx-in-ct")
    p.wait_for_timeout(400)
    expect("chưa chọn đơn mà bấm 'In chi tiết đơn': không in, không mở khung in",
           not p.evaluate("window.__da_in") and p.query_selector("#sx-print-frame") is None)
    p.check('.sx-check[data-n="HD-0001"]')
    p.check('.sx-check[data-n="HD-0003"]')
    d = doc(p)
    expect("tick 2 đơn: chip ghi (2), một bảng 'Các đơn đã chọn · 2 đơn', không TỔNG CỘNG",
           d["chips"][2] == "Theo đơn chọn (2)" and d["nhom"] == ["Các đơn đã chọn · 2 đơn"], str(d["nhom"]))
    # HD-0001 + HD-0003: BDX900 3 + 4 = 7 thùng (70 hộp), BDX600 5 + 2 = 7 hộp lẻ, CP360 2,5 thùng
    expect("cộng đúng 2 đơn đã chọn: 9,5 thùng · 7 hộp lẻ · 77 hộp quy đổi · 120 Cái",
           d["cong_cuoi"][4:8] == ["9,5", "7", "77", "120 Cái"], str(d["cong_cuoi"]))

    # 5. Excel + in
    p.click("#sx-excel")
    p.wait_for_timeout(400)
    x = p.evaluate("window.__xlsx")
    expect("bấm Excel: tải thư viện ĐÚNG lúc này, đúng bản 0.18.5", cdn == [XLSX_URL], str(cdn))
    expect("Excel: tên file SX-theo-don_chon_<ngày>.xlsx, 3 sheet đúng tên",
           bool(x) and re.fullmatch(r"SX-theo-don_chon_\d{4}-\d{2}-\d{2}\.xlsx", x["file"] or "") is not None
           and [s["ten"] for s in x["sheets"]] == ["Cộng hàng", "Danh sách đơn", "Chi tiết theo đơn"],
           str(x and (x["file"], [s["ten"] for s in x["sheets"]])))
    expect("Excel: Danh sách đơn đúng 2 đơn đã chọn, cột có độ rộng",
           bool(x) and [r[-1] for r in x["sheets"][1]["aoa"][1:]] == ["HD-0001", "HD-0003"] and len(x["sheets"][0]["cols"]) == 8,
           str(x and x["sheets"][1]["aoa"]))
    expect("Excel xong: báo 'Đã xuất Excel 2 đơn'", "Đã xuất Excel 2 đơn" in (p.text_content("body") or ""))
    p.click("#sx-in")
    p.wait_for_timeout(700)
    phieu = p.evaluate("(() => { const f = document.getElementById('sx-print-frame'); return f ? f.contentDocument.body.innerText : null; })()")
    expect("In phiếu: khung in có phiếu đúng tiêu đề, kiểu cộng, số đơn",
           bool(phieu) and "PHIẾU SẢN XUẤT THEO ĐƠN" in phieu and "Theo đơn chọn · 2 đơn" in phieu
           and "Danh sách đơn đã cộng (2)" in phieu and "Phụ trách sản xuất" in phieu, (phieu or "")[:160])
    expect("In phiếu: gọi hộp thoại in đúng một lần", p.evaluate("window.__da_in") == 1, str(p.evaluate("window.__da_in")))
    expect("hai nút in: 'In phiếu tổng' và 'In chi tiết đơn'",
           (p.text_content("#sx-in") or "").strip() == "In phiếu tổng"
           and (p.text_content("#sx-in-ct") or "").strip() == "In chi tiết đơn")
    p.click("#sx-in-ct")
    p.wait_for_timeout(700)
    ct = p.evaluate(CT_JS)
    expect("In chi tiết đơn: đúng 2 đơn đã chọn, mỗi đơn một khối có cột SL đặt",
           bool(ct) and ct["khoi"] == ["Đơn 1/2 · HD-0001", "Đơn 2/2 · HD-0003"] and "CHI TIẾT TỪNG ĐƠN" in ct["text"]
           and "Theo đơn chọn · 2 đơn" in ct["text"] and "SL đặt" in ct["text"] and "HD-0002" not in ct["text"],
           str(ct and ct["khoi"]))
    expect("In chi tiết đơn: mặc định in liền (không ngắt trang mỗi đơn), mở hộp thoại in",
           bool(ct) and not ct["mot_trang"] and ct["ngat"] == ["auto", "auto"] and p.evaluate("window.__da_in") == 2,
           str(ct and ct["ngat"]))
    p.check("#sx-mot-trang")
    p.click("#sx-in-ct")
    p.wait_for_timeout(700)
    ct = p.evaluate(CT_JS)
    expect("tick 'Mỗi đơn 1 trang': đơn thứ hai sang trang mới",
           bool(ct) and ct["mot_trang"] and ct["ngat"] == ["auto", "page"] and p.evaluate("window.__da_in") == 3,
           str(ct and ct["ngat"]))

    # 3b. Chọn tất cả / bỏ chọn
    p.click("#sx-chon-het")
    d = doc(p)
    expect("'Chọn tất cả': tick đủ 4 đơn, nút đổi thành 'Bỏ chọn tất cả', chip (4)",
           len(d["da_tick"]) == 4 and d["nut_chon"] == "Bỏ chọn tất cả" and d["chips"][2] == "Theo đơn chọn (4)", str(d["da_tick"]))
    p.click("#sx-in-ct")
    p.wait_for_timeout(700)
    ct = p.evaluate(CT_JS)
    expect("In chi tiết 4 đơn: tên khách / PO có thẻ HTML in NGUYÊN VĂN",
           bool(ct) and len(ct["khoi"]) == 4 and "<b>Siêu thị X</b>" in ct["text"] and "<i>PO-4</i>" in ct["text"],
           str(ct and ct["khoi"]))
    p.click("#sx-chon-het")
    d = doc(p)
    expect("bấm lại: bỏ tick hết, nút về 'Chọn tất cả'", not d["da_tick"] and d["nut_chon"] == "Chọn tất cả")

    # 4. Lọc ngày: đơn đã tick không còn trong danh sách thì bỏ tick
    p.check('.sx-check[data-n="HD-0001"]')
    p.check('.sx-check[data-n="HD-0003"]')
    p.fill("#sx-tu", "2026-11-26")
    p.wait_for_timeout(400)
    d = doc(p)
    expect("lọc 'từ 26/11': gửi tu_ngay lên server, còn 2 đơn (HD-0003, HD-0004)",
           d["goi"][-1] == {"tu_ngay": "2026-11-26"} and d["n"] == "2" and "HD-0001" not in d["ds"], str(d["goi"][-1]))
    expect("đơn đã tick mà rơi khỏi danh sách (HD-0001) thì bỏ tick, HD-0003 giữ tick",
           d["da_tick"] == ["HD-0003"] and d["chips"][2] == "Theo đơn chọn (1)", str(d["da_tick"]))
    sw = d["cuon_ngang"]
    expect("máy tính 1280: trang không cuộn ngang", sw[0] <= sw[1], str(sw))
    p.reload()
    p.wait_for_timeout(700)
    expect("tải lại trang: 'Mỗi đơn 1 trang' vẫn tick (nhớ theo máy)", p.is_checked("#sx-mot-trang"))
    c.close()

    # 8. Điện thoại
    c, p = mo(DIEU_HANH, mobile=True)
    d = doc(p)
    the = p.evaluate("""(() => { const tr = document.querySelector('#sx-ds tbody tr');
      return { thead: getComputedStyle(document.querySelector('#sx-ds thead')).display,
               nhan: getComputedStyle(tr.querySelector('td[data-label="Khách hàng"]'), '::before').content }; })()""")
    expect("điện thoại: bảng đơn thành thẻ (ẩn đầu bảng, mỗi ô có nhãn)",
           the["thead"] == "none" and the["nhan"] == '"Khách hàng"', str(the))
    o_rong = p.evaluate("[...document.querySelectorAll('#sx-cong tr.sx-tot td')].filter((t) => !t.textContent.trim() && t.offsetHeight > 0).length")
    expect("điện thoại: dòng Cộng không còn ô trống chiếm chỗ", o_rong == 0, str(o_rong))
    sw = d["cuon_ngang"]
    expect("điện thoại 390: trang không cuộn ngang", sw[0] <= sw[1], str(sw))
    p.check('.sx-check[data-n="HD-0002"]')
    expect("điện thoại: chạm ô chọn trên thẻ vẫn tick được", doc(p)["da_tick"] == ["HD-0002"])
    if shots:
        p.screenshot(path=os.path.join(shots, "sx_ngay_mobile.png"), full_page=True)
    c.close()

    # 6. Lỗi / rỗng / quá giới hạn
    c, p = mo(DIEU_HANH, mock="loi")
    d = doc(p)
    expect("server báo lỗi (chưa có trường): hiện 'Không tải được' + câu lỗi, bỏ thẻ HTML",
           "Không tải được" in d["ds"] and "chưa có trường custom_cộng_đơn" in d["ds"] and "<b>" not in d["ds"], d["ds"][:120])
    c.close()
    c, p = mo(DIEU_HANH, mock="rong")
    d = doc(p)
    expect("không có đơn: nói rõ 'Không có đơn nháp nào được tick “Cộng đơn”'",
           "Không có đơn nháp nào được tick “Cộng đơn”" in d["ds"] and d["n"] == "0", d["ds"][:100])
    c.close()
    c, p = mo(DIEU_HANH, mock="cat")
    d = doc(p)
    expect("quá giới hạn: dòng tóm tắt báo chỉ hiện 1000 đơn đầu, lọc theo ngày",
           "chỉ hiện 1000 đơn đầu — lọc theo ngày để cộng đủ" in (d["kpi"] or ""), d["kpi"])
    c.close()

    # 7. Đua: đổi ngày khi lượt đầu (chậm) còn đang tải → kết quả cũ không đè
    c, p = mo(DIEU_HANH, mock="cham", cho=0)
    p.wait_for_selector("#sx-tu")
    p.fill("#sx-tu", "2026-11-26")
    p.wait_for_timeout(1000)
    d = doc(p)
    expect("đổi ngày khi lượt trước còn tải: giữ kết quả MỚI (2 đơn), lượt cũ trả sau không đè",
           len(d["goi"]) == 2 and d["n"] == "2" and "HD-0001" not in d["ds"], f"{d['n']} đơn, {len(d['goi'])} lượt gọi")
    c.close()
    # Rời màn khi đang tải: không vẽ đè lên màn khác
    c, p = mo(DIEU_HANH, mock="cham", cho=0)
    p.wait_for_selector("#sx-tu")
    p.evaluate("location.hash = '#/xep-chuyen'")
    p.wait_for_timeout(1000)
    d = doc(p)
    expect("rời màn khi đang tải: màn mới giữ nguyên, không bị 'Không tải được màn hình' đè lên",
           "Bạn không có quyền truy cập màn hình này" in d["view"] and "Không tải được" not in d["view"], d["view"][:100])
    c.close()

    # 1b. Lái xe mở link: bị chặn, không gọi server, không có tab
    c, p = mo(LAI_XE)
    d = doc(p)
    expect("lái xe mở #/sx-theo-don: 'không có quyền', không gọi server, menu không có tab",
           "Bạn không có quyền truy cập màn hình này" in d["view"] and not d["goi"]
           and p.query_selector('[data-nav="/sx-theo-don"]') is None, d["view"][:80])
    c.close()

    expect("không lỗi trang / console / HTTP", not errs, " | ".join(errs))
    browser.close()


def main():
    shots = None
    if "--shots" in sys.argv:
        shots = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(shots, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return _bo_qua("chưa cài `playwright`")
    exe = chromium_path()
    if not exe:
        return _bo_qua("không tìm thấy Chromium ở /opt/pw-browsers")

    imap, body = build_page_parts()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_sx_handler(imap, body))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = "http://127.0.0.1:%d" % srv.server_address[1]
    ok, bad = [], []
    try:
        with sync_playwright() as pw:
            try:
                run(pw, exe, root, shots, ok, bad)
            except Exception as e:  # noqa: BLE001 — kẹt bước nào thì nói bước đó, không traceback trần
                bad.append(f"kịch bản dừng giữa chừng: {type(e).__name__}: {str(e).splitlines()[0]}")
    finally:
        srv.shutdown()

    print("=" * 82)
    print("SX THEO ĐƠN (vanchuyen) — MÀN HÌNH THẬT TRONG CHROMIUM (portal thật, server giả)")
    print("=" * 82)
    for x in ok:
        print("  ✅ " + x)
    for x in bad:
        print("  ❌ " + x)
    print("=" * 82)
    if bad:
        print(f"KẾT QUẢ: ĐỎ — {len(bad)} mục")
        return 1
    print(f"KẾT QUẢ: ĐẠT {len(ok)}/{len(ok)} — tab cho Điều hành, 3 kiểu cộng, tick/chọn tất cả, lọc ngày, "
          "Excel/in, lỗi rõ ràng, không đua, điện thoại gọn")
    return 0


if __name__ == "__main__":
    sys.exit(main())
