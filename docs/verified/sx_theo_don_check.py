#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sx_theo_don_check — tab "SX theo đơn": cộng ĐÚNG hàng của các đơn NHÁP đã tick
"Cộng đơn", theo ngày / khách hàng / đơn chọn, ra Excel và phiếu in.

════════════════════════════════════════════════════════════════════════════
CÁI GÌ SAI THÌ XƯỞNG LÀM SAI HÀNG
════════════════════════════════════════════════════════════════════════════

  1. Lấy NHẦM đơn: đơn đã ghi sổ, đơn trả hàng, hay đơn KHÔNG tick "Cộng
     đơn" lọt vào là sản xuất thừa. Trường `custom_cộng_đơn` có dấu, người
     dùng tự tạo trên site — tên cột có thể là NFD; gõ cứng NFC vào SQL là
     lọc trượt hết (hoặc vỡ câu SQL). Phải dò tên cột THẬT.
  2. Quy đổi thùng/hộp: CÙNG LUẬT "Đơn tổng" của màn Điều hành (chạy thẳng
     hàm thật của dieu-phoi.js trên cùng dữ liệu để so). Hai chỗ cố ý khác,
     vì với sản xuất là làm thừa/thiếu hàng thật: ĐVT lạ (Cái…) KHÔNG thành
     thùng; thùng lẻ khi chưa có quy cách KHÔNG bị bỏ mất.
  3. Gom nhóm: theo ngày (tăng dần), theo khách hàng, theo các đơn chọn;
     tổng cộng khi có từ hai nhóm.
  4. Excel + phiếu in mang đúng con số đó, thoát HTML tên hàng/khách.
     In chi tiết từng đơn: ĐÚNG các đơn của phiếu tổng, cùng luật quy đổi, cột
     SL đặt theo ĐVT gốc (HỘP / NFD / trống gộp đúng), dòng cuối khớp phiếu tổng.
  5. Server CHỈ ĐỌC, có chốt quyền; quá giới hạn thì báo (bi_cat), không
     lặng lẽ cộng thiếu.
  6. Tab có trong shell cho Điều hành; BUILD khớp SHELL_BUILD.

Chạy KHÔNG CẦN BENCH (frappe giả + node, không cần gói npm):
    python3 docs/verified/sx_theo_don_check.py   # exit 0 = đạt
