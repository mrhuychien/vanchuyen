#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""may_cu_check — /vc trên iPhone cũ, phần không cần trình duyệt (phần mở trang thật ở may_cu_ui_check.mjs).

Portal không còn import map: iPhone dưới iOS 16.4 không hiểu, nên cập nhật xong máy đó vẫn chạy tệp cũ trong bộ nhớ đệm.

1. CSS và JS không dùng thứ iOS 13.4 – 15 chưa hiểu mà thiếu là hỏng: `inset` (14.5) thì hộp thoại văng khỏi màn; một bộ chọn
   lạ trong danh sách thì trình duyệt bỏ cả luật; `gap` của khung flex (14.5) thì các ô dính liền nhau. Soát cả CSS nằm trong
   các màn (const …CSS… của JS) lẫn khung viết thẳng `style="display:flex;gap:…"`.
2. Phiên bản nằm trong đường dẫn: import nào cũng tương đối và trỏ tới tệp có thật, không import nào mang ?v= (sinh ra bản thứ
   hai của cùng một module), trang chỉ nạp tệp qua asset_base; mỗi màn khai trong shell.js có đúng một tệp.
3. vanchuyen/asset_renderer.py: nội dung, kiểu tệp, thời hạn giữ, 304, 404; phiên bản đổi khi và chỉ khi nội dung đổi; danh sách
   hook trong Redis còn của bản trước thì tự bỏ.
4. get_context thật của www/vc.py đưa đúng asset_base.

Chạy KHÔNG cần bench:
    python3 docs/verified/may_cu_check.py
