#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""sdt_lai_xe_check — ĐƠN ĐI HAI CHUYẾN phải LƯU LẠI ĐƯỢC.

════════════════════════════════════════════════════════════════════════════
CON BUG PHÉP KIỂM NÀY CANH
════════════════════════════════════════════════════════════════════════════

Một đơn tách hai chuyến, hai lái xe: `_reconcile_one` stamp ngược lên Sales Invoice
chuỗi GỘP theo thứ tự chuyến — tên "A / B", xe "29C-1 / 29C-2", SĐT
"0963602033 / 0367216323". Stamp đi bằng `db.set_value` nên không qua kiểm tra nào,
giá trị nằm im trong DB. Rồi kế toán sửa đơn và bấm Lưu / Cập nhật: `save()` chạy
`_validate_data_fields` của Frappe v16 trên MỌI field Data — field
`custom_điện_thoại_lái_xe` khai `options: Phone` thì giá trị bị so với

    PHONE_NUMBER_PATTERN = r"([0-9\ \+\_\-\,\.\*\#\(\)]){1,20}$"

— không có "/", và tối đa 20 ký tự. Lưu chết:
"0963602033 / 0367216323 is not a valid Phone Number". Đổi dấu nối cũng không cứu:
hai số 10 chữ số nối bằng dấu phẩy đã 21 ký tự, vượt trần 20.

Sửa: field đó là chuỗi GỘP (build brief: "Data — Reconcile ghi tổng hợp"), không
phải MỘT số điện thoại → Data TRƠN, bỏ `options: Phone` ở fixture của app. Fixture
không mang `modified` nên `bench migrate` nạp lại mỗi lần — định nghĩa trên site đổi
theo, không cần patch. Đơn đã mang chuỗi gộp thì Lưu lại được ngay sau migrate.

Bộ kiểm chạy `_reconcile_one` THẬT với hai chuyến, rồi đưa MỌI giá trị nó ghi qua
đúng luật `_validate_data_fields` của Frappe v16 (chép nguyên regex) theo định nghĩa
field trong `fixtures/custom_field.json`. Ai export fixtures từ một site còn để
"Phone" mà chép ngược về repo là đỏ ngay ở đây.

Chạy KHÔNG CẦN BENCH:
    python3 docs/verified/sdt_lai_xe_check.py   # exit 0 = đạt