"""

import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
VIEW = os.path.join(REPO, "vanchuyen/public/vanchuyen/views/sx-theo-don.js")
DIEU_PHOI = os.path.join(REPO, "vanchuyen/public/vanchuyen/views/dieu-phoi.js")
FORMAT = os.path.join(REPO, "vanchuyen/public/vanchuyen/lib/format.js")
SHELL = os.path.join(REPO, "vanchuyen/public/vanchuyen/shell.js")
VCPY = os.path.join(REPO, "vanchuyen/www/vc.py")

ok_all = True


def check(label, cond, detail=""):
    global ok_all
    print(("  ✅ " if cond else "  ❌ ") + label + (f"  ({detail})" if detail else ""))
    if not cond:
        ok_all = False
    return cond


def muc(t):
    print("-" * 78)
    print("── " + t + " " + "─" * max(0, 70 - len(t)))


def _strip(path):
    src = open(path, encoding="utf-8").read()
    src = re.sub(r"^import .*?;\s*$", "", src, flags=re.M)
    return re.sub(r"^export ", "", src, flags=re.M)


def run_node(code):
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as f:
        f.write(code)
        tmp = f.name
    try:
        r = subprocess.run(["node", tmp], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(tmp)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "node lỗi").strip()[-500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def run_view(body):
    """sx-theo-don.js THẬT + lib/format.js THẬT; api/dom/toast giả."""
    code = (
        _strip(FORMAT)
        + "\nconst call = async () => ({}); const errText = (e) => String(e); const skeleton = () => '';\n"
          "const TOASTS = []; const showToast = (m, k) => TOASTS.push([m, k]);\n"
          "const document = { getElementById: () => null, createElement: () => ({ style: {} }), head: { appendChild() {} } };\n"
          "const window = {};\n"
        + _strip(VIEW)
        + "\n(async () => {\n" + body + "\n})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });\n"
    )
    return run_node(code)


# ── Dữ liệu mẫu (đúng dạng server trả) ────────────────────────────────────
HOP_NFD = unicodedata.normalize("NFD", "Hộp")


def it(code, name, qty, uom, qc):
    return {"item_code": code, "item_name": name, "qty": qty, "uom": uom, "quycach": qc}


O1 = {"name": "HD-0001", "customer": "LOTTE", "customer_name": "Lotte Mart", "posting_date": "2026-11-25",
      "po": "P1", "noi_giao": "Lotte Nam Sài Gòn", "company": "Công ty cổ phần Hoàng Giang",
      "items": [it("BDX900", "Bánh Rồng Vàng 900g", 3, "Thùng", 10), it("BDX600", "Bánh Rồng Vàng 600g", 5, "Hộp", 12)]}
O2 = {"name": "HD-0002", "customer": "COOP", "customer_name": "Coopmart", "posting_date": "2026-11-25",
      "po": "P2", "noi_giao": "Co.opMart Hà Đông", "company": "Công ty cổ phần Hoàng Giang",
      "items": [it("BDX900", "Bánh Rồng Vàng 900g", 1.5, "Thùng", 10), it("BDX600", "Bánh Rồng Vàng 600g", 10, HOP_NFD, 12)]}
O3 = {"name": "HD-0003", "customer": "LOTTE", "customer_name": "Lotte Mart", "posting_date": "2026-11-26",
      "po": "P3", "noi_giao": "Lotte Đà Nẵng", "company": "Công ty cổ phần Hoàng Giang",
      "items": [it("CP360", "Chocopie <360g>", 2.5, "Thùng", 0), it("KEO", "Kẹo gói", 120, "Cái", 24),
                it("BDX900", "Bánh Rồng Vàng 900g", 4, "", 10), it("BDX600", "Bánh Rồng Vàng 600g", 2, " HỘP ", 12)]}
DON = [O1, O2, O3]


# ════════════════════════════════════════════════════════════════════════════
# SERVER — frappe giả
# ════════════════════════════════════════════════════════════════════════════
class _D(dict):
    __getattr__ = dict.get


class Throw(Exception):
    pass


class PermErr(Exception):
    pass


COT_CONG_DON_NFD = unicodedata.normalize("NFD", "custom_cộng_đơn")


def fake_frappe(si_cols, item_cols, si_rows, items, item_rows, perm=True):
    fr = types.ModuleType("frappe")
    fr.PermissionError = PermErr

    def _throw(msg, exc=None):
        raise (exc or Throw)(str(msg))

    fr.throw = _throw
    fr._ = lambda s, *a, **k: s
    fr.whitelist = lambda *a, **k: (lambda f: f)
    fr.has_permission = lambda *a, **k: perm
    Q = []

    class DB:
        def get_table_columns(self, dt):
            return si_cols if dt == "Sales Invoice" else item_cols

        def sql(self, q, p=None, as_dict=False):
            Q.append((q, dict(p or {})))
            if "FROM `tabSales Invoice` si" in q:
                rows = [_D(r) for r in si_rows]
                # LIMIT như DB thật — để đột biến bớt giới hạn (+1) lộ ra.
                return rows[: p["lim"]] if "LIMIT %(lim)s" in q and p and "lim" in p else rows
            if "FROM `tabSales Invoice Item`" in q:
                return [_D(x) for x in items if x["parent"] in (p or {}).get("n", [])]
            if "FROM `tabItem`" in q:
                return [_D(x) for x in item_rows if x["name"] in (p or {}).get("c", [])]
            return []

        def __getattr__(self, name):  # set_value / commit / insert … → CẤM
            def _cam(*a, **k):
                Q.append(("GHI:" + name, {}))
                raise AssertionError("server SX theo đơn không được ghi: " + name)
            return _cam

    fr.db = DB()
    u = types.ModuleType("frappe.utils")
    u.cstr = lambda v: "" if v is None else str(v)
    u.flt = lambda v, p=None: float(v or 0)
    u.getdate = lambda v: datetime.date.fromisoformat(str(v)[:10])
    fr.utils = u
    sys.modules["frappe"] = fr
    sys.modules["frappe.utils"] = u
    return fr, Q


def nap_server(**kw):
    sys.path.insert(0, REPO)
    for m in [k for k in sys.modules if k.startswith("vanchuyen.api.sx_theo_don")]:
        del sys.modules[m]
    fr, Q = fake_frappe(**kw)
    import importlib
    return importlib.import_module("vanchuyen.api.sx_theo_don"), fr, Q


def si_row(o):
    return {"name": o["name"], "customer": o["customer"], "customer_name": o["customer_name"],
            "posting_date": datetime.date.fromisoformat(o["posting_date"]), "po": o["po"],
            "noi_giao": o["noi_giao"], "company": o["company"]}


def item_rows_of(orders):
    out = []
    for o in orders:
        for i in o["items"]:
            out.append({"parent": o["name"], "item_code": i["item_code"], "item_name": i["item_name"],
                        "qty": i["qty"], "uom": i["uom"]})
    return out


QC_ROWS = [{"name": "BDX900", "qc": "10"}, {"name": "BDX600", "qc": "12 hộp/thùng"},
           {"name": "CP360", "qc": None}, {"name": "KEO", "qc": "24"}]


def main():
    print("=" * 78)
    print("sx_theo_don_check — SX theo đơn: đúng đơn, đúng quy đổi, đúng nhóm, ra Excel/phiếu")
    print("=" * 78)

    # ── 1. Server ──────────────────────────────────────────────────────
    muc("1. Server: CHỈ đơn nháp + tick “Cộng đơn” (tên cột thật), chỉ đọc")
    base = dict(si_cols=["name", "docstatus", COT_CONG_DON_NFD, "custom_po_"], item_cols=["name", "custom_quycach"],
                si_rows=[si_row(o) for o in DON], items=item_rows_of(DON), item_rows=QC_ROWS)
    sx, fr, Q = nap_server(**base)
    res = sx.get_don_cong(tu_ngay="2026-11-25", den_ngay="2026-11-30")
    q_si = next(q for q in Q if "FROM `tabSales Invoice` si" in q[0])
    check("chỉ đơn NHÁP (docstatus = 0), bỏ hóa đơn trả hàng", "si.docstatus = 0" in q_si[0]
          and "COALESCE(si.is_return, 0) = 0" in q_si[0])
    check("lọc theo tick “Cộng đơn” bằng TÊN CỘT THẬT trên DB (NFD), không gõ cứng NFC",
          f"COALESCE(si.`{COT_CONG_DON_NFD}`, 0) = 1" in q_si[0], q_si[0][q_si[0].find("WHERE"):][:120])
    check("lọc ngày đơn từ–đến (tham số, không nối chuỗi)",
          "si.posting_date >= %(tu)s" in q_si[0] and "si.posting_date <= %(den)s" in q_si[0]
          and q_si[1].get("tu") == datetime.date(2026, 11, 25) and q_si[1].get("den") == datetime.date(2026, 11, 30))
    check("Số PO đọc từ custom_po_", "si.`custom_po_` AS po" in q_si[0])
    o = res["orders"]
    check("trả đủ 3 đơn, ngày dạng chuỗi ISO", [x["name"] for x in o] == ["HD-0001", "HD-0002", "HD-0003"]
          and o[0]["posting_date"] == "2026-11-25", str([x["posting_date"] for x in o]))
    check("dòng hàng gắn đúng đơn, giữ ĐVT gốc", [i["uom"] for i in o[2]["items"]] == ["Thùng", "Cái", "", " HỘP "])
    check("quy cách lấy số đầu tiên: '12 hộp/thùng' → 12, trống → 0",
          [i["quycach"] for i in o[0]["items"]] == [10, 12] and o[2]["items"][0]["quycach"] == 0)
    check("không chạm lệnh ghi nào (chỉ đọc)", not any(q[0].startswith("GHI:") for q in Q))
    check("không vượt giới hạn ⇒ bi_cat = False", res["bi_cat"] is False)
    SERVER_ORDERS = o

    sx, fr, Q = nap_server(**dict(base, si_cols=["name", "docstatus", "custom_po_"]))
    try:
        sx.get_don_cong()
        loi = ""
    except Throw as e:
        loi = str(e)
    check("chưa có trường custom_cộng_đơn ⇒ báo rõ cách tạo, không cộng bừa",
          "custom_cộng_đơn" in loi and "Check" in loi and not any("tabSales Invoice` si" in q[0] for q in Q), loi[:80])

    sx, fr, Q = nap_server(**dict(base, perm=False))
    try:
        sx.get_don_cong()
        bi_chan = False
    except PermErr:
        bi_chan = True
    check("không có quyền xem hóa đơn ⇒ chặn trước khi đọc", bi_chan and not Q)

    sx, fr, Q = nap_server(**dict(base, si_cols=["name", COT_CONG_DON_NFD], item_cols=["name"]))
    r2 = sx.get_don_cong()
    q_si = next(q for q in Q if "FROM `tabSales Invoice` si" in q[0])
    check("site chưa có custom_po_ / custom_quycach ⇒ vẫn chạy (PO trống, quy cách 0)",
          "NULL AS po" in q_si[0] and all(i["quycach"] == 0 for x in r2["orders"] for i in x["items"]))

    nhieu = [dict(si_row(O1), name=f"HD-{k:05d}") for k in range(sx.GIOI_HAN + 1)]
    sx, fr, Q = nap_server(**dict(base, si_rows=nhieu, items=[]))
    r3 = sx.get_don_cong()
    check(f"quá {sx.GIOI_HAN} đơn ⇒ bi_cat = True, trả đúng {sx.GIOI_HAN} đơn (trang báo lọc ngày)",
          r3["bi_cat"] is True and len(r3["orders"]) == sx.GIOI_HAN)

    # ── 2. Quy đổi ─────────────────────────────────────────────────────
    muc("2. Quy đổi thùng / hộp lẻ — cùng luật Đơn tổng; ĐVT lạ để riêng")
    d = run_view(
        f"const D = {json.dumps(SERVER_ORDERS, ensure_ascii=False)};"
        "const c = congHang(D); const by = {}; c.rows.forEach((p) => { by[p.item_code] = p; });"
        "console.log(JSON.stringify({ by, tong: c.tong, soDon: c.soDon, thuTu: c.rows.map((p) => p.item_code) }));")
    by, tong = d["by"], d["tong"]
    check("BDX900: 3 + 1,5 + 4 (ĐVT trống = thùng) thùng, quy cách 10 ⇒ 8 thùng + 5 hộp, tổng 85 hộp",
          (by["BDX900"]["thung"], by["BDX900"]["hop"], by["BDX900"]["tongHop"]) == (8, 5, 85), str(by["BDX900"]))
    check("BDX600: 5 + 10 (Hộp dạng NFD) + 2 (' HỘP ') hộp = 17, quy cách 12 ⇒ 1 thùng + 5 hộp",
          (by["BDX600"]["thung"], by["BDX600"]["hop"], by["BDX600"]["tongHop"]) == (1, 5, 17), str(by["BDX600"]))
    check("thùng lẻ mà CHƯA có quy cách ⇒ giữ 2,5 thùng (không bỏ mất phần lẻ)",
          by["CP360"]["thung"] == 2.5 and by["CP360"]["tongHop"] is None, str(by["CP360"]))
    check("ĐVT lạ 'Cái' ⇒ KHÔNG thành thùng, giữ riêng 120 Cái",
          by["KEO"]["thung"] == 0 and by["KEO"]["khac"] == {"Cái": 120}, str(by["KEO"]))
    check("dòng Cộng: 11,5 thùng + 10 hộp lẻ, 102 hộp quy đổi, kèm 120 Cái",
          (tong["thung"], tong["hop"], tong["tongHop"], tong["khac"]) == (11.5, 10, 102, {"Cái": 120}), str(tong))
    check("mặt hàng xếp theo tên (tiếng Việt)", d["thuTu"] == ["BDX600", "BDX900", "CP360", "KEO"], str(d["thuTu"]))

    # Đơn tổng so ĐVT đúng chữ "Hộp"/"Thùng" (chỉ cắt khoảng trắng) — đưa cùng bộ
    # đơn với ĐVT viết chuẩn (NFC, đúng hoa thường) để so con số hai bên.
    def dvt_chuan(u):
        return {"hộp": "Hộp", "thùng": "Thùng"}.get(unicodedata.normalize("NFC", u).strip().lower(), u)

    chuan = [{**o, "items": [{**x, "uom": dvt_chuan(x["uom"])} for x in o["items"]]} for o in DON]
    dt_code = (
        "const window = { frappe: { call: ({ args, callback }) => callback({ message: JSON.parse(args.names).map((n) => "
        "({ name: n, items: (DATA.find((o) => o.name === n) || { items: [] }).items })) }) },"
        " XLSX: { utils: { json_to_sheet: (d) => { SHEETS.push(d); return {}; }, book_new: () => ({}),"
        " book_append_sheet() {} }, writeFile() {} } };\n"
        "const document = { getElementById: () => null, createElement: () => ({ style: {} }), head: { appendChild() {} } };\n"
        f"const DATA = {json.dumps(chuan, ensure_ascii=False)}; const SHEETS = [];\n"
        # dieu-phoi.js gọi API qua lib/api.js (import bị cắt): cùng hợp đồng, qua frappe.call giả ở trên
        "const call = (method, args) => new Promise((ok, loi) => window.frappe.call({ method, args,"
        " callback: (r) => ok(r ? r.message : undefined), error: loi }));\n"
        + _strip(DIEU_PHOI)
        + "\n(async () => { allInvoices = DATA.map((o) => ({ name: o.name })); selectedInvoices = DATA.map((o) => o.name);"
          " await exportCombinedExcel('selected');"
          " const tong = {}; (SHEETS[0] || []).forEach((r) => { if (r['Mã']) tong[r['Mã']] = [r['Số thùng'], r['Lẻ']]; });"
          " console.log(JSON.stringify(tong)); })().catch((e) => { console.error(e && e.stack || e); process.exit(1); });\n")
    try:
        don_tong = run_node(dt_code)
    except RuntimeError as e:
        don_tong = {"lỗi": str(e)[:100]}
    d2 = run_view(f"const c = congHang({json.dumps(chuan, ensure_ascii=False)}); const o = {{}};"
                  " c.rows.forEach((p) => { o[p.item_code] = [p.thung, p.hop, p.khac]; }); console.log(JSON.stringify(o));")
    dtg = lambda k: don_tong.get(k)  # noqa: E731
    sxg = lambda k: (d2.get(k) or [None, None, None])  # noqa: E731
    check("CÙNG con số với “Đơn tổng” THẬT của màn Điều hành (dieu-phoi.js) với ĐVT Thùng / Hộp / trống "
          "(BDX900 8 thùng + 5 hộp, BDX600 1 thùng + 5 hộp)",
          dtg("BDX900") == sxg("BDX900")[:2] == [8, 5] and dtg("BDX600") == sxg("BDX600")[:2] == [1, 5],
          f"Đơn tổng {don_tong} · SX {d2}")
    check("chỗ CỐ Ý khác Đơn tổng ①: 2,5 thùng chưa có quy cách — Đơn tổng ra 2 (mất 0,5), SX giữ 2,5",
          dtg("CP360") == [2, 0] and sxg("CP360")[:2] == [2.5, 0], f"Đơn tổng {dtg('CP360')} · SX {sxg('CP360')}")
    check("chỗ CỐ Ý khác Đơn tổng ②: 120 Cái — Đơn tổng tính thành 120 THÙNG, SX để riêng 120 Cái",
          dtg("KEO") == [120, 0] and sxg("KEO") == [0, 0, {"Cái": 120}], f"Đơn tổng {dtg('KEO')} · SX {sxg('KEO')}")

    # ── 3. Gom nhóm ────────────────────────────────────────────────────
    muc("3. Gom nhóm: theo ngày / khách hàng / đơn chọn; tổng cộng khi ≥ 2 nhóm")
    d = run_view(
        f"const D = {json.dumps(SERVER_ORDERS, ensure_ascii=False)};"
        "const tom = (ds) => ds.map((g) => ({ k: g.key, n: g.nhan, don: g.orders.map((o) => o.name), thung: g.cong.tong.thung }));"
        "const ngay = nhomDon(D, 'ngay', new Set()), khach = nhomDon(D, 'khach', new Set());"
        "const chon = nhomDon(D, 'chon', new Set(['HD-0003', 'HD-0001'])), rong = nhomDon(D, 'chon', new Set());"
        "const lon = [D[2], { ...D[0], name: 'HD-0012', posting_date: '2026-12-01' }, D[0], D[1]], ngayLon = nhomDon(lon, 'ngay', new Set()), khachLon = nhomDon(lon, 'khach', new Set());"
        "const t = tongCong(ngay);"
        "console.log(JSON.stringify({ ngay: tom(ngay), khach: tom(khach), chon: tom(chon), rong: rong.length,"
        " ngayLon: ngayLon.map((g) => g.key), khachLon: khachLon.map((g) => g.nhan),"
        " tong: t && { n: t.nhan, don: t.orders.length, thung: t.cong.tong.thung }, motNhom: tongCong(chon) }));")
    check("theo ngày: 25/11 (2 đơn) rồi 26/11 (1 đơn), nhãn 'Ngày dd/mm/yyyy'",
          [(g["n"], g["don"]) for g in d["ngay"]] == [("Ngày 25/11/2026", ["HD-0001", "HD-0002"]),
                                                     ("Ngày 26/11/2026", ["HD-0003"])], str(d["ngay"]))
    check("theo khách hàng: Coopmart (1 đơn), Lotte Mart (2 đơn) — xếp theo tên",
          [(g["n"], g["don"]) for g in d["khach"]] == [("Coopmart", ["HD-0002"]), ("Lotte Mart", ["HD-0001", "HD-0003"])],
          str(d["khach"]))
    check("theo đơn chọn: một nhóm, CHỈ các đơn đã tick", [g["don"] for g in d["chon"]] == [["HD-0001", "HD-0003"]],
          str(d["chon"]))
    check("chưa tick đơn nào ⇒ không có nhóm (trang báo 'chưa chọn')", d["rong"] == 0)
    check("đơn đến lộn thứ tự, sang tháng mới (01/12 sau 26/11): ngày vẫn tăng dần, khách theo tên",
          d["ngayLon"] == ["2026-11-25", "2026-11-26", "2026-12-01"] and d["khachLon"] == ["Coopmart", "Lotte Mart"],
          f"{d['ngayLon']} · {d['khachLon']}")
    check("tổng cộng = cộng mọi nhóm (3 đơn, 11,5 thùng); một nhóm thì không lặp tổng",
          d["tong"] == {"n": "TỔNG CỘNG", "don": 3, "thung": 11.5} and d["motNhom"] is None, str(d["tong"]))

    # ── 4. Excel + phiếu in ────────────────────────────────────────────
    muc("4. Excel và phiếu in mang đúng con số, thoát HTML")
    d = run_view(
        f"const D = {json.dumps(SERVER_ORDERS, ensure_ascii=False)};"
        "const n = nhomDon(D, 'khach', new Set()); const t = tongCong(n);"
        "const sh = excelSheets(n, t, { cheDo: 'Theo khách hàng', luc: '30/11/2026 08:00' });"
        "const html = phieuHtml(n, t, { cheDo: 'Theo khách hàng', luc: '30/11/2026 08:00' });"
        "console.log(JSON.stringify({ sh, html }));")
    ten = [s[0] for s in d["sh"]]
    cong = d["sh"][0][1]
    check("3 sheet: Cộng hàng · Danh sách đơn · Chi tiết theo đơn", ten == ["Cộng hàng", "Danh sách đơn", "Chi tiết theo đơn"],
          str(ten))
    dong_tong = [r for r in cong if r[:1] == ["TỔNG CỘNG · 3 đơn"]]
    tong_row = cong[cong.index(dong_tong[0]) + 6] if dong_tong else []
    check("sheet Cộng hàng: nhóm từng khách + TỔNG CỘNG, dòng Cộng là SỐ (11,5 thùng, 10 lẻ, 102 hộp)",
          bool(dong_tong) and tong_row[:7] == ["", "", "Cộng", "", 11.5, 10, 102], str(tong_row))
    check("ĐVT lạ ghi rõ ở cột ĐVT khác ('120 Cái')", any(r[-1:] == ["120 Cái"] for r in cong if len(r) == 8))
    check("Danh sách đơn đủ 3 đơn, ngày dd/mm/yyyy",
          len(d["sh"][1][1]) == 4 and d["sh"][1][1][1][1] in ("25/11/2026",), str(d["sh"][1][1][1]))
    check("Chi tiết theo đơn: đủ 8 dòng hàng gốc (ĐVT, SL gốc để đối chiếu)", len(d["sh"][2][1]) == 1 + 8)
    h = d["html"]
    check("phiếu in: tiêu đề, tên công ty, kiểu cộng, chữ ký",
          "PHIẾU SẢN XUẤT THEO ĐƠN" in h and "Công ty cổ phần Hoàng Giang" in h and "Theo khách hàng" in h
          and "Phụ trách sản xuất" in h)
    check("phiếu in: mỗi khách một bảng + TỔNG CỘNG", "Coopmart · 1 đơn" in h and "Lotte Mart · 2 đơn" in h
          and "TỔNG CỘNG · 3 đơn" in h)
    check("phiếu in: thoát HTML tên hàng ('Chocopie <360g>')", "Chocopie &lt;360g&gt;" in h and "<360g>" not in h)
    check("phiếu in: danh sách đơn đã cộng kèm Số PO", "Danh sách đơn đã cộng (3)" in h and ">P3<" in h)

    # ── 4b. Chi tiết từng đơn ─────────────────────────────────────────
    muc("4b. In chi tiết từng đơn: đúng các đơn của phiếu tổng, cùng luật quy đổi, SL đặt đối chiếu được")
    d = run_view(
        f"const D = {json.dumps(SERVER_ORDERS, ensure_ascii=False)};"
        "const meta = { cheDo: 'Theo khách hàng', luc: '30/11/2026 08:00' };"
        "const n = nhomDon(D, 'khach', new Set());"
        "const html = chiTietHtml(n, meta, false), html1 = chiTietHtml(n, meta, true);"
        "const khoi = html.split('<div class=\"ct-tong\">')[0].split('<div class=\"ct\">').slice(1).map((k) => k.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim());"
        "const chon = chiTietHtml(nhomDon(D, 'chon', new Set(['HD-0003'])), { cheDo: 'Theo đơn chọn', luc: '' }, false);"
        "const gop = congHang([{ items: [{ item_code: 'B6', item_name: 'B6', qty: 7, uom: 'Hộp', quycach: 12 },"
        " { item_code: 'B6', item_name: 'B6', qty: 7, uom: 'hộp ', quycach: 12 }, { item_code: 'B6', item_name: 'B6', qty: 1, uom: 'Thùng', quycach: 12 }] }]).rows[0];"
        "console.log(JSON.stringify({ html, html1, khoi, chon, gop }));")
    h, khoi = d["html"], d["khoi"]
    check("tiêu đề 'CHI TIẾT TỪNG ĐƠN', kiểu cộng + số đơn, tên công ty",
          "<h1>CHI TIẾT TỪNG ĐƠN</h1>" in h and "Theo khách hàng · 3 đơn" in h and "Công ty cổ phần Hoàng Giang" in h)
    check("mỗi đơn một khối, theo thứ tự nhóm của kiểu cộng (Coopmart rồi Lotte), đánh số i/n",
          [k.split(" · ")[1] for k in khoi] == ["HD-0002", "HD-0001", "HD-0003"]
          and all(k.startswith(f"Đơn {i + 1}/3 · ") for i, k in enumerate(khoi)), str([k[:40] for k in khoi]))
    check("đầu khối: ngày, Số PO, khách hàng, nơi giao",
          khoi[0].startswith("Đơn 1/3 · HD-0002 · Ngày 25/11/2026 · Số PO: P2 Khách hàng: Coopmart · Nơi giao: Co.opMart Hà Đông"),
          khoi[0][:110])
    check("bảng có cột SL đặt (ĐVT gốc) cạnh số thùng / lẻ hộp / tổng hộp",
          "STT Mã hàng Tên sản phẩm Quy cách SL đặt Số thùng Lẻ (hộp) Tổng hộp" in khoi[0])
    check("HD-0002: 10 Hộp (NFD) → 10 lẻ; 1,5 Thùng → 1 thùng + 5 hộp; Cộng 1 thùng · 15 lẻ · 25 hộp",
          "1 BDX600 Bánh Rồng Vàng 600g 12 10 Hộp 0 10 10" in khoi[0]
          and "2 BDX900 Bánh Rồng Vàng 900g 10 1,5 Thùng 1 5 15" in khoi[0] and khoi[0].endswith("Cộng 1 15 25"), khoi[0][-150:])
    check("HD-0003: ' HỘP ' ghi 'Hộp', ĐVT trống ghi 'Thùng', 2,5 thùng chưa quy cách giữ nguyên, 120 Cái để riêng",
          "1 BDX600 Bánh Rồng Vàng 600g 12 2 Hộp 0 2 2" in khoi[2] and "2 BDX900 Bánh Rồng Vàng 900g 10 4 Thùng 4 40" in khoi[2]
          and "3 CP360 Chocopie &lt;360g&gt; 2,5 Thùng 2,5" in khoi[2] and "4 KEO Kẹo gói 24 120 Cái 0 0 120 Cái" in khoi[2]
          and khoi[2].endswith("Cộng 6,5 2 42 120 Cái"), khoi[2][-220:])
    check("tên hàng có '<' được thoát HTML trong chi tiết", "Chocopie &lt;360g&gt;" in h and "Chocopie <360g>" not in h)
    check("dòng cuối = phiếu tổng (hộp lẻ đủ thùng quy lên thùng): 11,5 thùng + 10 hộp lẻ · 102 hộp quy đổi · 120 Cái",
          "Cộng 3 đơn (như phiếu tổng, hộp lẻ đủ thùng đã quy lên thùng): 11,5 thùng + 10 hộp lẻ · 102 hộp quy đổi · 120 Cái" in h)
    check("tổng hộp quy đổi của từng đơn cộng lại = 102 (khớp phiếu tổng)", 25 + 35 + 42 == 102 and khoi[1].endswith("Cộng 3 5 35"),
          khoi[1][-60:])
    check("một mặt hàng nhiều dòng trong đơn: SL đặt cộng dồn theo ĐVT (14 Hộp + 1 Thùng → 2 thùng + 2 hộp)",
          d["gop"]["dat"] == {"Hộp": 14, "Thùng": 1} and (d["gop"]["thung"], d["gop"]["hop"]) == (2, 2), str(d["gop"]))
    check("chỉ in các đơn của phiếu tổng đang xem (Theo đơn chọn 1 đơn ⇒ đúng 1 khối)",
          d["chon"].count('<div class="ct">') == 1 and "Đơn 1/1 · HD-0003" in d["chon"] and "HD-0001" not in d["chon"])
    check("'Mỗi đơn 1 trang': thân trang có lớp mot-trang + luật ngắt trang trước mỗi đơn sau đơn đầu",
          '<body class="mot-trang">' in d["html1"] and '<body class="mot-trang">' not in h
          and ".mot-trang .ct+.ct{break-before:page;page-break-before:always;" in h)
    check("khối đơn không bị cắt ngang trang khi in liền", ".ct{break-inside:avoid;page-break-inside:avoid;" in h)

    # ── 5. Vỏ portal ───────────────────────────────────────────────────
    muc("5. Tab có trong shell cho Điều hành; BUILD khớp; import trỏ tới tệp có thật")
    shell = open(SHELL, encoding="utf-8").read()
    check("route /sx-theo-don → views/sx-theo-don.js, vai trò Điều hành",
          '{ path: "/sx-theo-don", module: "./views/sx-theo-don.js", label: "SX theo đơn", icon: "fa-industry", '
          'roles: ["dieu_hanh"] }' in shell)
    b1 = re.search(r'const BUILD = "([^"]+)"', shell)
    b2 = re.search(r'SHELL_BUILD = "([^"]+)"', open(VCPY, encoding="utf-8").read())
    check("BUILD (shell.js) == SHELL_BUILD (vc.py)", b1 and b2 and b1.group(1) == b2.group(1),
          f"{b1 and b1.group(1)} / {b2 and b2.group(1)}")
    imp = re.findall(r'^import .*? from "\.\./(.+?)";', open(VIEW, encoding="utf-8").read(), flags=re.M)
    check("mọi module dùng chung view import đều có thật",
          imp and all(os.path.isfile(os.path.join(os.path.dirname(SHELL), m)) for m in imp), str(imp))
    dp = open(DIEU_PHOI, encoding="utf-8").read()
    src = re.search(r'XLSX_SRC = "([^"]+)"', open(VIEW, encoding="utf-8").read())
    check("Excel dùng CÙNG thư viện, cùng bản với màn Điều hành", src and src.group(1) in dp)

    print("=" * 78)
    if ok_all:
        print("KẾT QUẢ: ĐẠT — đúng đơn nháp đã tick, quy đổi khớp Đơn tổng (ĐVT lạ để riêng), "
              "nhóm đúng, Excel/phiếu in mang đúng số.")
        return 0
    print("KẾT QUẢ: CÓ MỤC KHÔNG ĐẠT ❌")
    return 1


if __name__ == "__main__":
    sys.exit(main())