"""

import os
import re
import shutil
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_gia  # noqa: E402
import desk_icon_check as D  # noqa: E402

PUB = os.path.join(D.APP, "public", "vanchuyen")
HTML = os.path.join(D.APP, "www", "vc.html")
check, muc = D.check, D.muc


def doc(tep):
    with open(tep, encoding="utf-8") as f:
        return f.read()


def ds_tep(*duoi):
    return sorted(os.path.join(d, t) for d, _con, ten in os.walk(PUB) for t in ten if t.endswith(duoi))


def ten(tep):
    return os.path.relpath(tep, PUB)


def bo_ghi_chu(s, js=False):
    """Bỏ lời ghi. JS: `//` ngay sau dấu hai chấm là địa chỉ web, không phải lời ghi."""
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"(?<![:\"'`])//[^\n]*", "", s) if js else s


def luat_css(css):
    """[(các @… bao ngoài, bộ chọn, {thuộc tính: giá trị cuối}, [(thuộc tính, giá trị)])]"""
    ra, ngan = [], []
    for m in re.finditer(r"([^{}]*)([{}])", bo_ghi_chu(css)):
        if m[2] == "{":
            ngan.append(m[1].split(";")[-1].strip())
            continue
        bo_chon = ngan.pop()
        khai = [(k, v.strip()) for k, v in re.findall(r"([\w-]+)\s*:((?:[^;()]|\([^()]*(?:\([^()]*\)[^()]*)*\))+)", m[1])]
        if khai:
            ra.append((list(ngan), " ".join(bo_chon.split()), dict(khai), khai))
    return ra


def tach(bo_chon):
    """Danh sách bộ chọn, cắt ở dấu phẩy ngoài ngoặc."""
    return [x.strip() for x in re.split(r",(?![^(]*\))", bo_chon)]


def bao_loi(nhan, ds, them=True):
    """Đạt khi `ds` rỗng (và `them` đúng); không thì in vài mục đầu."""
    check(nhan, not ds and them, "" if not ds else f"{len(ds)} chỗ: " + " · ".join(map(str, ds[:6])))


def muc_1():
    muc("1. CSS, JS: không dùng thứ iPhone cũ chưa hiểu")
    css, js = ds_tep(".css"), ds_tep(".js")
    check("có đủ tệp để soát", len(css) == 1 and len(js) >= 25, f"{len(css)} CSS, {len(js)} JS")
    inset = r"(?<![\w-])inset(?:-(?:inline|block)(?:-(?:start|end))?)?\s*:|\.style\.inset"
    bao_loi("không nơi nào dùng inset: viết top / right / bottom / left",
            [f"{os.path.basename(t)}: {m[0]}" for t in css + js + [HTML] for m in re.finditer(inset, bo_ghi_chu(doc(t), t.endswith(".js")))])
    check("… phép này nhận ra inset thật, bỏ qua env(safe-area-inset-…), box-shadow: inset", re.search(inset, ".a{inset:0}") is not None
          and not re.search(inset, "padding: env(safe-area-inset-bottom, 0px); box-shadow: inset 0 1px #fff"))

    # Nhiều màn mang theo CSS của riêng nó trong một chuỗi (PRINT_CSS là của phiếu in, mở ở cửa sổ khác trên máy tính)
    nguon = {ten(t): doc(t) for t in css}
    nguon.update({ten(t): m[1] for t in js for m in re.finditer(r"const CSS(?:_TEXT)? = `(.*?)`;", doc(t), re.S)})
    luat = [(t, *x) for t, s in nguon.items() for x in luat_css(s)]
    check("đọc được các luật CSS, cả phần nằm trong 6 màn", len(luat) > 700 and len(nguon) == 7, f"{len(luat)} luật, {sorted(nguon)}")
    bao_loi("không bộ chọn nào dùng :is() / :where() (iOS dưới 14 bỏ cả luật)", [f"{t}: {b}" for t, _bao, b, _d, _k in luat if re.search(r":(?:is|where)\(", b)])
    rieng = r":(?:has\(|focus-visible|fullscreen|modal)"
    bao_loi(":has(), :focus-visible đứng ở luật riêng, không kéo bộ chọn thường mất theo",
            [f"{t}: {b}" for t, _bao, b, _d, _k in luat if len({bool(re.search(rieng, x)) for x in tach(b)}) > 1])
    don_vi = r"\d(?:[dsl]v[hw]|cq(?:w|h|i|b|min|max))\b"
    bao_loi("dvh, cqi …: ngay trước đó có dòng cùng thuộc tính viết bằng đơn vị cũ",
            [f"{t}: {b} {{ {k}: {v} }}" for t, _bao, b, _d, khai in luat for i, (k, v) in enumerate(khai)
             if re.search(don_vi, v) and not any(k2 == k and not re.search(don_vi, v2) for k2, v2 in khai[:i])])

    def px(gia_tri):
        return max([float(so) * (16 if don_vi == "rem" else 1) for so, don_vi in re.findall(r"([\d.]+)(px|rem)", gia_tri)] or [0])

    def thay_the(dieu_kien):
        """{bộ chọn: khai báo} nằm trong @supports not (dieu_kien)."""
        return {x: d for _t, bao, b, d, _k in luat if f"@supports not ({dieu_kien})" in bao for x in tach(b)}

    # Khung chỉ chứa đúng một câu chữ: gap của nó không bao giờ dùng tới
    mot_o = {f".rvhg-{x}" for x in "data-counter time-range-label filter-chip btn detail-section-title detail-link sel-btn toast".split()}
    ngoai = [x for x in luat if not any("@supports not" in b for b in x[1])]
    flex = {x for _t, _bao, b, d, _k in ngoai if re.fullmatch(r"(?:inline-)?flex", d.get("display", "")) for x in tach(b)}
    luoi = {x for _t, _bao, b, d, _k in ngoai if d.get("display", "").endswith("grid") for x in tach(b)} - flex
    thay = thay_the("margin-inline: 0")
    # ".qd-form-group > label" cũng thay được bằng ".qd-form-group > label > i": so sau khi bỏ dấu >
    goc = [y.replace(" > ", " ") for y in thay]
    bao_loi(f"khung flex nào có gap từ 4px cũng có lề thay thế trong @supports not (margin-inline: 0) — {len(thay)} bộ chọn",
            [f"{t}: {x} (gap {d['gap']})" for t, _bao, b, d, _k in ngoai if px(d.get("gap", "0")) >= 4 for x in tach(b)
             if not {x, x.split()[-1]} & (luoi | mot_o)
             and not any(y.startswith((f"{z} ", f"{z}[")) for y in goc for z in {x.replace(" > ", " "), x.split()[-1]})], len(thay) > 140)
    bao_loi("ô dùng aspect-ratio (15.0) tự có min-height; không nơi nào dùng overflow-wrap: anywhere (15.4)",
            [f"{t}: {b}" for t, _bao, b, d, _k in ngoai if ("aspect-ratio" in d and "min-height" not in d) or "anywhere" in d.get("overflow-wrap", "")])

    # Khung viết thẳng trong JS: phải có một luật [style*="…"] khớp với CHỮ của style đó và đặt đúng khe đó
    def khop(bo_chon, style):
        phan = next((x for x in bo_chon.split(" > ") if "[style" in x), "")
        co = re.findall(r'\[style\*="([^"]+)"\]', re.sub(r":not\([^)]*\)", "", phan))
        khong = re.findall(r':not\(\[style\*="([^"]+)"\]\)', phan)
        return bool(co) and all(c in style for c in co) and not any(c in style for c in khong)

    khung = [(t, m[1]) for t in js for m in re.finditer(r'style="([^"]*(?:inline-)?flex[^"]*)"', doc(t)) if re.search(r"(?:^|;)\s*gap:", m[1])]
    thieu = []
    for t, style in khung:
        g = px(re.search(r"(?:^|;)\s*gap:([^;]+)", style)[1])
        chieu = {"margin-top"} if "column" in style else {"margin-right", "margin-bottom"} if "flex-wrap:wrap" in style else {"margin-left"}
        dat = [d for y, d in thay.items() if khop(y, style)]
        if g >= 4 and not any(all(px(d.get(k, "0")) == g for k in chieu) for d in dat):
            thieu.append(f"{ten(t)}: {style}")
    bao_loi(f"{len(khung)} khung flex viết thẳng trong JS đều có lề thay thế đúng bằng khe của nó", thieu, len(khung) == 4)

    cam = {  # cú pháp thì cả tệp không chạy, hàm thì hỏng giữa chừng
        "??= ||= &&= (14.0)": r"\?\?=|\|\|=|&&=",
        "await ngoài hàm (15.0)": r"(?m)^(?:(?:export )?(?:const|let|var) [^=\n]+= *)?await\b",
        "thuộc tính lớp (14.5), thành phần riêng của lớp, khối static (15.0, 16.4)": r"\bthis\.#\w|\bstatic\s*\{|\bstatic\s+\w+\s*[=;]",
        "nhìn lùi trong biểu thức chính quy (16.4)": r"\(\?<[=!]",
        ".at(), .findLast() (15.4), .toSorted() … (16.0)": r"\.(?:at|findLast|findLastIndex|toSorted|toReversed|toSpliced)\(",
        "Object.hasOwn, structuredClone, randomUUID (15.4), AbortSignal.timeout (16.0)": r"\bObject\.hasOwn\(|\bstructuredClone\(|\brandomUUID\(|\bAbortSignal\.(?:timeout|any)\(",
        "arrayBuffer() / text() thẳng trên tệp, replaceChildren (14.0)": r"\b(?:tep|file|blob|f)\.(?:arrayBuffer|text|stream)\(|\.replaceChildren\(",
    }
    for nhan, mau in cam.items():
        bao_loi(f"JS không dùng {nhan}", [f"{ten(t)}: {m[0]}" for t in ds_tep(".js") for m in re.finditer(mau, bo_ghi_chu(doc(t), True))])


def muc_2():
    muc("2. Phiên bản nằm trong đường dẫn, không cần import map")
    tinh_re = r"""(?m)^[ \t]*(?:import|export)\b[^'"`;()]*?\bfrom\s*['"]([^'"]+)['"]|^[ \t]*import\s*['"]([^'"]+)['"]"""

    def toi(t, x):
        return os.path.normpath(os.path.join(os.path.dirname(t), x))

    js = ds_tep(".js")
    tinh = [(t, m[1] or m[2]) for t in js for m in re.finditer(tinh_re, bo_ghi_chu(doc(t), True))]
    bao_loi(f"cả {len(tinh)} câu import tĩnh đều tương đối và trỏ tới tệp có thật",
            [f"{ten(t)}: {x}" for t, x in tinh if not (x.startswith(("./", "../")) and os.path.isfile(toi(t, x)))], len(tinh) > 60)
    dong = [(t, m[1]) for t in js for m in re.finditer(r"""\bimport\(\s*(.*?)\)""", bo_ghi_chu(doc(t), True))]
    shell = doc(f"{PUB}/shell.js")
    la = [f"{ten(t)}: import({x})" for t, x in dong if x != "m.route.module"
          and not (re.fullmatch(r"""['"]\.\.?/[^'"]+['"]""", x) and os.path.isfile(toi(t, x[1:-1])))]
    bao_loi(f"{len(dong)} câu import() cũng vậy", la, len(dong) == 2)
    # quy-dau.js là nửa trên của màn Trả cước: tra-cuoc.js nạp, không khai trong shell.js
    man, tren_dia = set(re.findall(r'module: "\./views/([\w-]+\.js)"', shell)) | {"quy-dau.js"}, set(os.listdir(f"{PUB}/views"))
    check("mỗi màn khai trong shell.js có đúng một tệp, không tệp mồ côi", man == tren_dia and len(man) == 14, "" if man == tren_dia else f"{sorted(man ^ tren_dia)}")
    bao_loi("màn và shell.js không bị import tĩnh từ đâu cả", [f"{ten(t)} → {x}" for t, x in tinh if toi(t, x).startswith((f"{PUB}/views/", f"{PUB}/shell.js"))])
    bao_loi("JS không gắn ?v=, không ghi đường dẫn tuyệt đối của app: gắn là một module chạy thành hai bản",
            [ten(t) for t in js if re.search(r"""\?v=|['"`]/assets/vanchuyen/vanchuyen/""", bo_ghi_chu(doc(t), True))])
    s = re.sub(r"\{#.*?#\}|<!--.*?-->", "", doc(HTML), flags=re.S)
    dau = '{%- set base = asset_base or "/assets/vanchuyen/vanchuyen" -%}'
    check("vc.html: không import map, nạp shell.css và shell.js qua asset_base", "importmap" not in s and "?v=" not in s and dau in s
          and s.count("{{ base }}/") == 2 and all(f'"{{{{ base }}}}/{x}"' in s for x in ("shell.css", "shell.js")) and "/assets/vanchuyen/vanchuyen" not in s.replace(dau, ""))


def muc_3(AR, fr):
    muc("3. vanchuyen/asset_renderer.py")
    tra, than = asset_gia.tra, asset_gia.than
    check("khai ở hooks.py, đúng lớp này", asset_gia.hook("page_renderer") == [AR.HOOK] and AR.HOOK == f"vanchuyen.asset_renderer.{AR.VcAssetRenderer.__name__}")
    check("chỉ nhận /vc-assets/…, không đụng trang nào khác",
          all(tra(x) is None for x in ("/vc", "/vc-asset", "/bc-assets/1/shell.js", "/app/vc-assets/1/shell.js", "/login")))
    base = AR.asset_base()
    check("asset_base = /vc-assets/<12 ký tự băm>", re.fullmatch(r"/vc-assets/[0-9a-f]{12}", base) is not None and base.endswith(AR.asset_version()), base)
    sai, tat_ca = [], ds_tep(".js", ".css")
    for t in tat_ca:
        r = tra(f"{base}/{ten(t)}")
        with open(t, "rb") as f:
            kieu = ("text/css" if t.endswith(".css") else "application/javascript") + "; charset=utf-8"
            if not (r.status_code == 200 and than(r) == f.read() and r.headers["Content-Type"] == kieu and r.headers.get("ETag")
                    and r.headers["Cache-Control"] == "public, max-age=31536000, immutable" and r.headers.get("X-Content-Type-Options") == "nosniff"):
                sai.append((ten(t), r.status_code, dict(r.headers)))
    bao_loi(f"cả {len(tat_ca)} tệp .js, .css: đúng nội dung, đúng kiểu, được giữ một năm", sai, len(tat_ca) > 25)

    goc_root, tam = AR.ROOT, tempfile.mkdtemp(prefix="vanchuyen-maycu-")
    try:
        AR.ROOT = os.path.join(tam, "vanchuyen")
        os.makedirs(os.path.join(AR.ROOT, "lib"))

        def ghi(rel, chu):
            with open(os.path.join(AR.ROOT, rel), "w", encoding="utf-8") as f:
                f.write(chu)

        ghi("shell.js", "mot")
        ghi("lib/api.js", "hai")
        ghi("ghi-chu.md", "x")
        v1 = AR.asset_version()
        os.utime(os.path.join(AR.ROOT, "shell.js"), (1, 1))
        ghi("ghi-chu.md", "yy")
        check("phiên bản đứng yên khi chỉ giờ sửa đổi, khi tệp không phục vụ đổi", AR.asset_version() == v1)
        ban = {"đầu": v1}
        for viec, lam in {
            "sửa một tệp, cỡ không đổi": lambda: ghi("lib/api.js", "ba!"),
            "thêm tệp": lambda: ghi("lib/them.js", "x"),
            "đổi tên tệp": lambda: os.rename(os.path.join(AR.ROOT, "lib/them.js"), os.path.join(AR.ROOT, "lib/ten.js")),
            "đổi chỗ nội dung hai tệp": lambda: (ghi("shell.js", "ba!"), ghi("lib/api.js", "mot")),
            "xoá tệp": lambda: os.remove(os.path.join(AR.ROOT, "lib/ten.js")),
        }.items():
            cu = AR.asset_version()
            lam()
            ban[viec] = AR.asset_version()
            check(f"phiên bản đổi khi {viec}", ban[viec] != cu, ban[viec])
        check("… mỗi nội dung một phiên bản", len(set(ban.values())) == len(ban), str(list(ban.values())))
        r = tra(f"/vc-assets/{v1}/lib/api.js")
        check("tab đang giữ phiên bản cũ: nhận nội dung đang có trên máy chủ, không được giữ lại",
              r.status_code == 200 and than(r) == b"mot" and r.headers["Cache-Control"] == "no-cache", r.headers["Cache-Control"])
        r = tra(f"/vc-assets/{AR.asset_version()}/lib/api.js")
        check("… phiên bản đang chạy: cùng nội dung, giữ một năm", than(r) == b"mot" and "immutable" in r.headers["Cache-Control"], r.headers["Cache-Control"])
        for etag in (r.headers["ETag"], f'W/{r.headers["ETag"]}'):
            b = tra(f"/vc-assets/{AR.asset_version()}/lib/api.js", {"If-None-Match": etag})
            check(f"máy khách đang giữ đúng bản đó ({etag[:4]}…) → 304, không gửi lại thân", b.status_code == 304 and not than(b), str(b.status_code))
        with open(os.path.join(tam, "ngoai.js"), "w") as f:
            f.write("bí mật")
        la = {}
        for x in ("khong-co.js", "../ngoai.js", "lib/../../ngoai.js", "/etc/passwd", f"{tam}/ngoai.js", "ghi-chu.md", "lib", "lib/", "", "SHELL.JS", "./shell.js"):
            r = tra(f"/vc-assets/{AR.asset_version()}/{x}")
            if r.status_code != 404 or "bí mật" in than(r).decode() or r.headers.get("Cache-Control") != "no-cache":
                la[x] = (r.status_code, than(r)[:40], r.headers.get("Cache-Control"))
        check("tệp không có, thoát khỏi thư mục, loại khác → 404, không được giữ lại", not la and tra("/vc-assets/shell.js").status_code == 404, str(la or ""))

        # Tệp đổi đúng lúc đang trả, ngay trước hay ngay sau khi máy chủ hỏi phiên bản: nội dung mới không được nằm một năm dưới địa chỉ cũ
        bam, sai = AR.asset_version, []
        for luc in ("ngay trước", "ngay sau"):
            cu, v2 = doc(os.path.join(AR.ROOT, "shell.js")), bam()

            def chen(luc=luc):
                v = bam()
                ghi("shell.js", f"chen {luc}")
                return v if luc == "ngay sau" else bam()

            AR.asset_version = chen
            r = tra(f"/vc-assets/{v2}/shell.js")
            AR.asset_version = bam
            if than(r).decode() != cu and r.headers["Cache-Control"] != "no-cache":
                sai.append(luc)
        bao_loi("tệp đổi đúng lúc đang trả: nội dung mới không được giữ lại dưới phiên bản cũ", sai)
    finally:
        AR.ROOT = goc_root
        shutil.rmtree(tam)

    lay_hook = fr.get_hooks
    for nhan, ds, con in (("danh sách hook trong Redis chưa có renderer: tự bỏ nó và danh sách địa chỉ đã trả 404", ["bc.asset_renderer.BCAssetRenderer"], [None, None, "giu"]),
                          ("… đã có thì không đụng tới Redis", [AR.HOOK], ["a", "b", "giu"])):
        for k, v in (("app_hooks", "a"), ("website_404", "b"), ("khac", "giu")):
            fr.cache.set_value(k, v)
        fr.get_hooks = lambda *_a, ds=ds, **_k: ds
        d = AR.asset_base()
        sau = [fr.cache.get_value(k) for k in ("app_hooks", "website_404", "khac")]
        check(nhan, d == base and sau == con, str(sau))
    fr.get_hooks = lay_hook
    return base


def main():
    print("=" * 78)
    print("may_cu_check — /vc trên iPhone cũ: CSS, JS, phiên bản trong đường dẫn")
    print("=" * 78)
    fr = D.nap_frappe_gia()
    AR = asset_gia.cai()
    muc_1()
    muc_2()
    base = muc_3(AR, fr)
    muc("4. get_context thật của www/vc.py")
    D.STATE["roles"] = {"dp@x": ["Điều Phối Vận Chuyển"]}
    fr.session.user = "dp@x"
    ctx = types.SimpleNamespace()
    D.nap_vc().get_context(ctx)
    check("asset_base là phiên bản đang chạy", ctx.asset_base == base, ctx.asset_base)
    print("=" * 78)
    print("KẾT QUẢ: ĐẠT — cổng /vc không dùng thứ iPhone cũ chưa hiểu, cập nhật xong mọi tệp đều mang địa chỉ mới" if D.ok_all
          else "KẾT QUẢ: CHƯA ĐẠT — xem các dòng ❌")
    return 0 if D.ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
