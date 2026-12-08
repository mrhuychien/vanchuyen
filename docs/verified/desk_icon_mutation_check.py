#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kiểm ĐỘT BIẾN cho `desk_icon_check.py` — ô "Vận chuyển" trên trang chủ Desk.

Mỗi đột biến là một cách làm mất / làm sai ô mà không ai báo lỗi: bỏ hook (app biến khỏi trang
chủ Desk), logo trỏ file không có (ô hiện chữ cái thay logo), bấm ô ra trang sai, ô hiện cho
người không vào được /vc (bấm vào là "không có quyền"), hook throw làm hỏng trang chủ Desk của
mọi người, vc.py tự tính vai trò riêng rồi lệch với ô, file desktop_icon lệch hook hoặc dùng
field không có (migrate ở lưới Desktop Icons chết). Đột biến nào không làm bộ kiểm đỏ là bộ kiểm
đang canh hớ.

    python3 docs/verified/desk_icon_mutation_check.py
    FRAPPE_SRC=/đường/dẫn/frappe python3 docs/verified/desk_icon_mutation_check.py   # kèm mục 5
"""
import io
import os
import shutil
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CHECK = "docs/verified/desk_icon_check.py"
HOOKS = "vanchuyen/hooks.py"
GUARDS = "vanchuyen/api/guards.py"
VCPY = "vanchuyen/www/vc.py"
ICON = "vanchuyen/desktop_icon/van_chuyen.json"
LOGO = "vanchuyen/public/images/vanchuyen-logo.svg"

M = [
    ("1. bỏ add_to_apps_screen (app biến khỏi trang chủ Desk)", HOOKS,
     "add_to_apps_screen = [", "_khong_dung = ["),
    ("2. logo trỏ file không có (ô hiện chữ cái thay logo)", HOOKS,
     '"logo": "/assets/vanchuyen/images/vanchuyen-logo.svg",',
     '"logo": "/assets/vanchuyen/images/vanchuyen_logo.svg",'),
    ("2b. khai thêm app_logo_url (logo trang đăng nhập cả site đổi sang Frappe)", HOOKS,
     "add_to_apps_screen = [", 'app_logo_url = "/assets/vanchuyen/images/vanchuyen-logo.svg"\nadd_to_apps_screen = ['),
    ("3. bấm ô ra trang sai (/app/vanchuyen thay vì portal /vc)", HOOKS,
     '"route": "/vc",', '"route": "/app/vanchuyen",'),
    ("4. tiêu đề ô không dấu", HOOKS,
     '"title": "Vận chuyển",', '"title": "Van Chuyen",'),
    ("5. ô hiện cho MỌI người dùng", GUARDS,
     'return bool(vai_tro_vc(user)["vao_duoc"])', "return True"),
    ("6. hook throw khi DB lỗi (hỏng trang chủ Desk của mọi người)", GUARDS,
     '\ttry:\n\t\treturn bool(vai_tro_vc(user)["vao_duoc"])\n\texcept Exception:\n\t\treturn False',
     '\treturn bool(vai_tro_vc(user)["vao_duoc"])'),
    ("7. bỏ nhận lái xe qua Driver (Website User mất ô / mất /vc)", GUARDS,
     '"is_lai_xe": LAI_XE_ROLE in roles or bool(drv),', '"is_lai_xe": LAI_XE_ROLE in roles,'),
    ("8. vc.py tự nới luật (quản trị vào /vc) — lệch với ô Desk", VCPY,
     'context.has_role = v["vao_duoc"]', 'context.has_role = v["vao_duoc"] or v["is_admin"]'),
    ("9. ô lưới Desktop Icons trỏ trang khác hook", ICON,
     '"link": "/vc",', '"link": "/desk",'),
    ("10. file desktop_icon dùng field không có (import khi migrate chết)", ICON,
     '"link_type": "External",', '"link_type": "External",\n "route": "/vc",'),
    ("11. nhãn ô lưới lệch tên (autoname field:label)", ICON,
     '"name": "Vận chuyển",', '"name": "Van Chuyen",'),
    ("12. logo nhúng script", LOGO,
     "</svg>", "<script>alert(1)</script>\n</svg>"),
]


def run():
    # Xoá __pycache__ + chạy với -B: hai đột biến cùng số byte ghi trong cùng một giây là
    # Python nạp lại .pyc của lần trước — báo sai vì mã CŨ.
    for d, dirs, _f in os.walk(REPO):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(d, "__pycache__"), ignore_errors=True)
            dirs.remove("__pycache__")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-B", CHECK], cwd=REPO, capture_output=True, text=True, env=env, timeout=300)
    return p.returncode, p.stdout


def main():
    rc0, out0 = run()
    print("GỐC:", "ĐẠT" if rc0 == 0 else "ĐỎ (phải sửa trước khi đột biến)",
          "· có mục 5 (mã Frappe thật)" if os.environ.get("FRAPPE_SRC") else "· không có FRAPPE_SRC: mục 5 bỏ qua")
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
