#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""desk_icon_check — ô "Vận chuyển" trên TRANG CHỦ DESK (Frappe v16).

Trang chủ Desk của Frappe v16 — màn "Apps" (mặc định) lẫn lưới "Desktop Icons" (nếu site chọn
trong Desktop Settings) — CHỈ vẽ app nào khai `add_to_apps_screen` trong hooks.py. vanchuyen
trước đây không khai, nên không có ô. Bộ này canh:

1. hooks.py khai đúng: tên app, tiêu đề "Vận chuyển", route /vc (trang có thật), logo trỏ tới
   file CÓ THẬT trong public/, has_permission trỏ tới hàm có thật, còn app_title (lưới Desktop
   Icons bỏ qua app không có app_title). KHÔNG khai `app_logo_url`: Frappe lấy logo trang đăng
   nhập của cả site từ các hook đó (đúng 2 app khai → dùng cái thứ hai, tức ERPNext) — thêm một
   cái là logo đăng nhập đổi sang logo Frappe.
2. Logo: SVG vuông 50×50 như logo của Frappe, không script / ảnh ngoài, nhẹ.
3. Lưới "Desktop Icons": vanchuyen/desktop_icon/ chỉ chứa JSON (Frappe nạp MỌI file trong thư
   mục đó khi migrate), ô App khớp hook (route, logo, tiêu đề), chỉ dùng field có thật.
4. Ai thấy ô = ai vào được /vc: has_app_permission và vc.py dùng CHUNG guards.vai_tro_vc — chạy
   cả hai trên từng kiểu người dùng, phải khớp nhau VÀ khớp luật (điều hành / điều phối / lái
   xe qua role hoặc Driver; người khác không thấy). Hook KHÔNG được throw: Desk v16 gọi thẳng
   cho mọi người dùng, throw là hỏng trang chủ của tất cả.
5. Có mã nguồn Frappe v16 (biến FRAPPE_SRC = thư mục repo frappe): chạy THẲNG
   frappe/apps.py:get_apps() thật với hooks của vanchuyen — điều hành thấy ô "Vận chuyển" → /vc,
   người không quyền không thấy; logo đăng nhập của site (navbar_settings.get_app_logo thật)
   VẪN là logo ERPNext; field của file desktop_icon khớp DocType Desktop Icon thật; migrate có
   nạp thư mục desktop_icon/ của app. Không có thì BỎ QUA mục 5 (nói rõ).

Chạy KHÔNG cần bench:
    python3 docs/verified/desk_icon_check.py
    FRAPPE_SRC=/đường/dẫn/frappe python3 docs/verified/desk_icon_check.py   # thêm mục 5
