#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kiểm ĐỘT BIẾN cho `bao_loi_api_check.py` — mọi kiểu hỏng khi gọi máy chủ phải kết thúc và nói ra.

Mỗi đột biến là một cách đưa con bug "không xếp chuyến được" quay lại, hoặc làm câu báo sai: không bắt .fail (nút Lưu khoá chết,
mở màn xoay mãi), coi mọi 403 là hết phiên (mất câu của guard), không lấy mã bảo mật mới, gọi lại thay người khác, gọi lại vô
hạn, đợi máy chủ không trả lời mãi, mất thanh đăng nhập lại, giấu loại lỗi 500, coi 417 của Frappe đời cũ là thành công, màn
Điều hành quay về gọi frappe.call thẳng… Đột biến nào không làm bộ kiểm đỏ là bộ kiểm đang canh hớ.

Mỗi đột biến chạy trên MỘT BẢN CHÉP riêng ở thư mục tạm (không sửa gì trong repo), vài cái cùng lúc cho nhanh.

    python3 docs/verified/bao_loi_api_mutation_check.py [SỐ ...]
"""
import concurrent.futures as cf
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CHECK = "docs/verified/bao_loi_api_check.py"
API = "vanchuyen/public/vanchuyen/lib/api.js"
SHELL = "vanchuyen/public/vanchuyen/shell.js"
DP = "vanchuyen/public/vanchuyen/views/dieu-phoi.js"

M = [
    ("1. không bắt .fail — y con bug cũ: nút Lưu khoá chết, mở màn xoay mãi", API,
     'if (!yc || typeof yc.fail !== "function") return;', "return;"),
    ("2. mọi 403 coi là hết phiên (mất câu của guard)", API,
     "\t\tif (await hetPhien()) {", "\t\tif (true) {"),
    ("3. mọi 403 coi là không có quyền (hết phiên mà không báo đăng nhập lại)", API,
     "\t\tif (await hetPhien()) {", "\t\tif (false) {"),
    ("4. mã bảo mật cũ: không lấy mã mới (mất đơn đã chọn, phải tải lại trang)", API,
     "if (loi.maCu && !daLamMoi && (await lamMoiMa())) goi(true);", "if (false) goi(true);"),
    ("5. lấy mã mới xong gọi lại thay NGƯỜI KHÁC vừa đăng nhập máy này", API,
     "if (!ma || !ctx || user !== ctx.user) return false;", "if (!ma || !ctx) return false;"),
    ("6. gọi lại mãi khi mã mới cũng bị từ chối", API,
     "(await lamMoiMa())) goi(true);", "(await lamMoiMa())) goi(false);"),
    ("7. máy chủ không trả lời: đợi mãi", API,
     "hen = setTimeout(() => hong(", "hen = 0 && setTimeout(() => hong("),
    ("8. giấu loại lỗi 500 (quản trị không biết sửa gì)", API,
     '${r.exc_type ? " " + r.exc_type : ""}', ""),
    ("9. bản gọi cả callback cho 417 → tưởng xuất chuyến được", API,
     "callback: (r) => (r && r.exc_type && r.message === undefined ? hong({ ...r, httpStatus: 417 }) : duoc(r ? r.message : undefined)),",
     "callback: (r) => duoc(r ? r.message : undefined),"),
    ("10. guard chặn không kèm message (nơi đọc e.message ra '[object Object]')", API,
     "const loiServer = () => ({ ...r, message: chuServer(r), httpStatus: status });", "const loiServer = () => ({ ...r, httpStatus: status });"),
    ("11. tải ảnh mất mạng: chỉ báo 'Có lỗi xảy ra'", API,
     "\t} catch (e) {\n\t\tthrow { message: MANG };\n\t}", "\t} catch (e) {\n\t\tthrow {};\n\t}"),
    ("12. tải ảnh không chữa mã bảo mật cũ", API,
     "if (loi.maCu && (await lamMoiMa())) {\n\t\tkq = await gui();", "if (false) {\n\t\tkq = await gui();"),
    ("13. mất thanh 'đăng nhập lại'", SHELL,
     'window.addEventListener("vc:het-phien", () => {', 'window.addEventListener("vc:khong-co", () => {'),
    ("14. bấm thanh đăng nhập lại: quay về trang chủ thay vì đúng màn", SHELL,
     'encodeURIComponent("/vc" + location.hash)', 'encodeURIComponent("/vc")'),
    ("15. đăng xuất khi hết phiên: đứng yên", SHELL,
     'if (yc && typeof yc.fail === "function") yc.fail(ra);', ""),
    ("16. màn Điều hành quay về frappe.call thẳng (treo im lặng)", DP,
     "return call(method, args); // lib/api.js: luôn kết thúc, kể cả hết phiên / máy chủ lỗi / mất mạng",
     "return new Promise((resolve, reject) => { window.frappe.call({ method, args, callback: (r) => resolve(r ? r.message : undefined), error: (e) => reject(e) }); });"),
    ("17. màn Điều hành: 'kiểm tra Console' thay vì lý do", DP,
     '"Không tải được dữ liệu: " + errText(err)', '"Lỗi tải dữ liệu - kiểm tra Console"'),
]


def chay(thu_muc):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-B", CHECK], cwd=thu_muc, capture_output=True, text=True, env=env, timeout=170)
    return p.returncode, p.stdout


def mot(m):
    ten, f, old, new = m
    d = tempfile.mkdtemp(prefix="vc_dotbien_")
    try:
        shutil.copytree(os.path.join(REPO, "vanchuyen"), os.path.join(d, "vanchuyen"), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(REPO, "docs", "verified"), os.path.join(d, "docs", "verified"), ignore=shutil.ignore_patterns("__pycache__"))
        path = os.path.join(d, f)
        src = open(path, encoding="utf-8").read()
        if src.count(old) != 1:
            return ten, None, f"KHÔNG ÁP ĐƯỢC ({src.count(old)} khớp) — sửa đột biến, đừng bỏ qua"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(src.replace(old, new, 1))
        rc, out = chay(d)
        if "BỎ QUA" in out:
            return ten, None, "bộ kiểm bỏ qua (không có trình duyệt)"
        do = [l.strip() for l in out.splitlines() if l.strip().startswith("❌")]
        return ten, rc != 0, do[0][:110] if do else out.strip()[-110:]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    chon = {a for a in sys.argv[1:] if a.isdigit()}
    ds = [m for m in M if not chon or m[0].split(".")[0] in chon]
    rc0, out0 = chay(REPO)
    if rc0 or "BỎ QUA" in out0:
        print("GỐC:", "ĐỎ (phải sửa trước khi đột biến)" if rc0 else "BỎ QUA — không có trình duyệt, KHÔNG kết luận gì")
        return rc0
    print("GỐC: ĐẠT")
    lot = 0
    with cf.ThreadPoolExecutor(min(6, max(2, (os.cpu_count() or 2) - 1))) as ex:
        for ten, bat, ghi in ex.map(mot, ds):
            print(f"  {'✅' if bat else ('⚠' if bat is None else '❌')} {ten}  → {'ĐỎ: ' + ghi if bat else (ghi if bat is None else 'VẪN XANH (bộ kiểm không canh được)')}", flush=True)
            lot += 0 if bat else 1
    print(f"KẾT: {len(ds) - lot}/{len(ds)} đột biến bị bắt")
    return 1 if lot else 0


if __name__ == "__main__":
    sys.exit(main())