"""

import json
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FIXTURE = os.path.join(REPO, "vanchuyen", "fixtures", "custom_field.json")

ok_all = True


def check(label, cond, detail=""):
    global ok_all
    print(("  ✅ " if cond else "  ❌ ") + label + (f"  ({detail})" if detail else ""))
    if not cond:
        ok_all = False
    return cond


# ════════════════════════════════════════════════════════════════════════════
# LUẬT KIỂM CỦA FRAPPE v16 — chép NGUYÊN (frappe/utils/__init__.py,
# frappe/model/document.py `_validate_data_fields`), không tự nghĩ ra luật khác.
# ════════════════════════════════════════════════════════════════════════════
PHONE_NUMBER_PATTERN = re.compile(r"([0-9\ \+\_\-\,\.\*\#\(\)]){1,20}$")


def loi_khi_luu(df, value):
    """Câu lỗi `save()` của Frappe v16 ném ra với giá trị này ở field `df`; None nếu qua."""
    if not value:
        return None
    if df.get("fieldtype") == "Phone":
        # validate_phone_number_with_country_code: một số có mã nước — chuỗi gộp không bao giờ qua.
        return None if " / " not in str(value) else (
            f"Phone Number {value} set in field {df.get('fieldname')} is not valid.")
    if df.get("fieldtype") == "Data" and df.get("options") == "Phone":
        v = str(value).strip()
        if not PHONE_NUMBER_PATTERN.match(v):
            return f"{v} is not a valid Phone Number"
    return None


# ════════════════════════════════════════════════════════════════════════════
# BỘ GIẢ FRAPPE + DB — chỉ đủ cho `_reconcile_one`
# ════════════════════════════════════════════════════════════════════════════
class _D(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


class Throw(Exception):
    pass


SI = {}      # name -> field Sales Invoice
TRIPS = []   # các chuyến đang giữ đơn (kết quả `_trips_holding`)
SO = {"xep": 0.0, "giao": 0.0}
WROTE = {}   # name -> dict đã stamp ngược


def _stub_frappe():
    fr = types.ModuleType("frappe")
    fr.ValidationError = Throw

    def _throw(msg, exc=None):
        raise Throw(str(msg))

    fr.throw = _throw
    fr._ = lambda s, *a, **k: s
    fr.whitelist = lambda *a, **k: (lambda f: f)
    fr.msgprint = lambda *a, **k: None
    fr.log_error = lambda *a, **k: None
    fr._dict = _D
    fr.session = types.SimpleNamespace(user="check@local")
    fr.get_all = lambda *a, **k: []

    class _DB:
        def get_value(self, dt, name=None, fields=None, **k):
            if dt != "Sales Invoice" or not isinstance(fields, str):
                return None
            return (SI.get(name) or {}).get(fields)

        def set_value(self, dt, name, values, **k):
            WROTE.setdefault(name, {}).update(values)

        def sql(self, query, values=None, **k):
            q = " ".join(str(query).split())
            if "SELECT cx.name" in q:
                return [_D(t) for t in TRIPS]
            if "SUM(cxd.so_kien)" in q:
                return [[SO["giao"] if "trang_thai_giao = 'Đã giao'" in q else SO["xep"]]]
            if "COUNT(*)" in q:
                return [[0]]
            return []

        def exists(self, *a, **k):
            return True

        def has_column(self, *a, **k):
            return True

    fr.db = _DB()
    sys.modules["frappe"] = fr

    fu = types.ModuleType("frappe.utils")
    fu.flt = lambda v, p=None: float(v or 0)
    fu.cint = lambda v: int(float(v or 0))
    fu.nowdate = lambda: "2026-11-24"
    fu.now = lambda: "2026-11-24 00:00:00"
    fu.getdate = lambda v=None: __import__("datetime").date.fromisoformat(str(v or "2026-11-24")[:10])
    sys.modules["frappe.utils"] = fu
    fm = types.ModuleType("frappe.model")
    fmd = types.ModuleType("frappe.model.document")
    fmd.Document = type("Document", (), {})
    sys.modules["frappe.model"] = fm
    sys.modules["frappe.model.document"] = fmd
    return fr


def main():
    _stub_frappe()
    sys.path.insert(0, REPO)
    import importlib

    cx = importlib.import_module("vanchuyen.van_chuyen.doctype.chuyen_xe.chuyen_xe")
    defs = {f["fieldname"]: f for f in json.load(open(FIXTURE, encoding="utf-8"))
            if f.get("dt") == "Sales Invoice"}

    print("=" * 78)
    print("sdt_lai_xe_check — đơn đi hai chuyến phải lưu lại được trên Desk")
    print("=" * 78)

    print("-" * 78)
    print("── 1. Bộ giả luật Frappe tái hiện ĐÚNG lỗi người dùng gặp ───────────────")
    cu = {"fieldname": "custom_điện_thoại_lái_xe", "fieldtype": "Data", "options": "Phone"}
    check("định nghĩa CŨ (Data + Phone) + chuỗi gộp 2 số -> đúng câu lỗi người dùng chụp",
          loi_khi_luu(cu, "0963602033 / 0367216323") == "0963602033 / 0367216323 is not a valid Phone Number",
          str(loi_khi_luu(cu, "0963602033 / 0367216323")))
    check("một số thì qua (đơn một chuyến không bao giờ lỗi — vì vậy lỗi chỉ lộ ở đơn tách chuyến)",
          loi_khi_luu(cu, "0963602033") is None)
    check("đổi dấu nối sang dấu phẩy KHÔNG cứu được: hai số đã 21 ký tự, vượt trần 20 của Frappe",
          loi_khi_luu(cu, "0963602033,0367216323") is not None)

    print("-" * 78)
    print("── 2. `_reconcile_one` thật: đơn tách 2 chuyến, 2 lái xe ────────────────")
    SI["SI-2C"] = {"custom_tổng_kiện": 10, "custom_trạng_thái_vận_chuyển": ""}
    TRIPS[:] = [
        dict(name="CX-1", lai_xe="LX-A", ten_lai_xe="Nguyễn Văn A", sdt_lai_xe="0963602033",
             xe="29C-11111", trang_thai="Đang giao", creation="2026-11-20 08:00:00"),
        dict(name="CX-2", lai_xe="LX-B", ten_lai_xe="Trần Văn B", sdt_lai_xe="0367216323",
             xe="29C-22222", trang_thai="Đang giao", creation="2026-11-21 08:00:00"),
    ]
    SO.update(xep=10, giao=0)
    cx._reconcile_one("SI-2C")
    w = WROTE.get("SI-2C", {})
    check("SĐT gộp đúng thứ tự chuyến (vẫn đủ 2 số cho người xem đơn)",
          w.get("custom_điện_thoại_lái_xe") == "0963602033 / 0367216323", str(w.get("custom_điện_thoại_lái_xe")))
    check("tên + biển số gộp CÙNG thứ tự (vị trí i ↔ chuyến i)",
          w.get("custom_tên_lái_xe") == "Nguyễn Văn A / Trần Văn B" and w.get("custom_xe") == "29C-11111 / 29C-22222")
    check("Link lái xe (một giá trị) = lái xe của chuyến MỚI NHẤT", w.get("custom_lái_xe") == "LX-B")
    loi = {f: loi_khi_luu(defs[f], v) for f, v in w.items() if f in defs}
    hong = {f: m for f, m in loi.items() if m}
    check("MỌI giá trị reconcile ghi đều qua luật kiểm của Frappe khi kế toán bấm Lưu / Cập nhật đơn",
          not hong, str(hong))
    df = defs.get("custom_điện_thoại_lái_xe", {})
    check("fixtures: 'Điện thoại lái xe' là Data TRƠN (không `options: Phone`, không kiểu Phone)",
          df.get("fieldtype") == "Data" and not df.get("options"), str({k: df.get(k) for k in ("fieldtype", "options")}))
    check("fixtures: không mang `modified` — `bench migrate` nạp lại, site tự bỏ Phone",
          "modified" not in df)

    print("-" * 78)
    print("── 3. Đơn một chuyến không đổi gì ───────────────────────────────────────")
    WROTE.clear()
    SI["SI-1C"] = {"custom_tổng_kiện": 5, "custom_trạng_thái_vận_chuyển": ""}
    TRIPS[:] = TRIPS[:1]
    SO.update(xep=5, giao=0)
    cx._reconcile_one("SI-1C")
    w = WROTE.get("SI-1C", {})
    check("một chuyến: SĐT là đúng một số, không dấu nối",
          w.get("custom_điện_thoại_lái_xe") == "0963602033" and w.get("custom_tên_lái_xe") == "Nguyễn Văn A")

    print("=" * 78)
    print("KẾT QUẢ: ĐẠT — đơn tách nhiều chuyến lưu lại được, SĐT vẫn đủ các lái xe" if ok_all
          else "KẾT QUẢ: CÓ MỤC ĐỎ")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
