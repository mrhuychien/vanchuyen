#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kiểm ĐỘT BIẾN cho tab "SX theo đơn".

Mỗi đột biến là một cách làm hỏng mà màn vẫn chạy, không báo lỗi gì: lấy nhầm đơn (đã ghi
sổ, trả hàng, không tick), lọc trượt vì gõ cứng tên cột có dấu, quy đổi thùng/hộp sai (ĐVT
lạ thành thùng, mất phần thùng lẻ), gom nhóm sai, Excel ghi số thành chữ, phiếu chạy HTML,
kết quả tải cũ đè kết quả mới, tab lọt sang vai trò khác, menu tràn ở 820px. Đột biến nào
không làm bộ kiểm đỏ là bộ kiểm đang canh hớ.

Bộ kiểm canh từng đột biến: L = sx_theo_don_check (tính toán), U = sx_theo_don_ui_check
(màn hình thật trong Chromium), N = nav_nhom_check (menu). U / N cần Python có playwright;
không có thì các đột biến đó BỎ QUA (nói rõ), không tính là bắt được.

    python3 docs/verified/sx_theo_don_mutation_check.py          # tất cả
    python3 docs/verified/sx_theo_don_mutation_check.py 27 44    # chỉ các đột biến số đó
"""
import io
import os
import re
import shutil
import subprocess
import sys

# .../vanchuyen/docs/verified/<file> → gốc repo là 2 bậc cha.
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CHECK = {"L": "docs/verified/sx_theo_don_check.py", "U": "docs/verified/sx_theo_don_ui_check.py",
         "N": "docs/verified/nav_nhom_check.py"}
PY = "vanchuyen/api/sx_theo_don.py"
JSV = "vanchuyen/public/vanchuyen/views/sx-theo-don.js"
SHELL = "vanchuyen/public/vanchuyen/shell.js"
CSS = "vanchuyen/public/vanchuyen/shell.css"
VCPY = "vanchuyen/www/vc.py"


def _build_hien_tai():
    src = io.open(os.path.join(REPO, VCPY), encoding="utf-8").read()
    return re.search(r'SHELL_BUILD = "[^"]+"', src).group(0)


M = [
    # ── Server: lấy đúng đơn ───────────────────────────────────────────
    ("1. lấy cả đơn đã ghi sổ (bỏ lọc docstatus = 0)", "L", PY,
     '["si.docstatus = 0", "COALESCE', '["COALESCE'),
    ("2. lấy cả hóa đơn trả hàng (bỏ lọc is_return)", "L", PY,
     '"COALESCE(si.is_return, 0) = 0", ', ""),
    ("3. gõ cứng tên cột NFC thay vì tên cột thật trên DB", "L", PY,
     'f"COALESCE(si.`{cot}`, 0) = 1"', 'f"COALESCE(si.`{TRUONG_CONG_DON}`, 0) = 1"'),
    ("4. chưa có trường custom_cộng_đơn mà vẫn chạy (không báo cách tạo)", "L", PY,
     "\tif not cot:\n\t\tfrappe.throw(_(", "\tif False:\n\t\tfrappe.throw(_("),
    ("5. bỏ chốt quyền xem hóa đơn", "L", PY,
     '\t_require_si_read()\n\tcot = _cot("Sales Invoice", TRUONG_CONG_DON)', '\tcot = _cot("Sales Invoice", TRUONG_CONG_DON)'),
    ("6. nối chuỗi ngày vào SQL thay vì tham số", "L", PY,
     'conds.append("si.posting_date >= %(tu)s")', "conds.append(f\"si.posting_date >= '{tu_ngay}'\")"),
    ("7. LIMIT đúng bằng giới hạn (không biết bị cắt)", "L", PY,
     'p = {"lim": GIOI_HAN + 1}', 'p = {"lim": GIOI_HAN}'),
    ("8. quy cách '12 hộp/thùng' đọc thành 0", "L", PY,
     'm = re.search(r"\\d+", cstr(raw))', 'm = re.fullmatch(r"\\d+", cstr(raw))'),
    ("9. server ghi vào DB (phải chỉ đọc)", "L", PY,
     '\treturn {"orders": orders, "bi_cat": bi_cat, "gioi_han": GIOI_HAN}',
     '\tfrappe.db.commit()\n\treturn {"orders": orders, "bi_cat": bi_cat, "gioi_han": GIOI_HAN}'),

    # ── Quy đổi thùng / hộp ────────────────────────────────────────────
    ("10. ĐVT 'Hộp' gõ dạng NFD không nhận ra là hộp", "L", JSV,
     '.normalize("NFD")', '.normalize("NFC")'),
    ("11. ĐVT lạ (Cái) tính thành thùng như Đơn tổng", "L", JSV,
     "p.khac[dvt] = (p.khac[dvt] || 0) + qty;", "p.thung += Math.floor(qty);"),
    ("12. thùng lẻ chưa có quy cách bị bỏ mất phần lẻ", "L", JSV,
     "else p.thung += le;", "else void 0;"),
    ("13. hộp đủ thùng không quy lên thùng", "L", JSV,
     "if (p.quycach > 0 && p.hop >= p.quycach) {", "if (false) {"),
    ("14. phần thùng lẻ không đổi ra hộp dù có quy cách", "L", JSV,
     "if (p.quycach > 0) p.hop += Math.round(le * p.quycach);", "if (p.quycach > 0) p.thung += le;"),

    # ── Gom nhóm ───────────────────────────────────────────────────────
    ("15. không sắp nhóm (theo thứ tự đơn đến)", "L", JSV,
     'if (cheDo === "ngay") ds.sort((a, b) => a.key.localeCompare(b.key));\n\telse ds.sort((a, b) => a.nhan.localeCompare(b.nhan, "vi"));',
     ""),
    ("16. sắp ngày theo nhãn dd/mm/yyyy (01/12 lên trước 26/11)", "L", JSV,
     "ds.sort((a, b) => a.key.localeCompare(b.key));", "ds.sort((a, b) => a.nhan.localeCompare(b.nhan));"),
    ("17. 'Theo đơn chọn' cộng cả đơn không tick", "L", JSV,
     "const ds = (orders || []).filter((o) => chon.has(o.name));", "const ds = orders || [];"),
    ("18. một nhóm vẫn in thêm TỔNG CỘNG trùng", "L", JSV,
     "if (nhom.length < 2) return null;", "if (!nhom.length) return null;"),

    # ── Excel / phiếu in ───────────────────────────────────────────────
    ("19. phiếu in không thoát HTML tên hàng", "L", JSV,
     "<td>${escapeHtml(p.item_code)}</td><td>${escapeHtml(p.item_name)}</td>",
     "<td>${escapeHtml(p.item_code)}</td><td>${p.item_name}</td>"),
    ("20. Excel dòng Cộng ghi số thành CHỮ (không cộng/lọc được)", "L", JSV,
     'cong.push(["", "", "Cộng", "", t.thung, t.hop,', 'cong.push(["", "", "Cộng", "", formatNumber(t.thung, 3), t.hop,'),
    ("21. Excel 'Danh sách đơn' chỉ lấy nhóm đầu", "L", JSV,
     "const don = nhom.flatMap((g) => g.orders);\n\tconst dsDon = [[", "const don = nhom[0].orders;\n\tconst dsDon = [["),

    # ── In chi tiết từng đơn ───────────────────────────────────────────
    ("39. SL đặt ghi đè thay vì cộng dồn (mặt hàng nhiều dòng)", "L", JSV,
     "p.dat[dvt] = (p.dat[dvt] || 0) + qty;", "p.dat[dvt] = qty;"),
    ("40. SL đặt giữ nguyên ĐVT gõ lệch ('HỘP', NFD) — đối chiếu rối", "L", JSV,
     'const dvt = k === "hop" ? "Hộp"', 'const dvt = k === "hop" ? String(it.uom).trim()'),
    ("41. chi tiết đơn mất cột SL đặt", "L", JSV,
     '${coDat ? `<td class="n">${escapeHtml(khacText(p.dat))}</td>` : ""}', ""),
    ("42. dòng cuối chi tiết cộng tay từng đơn (không khớp phiếu tổng)", "L", JSV,
     "const t = congHang(cacDon).tong;",
     "const t = cacDon.map((o) => congHang([o]).tong).reduce((a, x) => ({ thung: a.thung + x.thung, hop: a.hop + x.hop, "
     "tongHop: a.tongHop + x.tongHop, khac: x.khac }), { thung: 0, hop: 0, tongHop: 0, khac: {} });"),
    ("43. khối đơn bị cắt ngang trang khi in liền", "L", JSV,
     ".ct{break-inside:avoid;page-break-inside:avoid;", ".ct{"),
    ("44. In chi tiết lấy cả đơn KHÔNG thuộc phiếu tổng (Theo đơn chọn)", "U", JSV,
     "inHtml(chiTietHtml(nhom, ", "inHtml(chiTietHtml([{ orders: S.orders }], "),
    ("45. chi tiết không thoát HTML tên khách", "U", JSV,
     "Khách hàng: <b>${escapeHtml(o.customer_name || o.customer)}</b>", "Khách hàng: <b>${o.customer_name || o.customer}</b>"),
    ("46. 'Mỗi đơn 1 trang' tick mà không ngắt trang", "U", JSV,
     ".mot-trang .ct+.ct{break-before:page;page-break-before:always;", ".mot-trang .ct+.ct{"),
    ("47. 'Mỗi đơn 1 trang' không nhớ qua lần tải lại", "U", JSV,
     'localStorage.setItem(KHOA_MOT_TRANG, motTrang.checked ? "1" : "0");', "void 0;"),
    ("48. chưa chọn đơn mà vẫn in chi tiết rỗng", "U", JSV,
     '"Không có đơn để in chi tiết", "warning");\n\t\treturn;', '"Không có đơn để in chi tiết", "warning");'),

    # ── Màn hình (Chromium) ────────────────────────────────────────────
    ("22. bỏ hẳn chốt lượt tải (kết quả cũ đè, vẽ vào màn đã đóng)", "U", JSV,
     "const conHieuLuc = () => luot === S.luot && box.isConnected;", "const conHieuLuc = () => true;"),
    ("23. chỉ chốt 'màn còn trên trang' — đổi ngày nhanh, kết quả cũ đè mới", "U", JSV,
     "const conHieuLuc = () => luot === S.luot && box.isConnected;", "const conHieuLuc = () => box.isConnected;"),
    ("24. chỉ chốt lượt — rời màn khi đang tải thì vẽ đè màn khác", "U", JSV,
     "const conHieuLuc = () => luot === S.luot && box.isConnected;", "const conHieuLuc = () => luot === S.luot;"),
    ("25. lọc ngày xong vẫn giữ tick đơn đã rơi khỏi danh sách", "U", JSV,
     "S.chon = new Set([...S.chon].filter((n) => con.has(n)));", ""),
    ("26. danh sách không thoát HTML tên khách", "U", JSV,
     '<td data-label="Khách hàng">${escapeHtml(o.customer_name || o.customer)}</td>',
     '<td data-label="Khách hàng">${o.customer_name || o.customer}</td>'),
    ("27. tải thư viện Excel ngay khi mở màn (thêm ~900KB mỗi lần)", "U", JSV,
     '\tdocument.getElementById("sx-in-ct").addEventListener("click", inChiTiet);',
     '\tdocument.getElementById("sx-in-ct").addEventListener("click", inChiTiet);\n\tloadXLSX();'),
    ("28. chưa chọn đơn mà vẫn xuất Excel rỗng", "U", JSV,
     '"Không có đơn để xuất", "warning");\n\t\treturn;', '"Không có đơn để xuất", "warning");'),
    ("29. In phiếu không mở hộp thoại in", "U", JSV,
     "\t\t\tifr.contentWindow.print();\n", ""),
    ("30. bấm chip kiểu cộng không đổi kiểu", "U", JSV,
     "\t\t\tS.cheDo = b.dataset.k;\n", ""),
    ("31. tick đơn không cập nhật bảng cộng", "U", JSV,
     "\t\t\tcapNhatNutChon();\n\t\t\tveCong();\n\t\t})", "\t\t\tcapNhatNutChon();\n\t\t})"),
    ("32. 'Chọn tất cả' bấm lại không bỏ chọn", "U", JSV,
     "S.chon = S.orders.length && S.chon.size === S.orders.length ? new Set() : new Set(S.orders.map((o) => o.name));",
     "S.chon = new Set(S.orders.map((o) => o.name));"),
    ("33. lọc ngày không gửi lên server", "U", JSV,
     "{ tu_ngay: S.tu || undefined, den_ngay: S.den || undefined }", "{}"),
    ("34. điện thoại: ô trống dòng Cộng chiếm chỗ", "U", JSV,
     " .sx-tot td:empty { display:none; }", ""),
    ("35. tab lọt sang vai trò lái xe", "U", SHELL,
     'label: "SX theo đơn", icon: "fa-industry", roles: ["dieu_hanh"] }',
     'label: "SX theo đơn", icon: "fa-industry", roles: ["dieu_hanh", "lai_xe"] }'),

    # ── Menu / vỏ ──────────────────────────────────────────────────────
    ("36. bỏ luật bỏ-icon 768–1023px (7 viên tràn ở 820px)", "N", CSS,
     "@media (min-width: 768px) and (max-width: 1023px) {", "@media (min-width: 768px) and (max-width: 700px) {"),
    ("37. bỏ icon ở MỌI cỡ màn (máy tính mất icon)", "N", CSS,
     "@media (min-width: 768px) and (max-width: 1023px) {", "@media (min-width: 768px) {"),
    ("38. SHELL_BUILD lệch BUILD (lá chắn shell cũ báo nhầm)", "L", VCPY,
     _build_hien_tai(), 'SHELL_BUILD = "lech"'),
]


def py_trinh_duyet():
    """Python nào có playwright (bộ U / N chạy Chromium) — không có thì None."""
    for exe in (sys.executable, shutil.which("python3.13"), shutil.which("python3")):
        if exe and subprocess.run([exe, "-c", "import playwright"], capture_output=True).returncode == 0:
            return exe
    return None


def run(loai, py_ui):
    # Xoá __pycache__ + chạy với -B: hai đột biến cùng số byte ghi trong cùng một giây là
    # Python nạp lại .pyc của lần trước — báo sai vì mã CŨ.
    for d, dirs, _f in os.walk(REPO):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)
            dirs.remove("__pycache__")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    exe = sys.executable if loai == "L" else py_ui
    p = subprocess.run([exe, "-B", CHECK[loai]], cwd=REPO, capture_output=True, text=True, env=env, timeout=600)
    if "BỎ QUA" in p.stdout and loai != "L":
        return None, p.stdout  # không có trình duyệt: không kết luận
    return p.returncode, p.stdout


def main():
    py_ui = py_trinh_duyet()
    chon = {a for a in sys.argv[1:] if a.isdigit()}
    ds = [m for m in M if not chon or m[0].split(".")[0] in chon]
    can = sorted({m[1] for m in ds})
    for loai in can:
        if loai != "L" and not py_ui:
            print(f"GỐC {loai}: BỎ QUA — không có Python có playwright")
            continue
        rc0, out0 = run(loai, py_ui)
        print(f"GỐC {loai}:", "ĐẠT" if rc0 == 0 else ("BỎ QUA" if rc0 is None else "ĐỎ (phải sửa trước khi đột biến)"))
        if rc0:
            print(out0[-2000:])
            return 1

    lot, bo_qua = [], []
    for ten, loai, f, old, new in ds:
        if loai != "L" and not py_ui:
            print(f"  ⚠ {ten}: BỎ QUA — cần Chromium ({loai})")
            bo_qua.append(ten)
            continue
        path = os.path.join(REPO, f)
        src = io.open(path, encoding="utf-8").read()
        n = src.count(old)
        if n != 1:
            print(f"  ⚠ {ten}: KHÔNG ÁP ĐƯỢC ({n} khớp) — sửa đột biến, đừng bỏ qua")
            lot.append(ten)
            continue
        io.open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
        try:
            rc1, out1 = run(loai, py_ui)
        finally:
            io.open(path, "w", encoding="utf-8").write(src)
        if rc1 is None:
            print(f"  ⚠ {ten}: BỎ QUA — bộ {loai} không có trình duyệt")
            bo_qua.append(ten)
        elif rc1 != 0:
            do = [l.strip() for l in out1.splitlines() if l.strip().startswith("❌")]
            print(f"  ✅ {ten}  [{loai}] → ĐỎ: {do[0][:84] if do else '(nổ giữa chừng)'}")
        else:
            print(f"  ❌ {ten}  [{loai}] → VẪN XANH (bộ kiểm không canh được)")
            lot.append(ten)

    sau = [run(loai, py_ui)[0] for loai in can if loai == "L" or py_ui]
    print("\nSau khi phục hồi:", "ĐẠT" if all(rc in (0, None) for rc in sau) else "ĐỎ ❌ (file chưa về nguyên)")
    print(f"KẾT: {len(ds) - len(lot) - len(bo_qua)}/{len(ds)} đột biến bị bắt"
          + (f", {len(bo_qua)} BỎ QUA vì không có trình duyệt — CHƯA kết luận phần đó" if bo_qua else ""))
    return 0 if (not lot and all(rc in (0, None) for rc in sau)) else 1


if __name__ == "__main__":
    sys.exit(main())
