#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kiểm ĐỘT BIẾN cho `nhap_don_lotte_check.py`.

Mỗi đột biến là một cách làm hỏng việc tách file Lotte nhiều đơn mà màn Nhập
đơn vẫn chạy, không báo lỗi gì: mất đơn (gửi nguyên file), gộp hai bản in một
đơn thành gấp đôi số lượng, gửi Gemini nhầm trang, hoặc bỏ mất bước đối chiếu
với chữ trong PDF — để một đơn nhiều trang thiếu dòng lặng lẽ thành hóa đơn.
Đột biến nào không làm bộ kiểm đỏ là bộ kiểm đang canh hớ.

    python3 docs/verified/nhap_don_lotte_mutation_check.py
"""
import io
import os
import shutil
import subprocess
import sys

# .../vanchuyen/docs/verified/<file> → gốc repo là 2 bậc cha.
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CHECK = "docs/verified/nhap_don_lotte_check.py"
JSF = "vanchuyen/public/vanchuyen/views/nhap-don.js"
PY = "vanchuyen/api/nhap_don.py"

M = [
    # ── Tách đơn ───────────────────────────────────────────────────────
    ("1. không tách: file Lotte nhiều đơn gửi nguyên (mất 20/21 đơn)", JSF,
     "\tif (doc && isLotteText(first)) {", "\tif (false) {"),

    ("2. gộp mọi trang cùng số đơn dù KHÔNG liền (hai bản in ⇒ gấp đôi SL)", JSF,
     "\t\tconst cuoi = don[don.length - 1];",
     "\t\tconst cuoi = don.find((d) => d.slip === slip) || don[don.length - 1];"),

    ("3. trang không có số đơn thành đơn riêng (trang nối thành 'đơn' rỗng)", JSF,
     "\t\tif (cuoi && (!slip || slip === cuoi.slip)) {", "\t\tif (cuoi && slip === cuoi.slip) {"),

    ("4. nhận số đơn theo nhãn 'Ord slip no' (pdf.js không trả sát giá trị)", JSF,
     '\t\tconst slip = (t.match(LOTTE_SLIP_RE) || [""])[0];',
     '\t\tconst slip = (t.match(/Ord slip no (\\S+)/) || ["", ""])[1];'),

    ("5. bỏ mẫu số đơn cũ '260915-01006-1-0052'", JSF,
     "const LOTTE_SLIP_RE = /\\b\\d{6}-\\d{5}-(?:\\d{5}|\\d-\\d{4})\\b/;",
     "const LOTTE_SLIP_RE = /\\b\\d{6}-\\d{5}-\\d{5}\\b/;"),

    # ── Gửi đúng trang ─────────────────────────────────────────────────
    ("6. mỗi đơn vẫn gửi NGUYÊN file (Gemini thấy 21 đơn, trả 1)", JSF,
     "\t\t\t} else if (currentReviewFile.pages) {", "\t\t\t} else if (false) {"),

    ("7. PDF con lệch một trang (quên trừ 1)", JSF,
     "pages.map((p) => p - 1)", "pages.map((p) => p)"),

    ("8. file chỉ một đơn cũng cắt PDF con (đổi đường đang chạy)", JSF,
     "pages: motDon ? null : d.pages", "pages: d.pages"),

    # ── Đối chiếu ──────────────────────────────────────────────────────
    ("9. bỏ so số dòng", JSF,
     "\tif (items.length !== kv.rows) lech.push(", "\tif (false) lech.push("),

    ("10. so mã theo TẬP, không đếm trùng (phiếu 2 dòng cùng mã, đọc 1 vẫn 'khớp')", JSF,
     "\t\t\tif (con[b]) con[b] -= 1;", "\t\t\tif (con[b]) con[b] = 0;"),

    ("11. bỏ so tổng SL đặt", JSF,
     "\t\tif (Math.abs(tong - kv.tongSl) > 1e-6) lech.push(", "\t\tif (false) lech.push("),

    ("12. đọc dòng Tot sai cột (lấy Sply amt làm tổng SL)", JSF,
     "Sply amt Tot [\\d,.]+ [\\d,.]+ [\\d,.]+ ([\\d,.]+) [\\d,.]+/",
     "Sply amt Tot ([\\d,.]+) [\\d,.]+ [\\d,.]+ [\\d,.]+ [\\d,.]+/"),

    ("13. cảnh báo không thoát HTML", JSF,
     "${escapeHtml(lech)}. Kiểm lại", "${lech}. Kiểm lại"),

    # ── Tạo loạt ───────────────────────────────────────────────────────
    ("14. modal không đánh dấu lệch cho bước tạo loạt", JSF,
     '\tcontent.dataset.lech = lech ? "1" : "";', '\tcontent.dataset.lech = "";'),

    ("15. tạo loạt KHÔNG dừng ở đơn lệch", JSF,
     '\tif (content && content.dataset.lech === "1") {', "\tif (false) {"),

    # ── Prompt / nguồn ─────────────────────────────────────────────────
    ("16. prompt mất luật Lotte nhiều trang", PY,
     'Các trang cùng "Ord slip no" là MỘT đơn — gộp dòng hàng của TẤT CẢ các trang.',
     "Gộp dòng hàng."),

    ("17. pdf-lib tải sẵn mọi lần mở màn (thêm 500KB cho mọi chuỗi)", JSF,
     "\tif (!window.JSZip) await loadScript(JSZIP_SRC);",
     "\tif (!window.JSZip) await loadScript(JSZIP_SRC);\n\tif (!window.PDFLib) await loadScript(PDFLIB_SRC);"),
]


def run():
    # Xoá __pycache__ + chạy với -B: hai đột biến cùng số byte ghi trong cùng một
    # giây là Python nạp lại .pyc của lần trước — báo sai vì mã CŨ.
    for d, dirs, _f in os.walk(REPO):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)
            dirs.remove("__pycache__")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("LOTTE_PDF", None)          # file thật không thuộc phép đột biến
    p = subprocess.run([sys.executable, "-B", CHECK], cwd=REPO,
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stdout


def main():
    rc0, out0 = run()
    print("GỐC:", "ĐẠT" if rc0 == 0 else "ĐỎ (phải sửa trước khi đột biến)")
    if rc0 != 0:
        print(out0[-2000:])
        return 1

    lot = []
    for ten, f, old, new in M:
        path = os.path.join(REPO, f)
        src = io.open(path, encoding="utf-8").read()
        n = src.count(old)
        if n != 1:
            print(f"  ⚠ {ten}: KHÔNG ÁP ĐƯỢC ({n} khớp) — sửa đột biến, đừng bỏ qua")
            lot.append(ten)
            continue
        io.open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
        try:
            rc1, out1 = run()
        finally:
            io.open(path, "w", encoding="utf-8").write(src)
        if rc1 != 0:
            do = [l.strip() for l in out1.splitlines() if l.strip().startswith("❌")]
            print(f"  ✅ {ten}  → ĐỎ: {do[0][:84] if do else '(nổ giữa chừng)'}")
        else:
            print(f"  ❌ {ten}  → VẪN XANH (bộ kiểm không canh được)")
            lot.append(ten)

    rc2, _ = run()
    print("\nSau khi phục hồi:", "ĐẠT" if rc2 == 0 else "ĐỎ ❌ (file chưa về nguyên)")
    print(f"KẾT: {len(M) - len(lot)}/{len(M)} đột biến bị bắt")
    return 0 if (not lot and rc2 == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