"""

import ast
import importlib
import importlib.util
import json
import os
import sys
import types
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asset_gia  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
APP = os.path.join(REPO, "vanchuyen")
HOOKS = os.path.join(APP, "hooks.py")
ICON_DIR = os.path.join(APP, "desktop_icon")
VCPY = os.path.join(APP, "www", "vc.py")

# Field của DocType "Desktop Icon" (Frappe v16) + trường meta của mọi document.
DESKTOP_ICON_FIELDS = {"app", "bg_color", "hidden", "icon", "icon_image", "icon_type", "idx", "label", "link",
                       "link_to", "link_type", "logo_url", "parent_icon", "restrict_removal", "roles", "sidebar",
                       "standard"}
META = {"name", "owner", "creation", "modified", "modified_by", "docstatus", "doctype"}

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


def doc_hooks():
    ns = {}
    exec(compile(open(HOOKS, encoding="utf-8").read(), HOOKS, "exec"), ns)  # hooks.py không import gì
    return ns


# ── frappe giả cho mục 4 / 5 ──────────────────────────────────────────────────
class _D(dict):
    __getattr__ = dict.get


class Redirect(Exception):
    pass


class PermErr(Exception):
    pass


STATE = {"roles": {}, "drivers": {}, "si_write": set(), "loi_driver": False, "hooks": {}, "apps": []}


def nap_frappe_gia():
    for m in [k for k in sys.modules if k == "frappe" or k.startswith("frappe.") or k.startswith("vanchuyen")]:
        del sys.modules[m]
    fr = types.ModuleType("frappe")
    fr.__path__ = []  # là "package" để `from frappe.x import y` tìm trong sys.modules
    fr.Redirect, fr.PermissionError = Redirect, PermErr
    fr._ = lambda s, *a, **k: s

    def _throw(msg, exc=None):
        raise (exc or Exception)(msg)

    fr.throw = _throw
    fr.whitelist = lambda *a, **k: (lambda f: f)
    fr.session = types.SimpleNamespace(user="Guest")
    fr.get_roles = lambda user=None: list(STATE["roles"].get(user or fr.session.user, []))

    class DB:
        def get_value(self, dt, filters, fields=None, as_dict=False):
            if dt == "Driver":
                if STATE["loi_driver"]:
                    raise Exception("(1054, \"Unknown column 'custom_user' in 'where clause'\")")
                if "custom_user" in filters:
                    d = STATE["drivers"].get(filters["custom_user"])
                    if not d or ("custom_is_to_truong" in filters and not d.get("custom_is_to_truong")):
                        return None
                    return _D(d) if as_dict else d.get("name")
                return None
            if dt == "User":
                return 1
            return None

    fr.db = DB()
    fr.has_permission = lambda dt, ptype="read", user=None, **k: bool(
        dt == "Sales Invoice" and ptype == "write" and (user or fr.session.user) in STATE["si_write"])
    fr.form_dict = _D()
    fr.local = types.SimpleNamespace(flags=types.SimpleNamespace(redirect_location=None), login_manager=None)
    fr.sessions = types.SimpleNamespace(get_csrf_token=lambda: "csrf")
    fr.get_installed_apps = lambda *a, **k: list(STATE["apps"])
    fr.get_hooks = lambda hook=None, default=None, app_name=None: list(STATE["hooks"].get(app_name, {}).get(hook, []))

    def get_attr(path):
        mod, _sep, fn = path.rpartition(".")
        return getattr(importlib.import_module(mod), fn)

    fr.get_attr = get_attr
    fr.LOI = []
    fr.log_error = lambda *a, **k: fr.LOI.append(a)
    u = types.ModuleType("frappe.utils")
    u.__path__ = []
    u.now = lambda: "2026-12-08 09:00:00"
    u.get_fullname = lambda user: user
    fr.utils = u
    sys.modules["frappe"], sys.modules["frappe.utils"] = fr, u
    asset_gia.website(fr)  # www/vc.py nạp vanchuyen/asset_renderer.py
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    return fr


def nap_vc():
    spec = importlib.util.spec_from_file_location("vc_www_check", VCPY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# Kiểu người dùng: (user, roles, Driver, có quyền ghi Sales Invoice, phải thấy ô / vào được /vc)
NGUOI = [
    ("Administrator", ["Administrator", "System Manager"], None, True, True),
    ("dh@x", ["Accounts User"], None, True, True),                       # điều hành
    ("dp@x", ["Điều Phối Vận Chuyển"], None, False, True),               # điều phối (role)
    ("lx@x", ["Lái Xe"], None, False, True),                             # lái xe (role)
    ("web@x", [], {"name": "DRV-1", "custom_is_to_truong": 0}, False, True),  # lái xe qua Driver
    ("tt@x", [], {"name": "DRV-2", "custom_is_to_truong": 1}, False, True),   # tổ trưởng qua Driver
    ("sales@x", ["Sales User"], None, False, False),                     # không liên quan
    ("sm@x", ["System Manager"], None, False, False),                    # quản trị không quyền SI
]


def dat_nguoi():
    STATE["roles"] = {u: r for u, r, _d, _w, _k in NGUOI}
    STATE["drivers"] = {u: d for u, _r, d, _w, _k in NGUOI if d}
    STATE["si_write"] = {u for u, _r, _d, w, _k in NGUOI if w}


def main():
    print("=" * 78)
    print("desk_icon_check — ô \"Vận chuyển\" trên trang chủ Desk (Frappe v16)")
    print("=" * 78)

    # ── 1. hooks.py ─────────────────────────────────────────────────────
    muc("1. hooks.py khai add_to_apps_screen đúng")
    ns = doc_hooks()
    ds = ns.get("add_to_apps_screen") or []
    check("có add_to_apps_screen, đúng MỘT mục (thiếu là app không có ô trên trang chủ Desk)", len(ds) == 1, str(ds)[:120])
    e = ds[0] if ds else {}
    check("name = app_name = 'vanchuyen'", e.get("name") == ns.get("app_name") == "vanchuyen", str(e.get("name")))
    check("tiêu đề ô: 'Vận chuyển'", e.get("title") == "Vận chuyển", str(e.get("title")))
    check("bấm ô mở portal /vc (trang có thật: www/vc.py + vc.html)",
          e.get("route") == "/vc" and os.path.isfile(VCPY) and os.path.isfile(os.path.join(APP, "www", "vc.html")),
          str(e.get("route")))
    logo = e.get("logo") or ""
    goc = "/assets/vanchuyen/"
    file_logo = os.path.join(APP, "public", logo[len(goc):]) if logo.startswith(goc) else ""
    check("logo trỏ tới file CÓ THẬT trong public/ (/assets/vanchuyen/…)",
          bool(file_logo) and os.path.isfile(file_logo), logo)
    check("KHÔNG khai hook app_logo_url (đổi logo trang đăng nhập của cả site)", "app_logo_url" not in ns,
          str(ns.get("app_logo_url")))
    hp = e.get("has_permission") or ""
    mod, _sep, fn = hp.rpartition(".")
    f_mod = os.path.join(REPO, *mod.split(".")) + ".py"
    co_ham = os.path.isfile(f_mod) and any(
        isinstance(n, ast.FunctionDef) and n.name == fn and not n.args.args
        for n in ast.parse(open(f_mod, encoding="utf-8").read()).body)
    check("has_permission trỏ tới hàm có thật, gọi không tham số", co_ham, hp)
    check("còn app_title (lưới Desktop Icons bỏ qua app không có app_title)", bool(ns.get("app_title")))

    # ── 2. Logo ─────────────────────────────────────────────────────────
    muc("2. Logo SVG: vuông 50×50 như logo Frappe, không script / ảnh ngoài, nhẹ")
    try:
        goc_svg = ET.parse(file_logo).getroot()
    except Exception as ex:  # noqa: BLE001
        goc_svg = None
        check("logo là SVG hợp lệ", False, str(ex)[:80])
    if goc_svg is not None:
        the = [el.tag.split("}")[-1] for el in goc_svg.iter()]
        thuoc_tinh = [v for el in goc_svg.iter() for k, v in el.attrib.items() if k != "xmlns"]
        check("thẻ gốc <svg>, viewBox 0 0 50 50 (cùng khung logo Frappe)",
              the[0] == "svg" and goc_svg.get("viewBox") == "0 0 50 50", str(goc_svg.get("viewBox")))
        check("không script / ảnh ngoài / foreignObject, không link http hay javascript:",
              not {"script", "image", "foreignObject"} & set(the)
              and not any(("http" in v and "w3.org" not in v) or "javascript:" in v for v in thuoc_tinh))
        check("file nhẹ (< 4 KB)", os.path.getsize(file_logo) < 4096, f"{os.path.getsize(file_logo)} byte")

    # ── 3. desktop_icon/ ────────────────────────────────────────────────
    muc("3. Lưới \"Desktop Icons\": vanchuyen/desktop_icon/ khớp hook")
    files = sorted(os.listdir(ICON_DIR)) if os.path.isdir(ICON_DIR) else []
    check("thư mục chỉ chứa .json (Frappe nạp MỌI file trong đó khi migrate)",
          bool(files) and all(f.endswith(".json") for f in files), str(files))
    icons = []
    for f in files:
        try:
            icons.append(json.load(open(os.path.join(ICON_DIR, f), encoding="utf-8")))
        except Exception as ex:  # noqa: BLE001
            check(f"{f} là JSON hợp lệ", False, str(ex)[:80])
    app_icons = [i for i in icons if i.get("icon_type") == "App" and i.get("app") == "vanchuyen"]
    check("đúng một ô App của vanchuyen", len(app_icons) == 1, str(len(app_icons)))
    ic = app_icons[0] if app_icons else {}
    check("ô App: link = route hook (/vc), kiểu External, logo = logo hook",
          ic.get("doctype") == "Desktop Icon" and ic.get("link") == e.get("route") and ic.get("link_type") == "External"
          and ic.get("logo_url") == logo, str({k: ic.get(k) for k in ("link", "link_type", "logo_url")}))
    check("nhãn ô = tiêu đề hook, tên = nhãn (autoname field:label), chuẩn, không ẩn",
          ic.get("label") == e.get("title") and ic.get("name") == ic.get("label") and ic.get("standard") == 1
          and ic.get("hidden") == 0, str(ic.get("label")))
    la = set(ic) - DESKTOP_ICON_FIELDS - META
    check("chỉ dùng field có trong DocType Desktop Icon", not la, str(la))

    # ── 4. Ai thấy ô = ai vào được /vc ──────────────────────────────────
    muc("4. Ai thấy ô = ai vào được /vc (cùng guards.vai_tro_vc), hook không bao giờ throw")
    fr = nap_frappe_gia()
    dat_nguoi()
    guards = importlib.import_module("vanchuyen.api.guards")
    vc = nap_vc()
    lech, sai = [], []
    for u, _r, _d, _w, ky_vong in NGUOI:
        fr.session.user = u
        ctx = types.SimpleNamespace()
        vc.get_context(ctx)
        o = guards.has_app_permission()
        if o != ctx.has_role:
            lech.append(f"{u}: ô={o}, /vc={ctx.has_role}")
        if o is not ky_vong:
            sai.append(f"{u}: ô={o}, phải {ky_vong}")
    check("8 kiểu người dùng: thấy ô ⇔ vào được /vc", not lech, "; ".join(lech))
    check("điều hành / điều phối / lái xe (role hoặc Driver) / Administrator THẤY; người khác KHÔNG",
          not sai, "; ".join(sai))
    fr.session.user = "tt@x"
    ctx = types.SimpleNamespace()
    vc.get_context(ctx)
    c = ctx.vc_context
    check("vc.py vẫn đưa đủ cờ cho SPA (tổ trưởng qua Driver: điều phối + lái xe + driver_name)",
          c["is_dieu_phoi"] and c["is_lai_xe"] and c["driver_name"] == "DRV-2" and not c["is_dieu_hanh"]
          and c["shellBuild"] and c["user"] == "tt@x", str({k: c[k] for k in ("is_dieu_phoi", "is_lai_xe", "driver_name")}))
    fr.session.user = "Administrator"
    ctx = types.SimpleNamespace()
    vc.get_context(ctx)
    check("Administrator: is_admin + is_dieu_hanh", ctx.vc_context["is_admin"] and ctx.vc_context["is_dieu_hanh"])
    fr.session.user = "Guest"
    try:
        guest_o = guards.has_app_permission()
    except Exception as ex:  # noqa: BLE001
        guest_o = f"throw {ex}"
    try:
        vc.get_context(types.SimpleNamespace())
        chuyen = None
    except Redirect:
        chuyen = fr.local.flags.redirect_location
    check("Guest: không có ô, không throw; /vc chuyển về đăng nhập",
          guest_o is False and chuyen == "/login?redirect-to=/vc", f"{guest_o} · {chuyen}")
    STATE["loi_driver"] = True
    fr.session.user = "dh@x"
    try:
        loi_o = guards.has_app_permission()
    except Exception as ex:  # noqa: BLE001
        loi_o = f"throw: {str(ex)[:60]}"
    STATE["loi_driver"] = False
    check("DB lỗi (site chưa migrate Driver.custom_user): hook trả False, KHÔNG throw làm hỏng trang chủ Desk",
          loi_o is False, str(loi_o))

    # ── 5. Mã Frappe v16 thật ───────────────────────────────────────────
    src = os.environ.get("FRAPPE_SRC", "")
    muc("5. Chạy thẳng frappe/apps.py:get_apps() thật (FRAPPE_SRC)")
    if not (src and os.path.isfile(os.path.join(src, "frappe", "apps.py"))):
        print("  ⚠ BỎ QUA — không có mã nguồn Frappe (đặt FRAPPE_SRC=/đường/dẫn/repo/frappe để chạy mục này)")
    else:
        fr = nap_frappe_gia()
        dat_nguoi()
        STATE["apps"] = ["frappe", "erpnext", "vanchuyen"]
        STATE["hooks"] = {
            "vanchuyen": {k: (v if isinstance(v, list) else [v]) for k, v in doc_hooks().items()
                          if k in ("add_to_apps_screen", "app_title", "app_logo_url")},
            "erpnext": {"add_to_apps_screen": [{"name": "erpnext", "title": "ERPNext", "route": "/desk/erpnext",
                                                "logo": "/assets/erpnext/images/erpnext-logo.svg"}],
                        "app_logo_url": ["/assets/erpnext/images/erpnext-logo.svg"]},
            "frappe": {"app_logo_url": ["/assets/frappe/images/frappe-framework-logo.svg"]},
        }
        # get_hooks không app_name = hook của MỌI app, theo thứ tự cài (frappe → erpnext → vanchuyen).
        fr.get_hooks = lambda hook=None, default=None, app_name=None: (
            list(STATE["hooks"].get(app_name, {}).get(hook, [])) if app_name
            else [x for a in STATE["apps"] for x in STATE["hooks"].get(a, {}).get(hook, [])])
        for ten in ("frappe.core", "frappe.core.doctype", "frappe.core.doctype.installed_applications"):
            m = types.ModuleType(ten)
            m.__path__ = []
            sys.modules[ten] = m
        ia = types.ModuleType("frappe.core.doctype.installed_applications.installed_applications")
        ia.get_apps_with_incomplete_dependencies = lambda app: []
        ia.get_setup_wizard_completed_apps = lambda: ["frappe", "erpnext"]
        ia.get_setup_wizard_not_required_apps = lambda: ["vanchuyen"]
        sys.modules[ia.__name__] = ia
        cache = types.ModuleType("frappe.utils.caching")
        cache.request_cache = lambda f: f
        sys.modules["frappe.utils.caching"] = cache
        spec = importlib.util.spec_from_file_location("frappe_apps_that", os.path.join(src, "frappe", "apps.py"))
        apps = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(apps)
        kq = {}
        for u in ("dh@x", "dp@x", "sales@x", "sm@x"):
            fr.session.user = u
            kq[u] = {a["name"]: a for a in apps.get_apps()}
        o = kq["dh@x"].get("vanchuyen") or {}
        check("get_apps() thật: điều hành THẤY ô 'Vận chuyển' → /vc, có logo",
              o.get("title") == "Vận chuyển" and o.get("route") == "/vc" and o.get("logo") == logo, str(o))
        check("get_apps() thật: điều phối thấy; người không quyền / quản trị không quyền SI KHÔNG thấy (ERPNext vẫn thấy)",
              "vanchuyen" in kq["dp@x"] and "vanchuyen" not in kq["sales@x"] and "vanchuyen" not in kq["sm@x"]
              and "erpnext" in kq["sales@x"], str({u: sorted(v) for u, v in kq.items()}))
        check("get_apps() thật: không ghi Error Log (hook không throw)", not fr.LOI, str(fr.LOI)[:80])
        fr.get_website_settings = lambda key: None  # site chưa đặt logo riêng
        fr.get_cached_value = lambda *a, **k: None
        for ten in ("frappe.core.doctype.navbar_settings",):
            m = types.ModuleType(ten)
            m.__path__ = []
            sys.modules[ten] = m
        p_nb = os.path.join(src, "frappe", "core", "doctype", "navbar_settings", "navbar_settings.py")
        if os.path.isfile(p_nb):
            nb_src = open(p_nb, encoding="utf-8").read()
            khoi = nb_src[nb_src.index("def get_app_logo"):]
            khoi = khoi[: khoi.index("\n\n\n") if "\n\n\n" in khoi else len(khoi)]
            ns_nb = {"frappe": fr}
            exec(khoi, ns_nb)  # chỉ hàm get_app_logo thật, không kéo theo DocType
            logo_site = ns_nb["get_app_logo"]()
            check("logo trang đăng nhập của site (get_app_logo thật) VẪN là logo ERPNext",
                  logo_site == "/assets/erpnext/images/erpnext-logo.svg", str(logo_site))
        else:
            print("  ⚠ BỎ QUA so logo đăng nhập — không thấy navbar_settings.py trong FRAPPE_SRC")
        dt = json.load(open(os.path.join(src, "frappe", "desk", "doctype", "desktop_icon", "desktop_icon.json"),
                            encoding="utf-8"))
        truong = {f["fieldname"]: f for f in dt["fields"] if f.get("fieldname")}
        la = set(ic) - set(truong) - META
        check("file desktop_icon chỉ dùng field có trong DocType Desktop Icon THẬT; App / External là lựa chọn hợp lệ",
              not la and "App" in truong["icon_type"]["options"].split("\n")
              and "External" in truong["link_type"]["options"].split("\n") and dt.get("autoname") == "field:label",
              str(la))
        sync = open(os.path.join(src, "frappe", "model", "sync.py"), encoding="utf-8").read()
        mu = open(os.path.join(src, "frappe", "modules", "utils.py"), encoding="utf-8").read()
        check("migrate có nạp <app>/desktop_icon/ (sync_for → import_desktop_icon_fixtures, app_path/desktop_icon)",
              "import_desktop_icon_fixtures(app_name" in sync and "os.path.join(app_path, folder_name)" in mu)

    print("=" * 78)
    if ok_all:
        print("KẾT QUẢ: ĐẠT — vanchuyen có ô \"Vận chuyển\" trên trang chủ Desk (Apps + lưới Desktop Icons), "
              "đúng người thấy, bấm vào mở /vc.")
        return 0
    print("KẾT QUẢ: CÓ MỤC KHÔNG ĐẠT ❌")
    return 1


if __name__ == "__main__":
    sys.exit(main())
