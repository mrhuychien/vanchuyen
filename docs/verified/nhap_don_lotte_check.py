#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nhap_don_lotte_check — file Lotte NHIỀU ĐƠN / NHIỀU TRANG phải ra ĐỦ đơn,
mỗi đơn ĐỦ dòng hàng, và khi bản đọc lệch với phiếu thì phải NÓI RA.

════════════════════════════════════════════════════════════════════════════
CON BUG PHÉP KIỂM NÀY CANH
════════════════════════════════════════════════════════════════════════════

Cổng nhà cung cấp Lotte cho tải MỘT file gồm mọi đơn đã chọn
(splyord_prtPdfDownloadMulti.pdf — 11/2026: 23 trang, 21 đơn). Mỗi đơn một
"Ord sheet"; đơn dài sang trang sau thì trang sau LẶP LẠI phần đầu phiếu
(cùng "Ord slip no"), có khi chỉ còn dòng "Tot". Trước đây file Lotte gửi
NGUYÊN cho Gemini ⇒ ra MỘT đơn, 20 đơn còn lại mất im lặng.

Bảy điều canh:

  1. Nhận ra file Lotte (có "Ord slip no" + LOTTE/007466), không nhầm Coopmart.
  2. Các trang LIỀN NHAU cùng số đơn = MỘT đơn; trang không đọc ra số đơn là
     trang nối. Cùng số đơn mà KHÔNG liền trang ⇒ đơn riêng (server chặn trùng
     báo), KHÔNG gộp — gộp là hai bản in thành gấp đôi số lượng.
  3. Nhận số đơn theo DẠNG SỐ (pdf.js không trả nhãn sát giá trị), cả mẫu mới
     "261126-01001-00182" lẫn mẫu cũ "260915-01006-1-0052".
  4. Mỗi đơn gửi Gemini ĐÚNG các trang của nó (PDF con); file chỉ một đơn thì
     gửi nguyên file như trước.
  5. Đối chiếu với CHỮ TRONG PDF: số dòng (Prod cd), mã (Sale cd 13 số, đếm cả
     trùng), tổng "Ord qty" ở dòng Tot. Lệch ⇒ cảnh báo trên modal.
  6. "Tạo đơn loạt" DỪNG ở đơn lệch — tạo loạt không ai nhìn modal.
  7. Coopmart và chuỗi khác giữ nguyên đường cũ; prompt có luật Lotte nhiều trang.

Chạy KHÔNG CẦN BENCH, không cần gói npm (pdf.js / pdf-lib giả, DOM giả):
    python3 docs/verified/nhap_don_lotte_check.py   # exit 0 = đạt

Thử trên FILE THẬT (không commit file của khách): cài pdfjs-dist@3.11.174 +
pdf-lib@1.17.1 vào một thư mục, rồi
    NODE_PATH=<thư mục>/node_modules LOTTE_PDF=<file.pdf> \\
        python3 docs/verified/nhap_don_lotte_check.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
JS = os.path.join(REPO, "vanchuyen/public/vanchuyen/views/nhap-don.js")
PY = os.path.join(REPO, "vanchuyen/api/nhap_don.py")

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


# ── Trang giả theo ĐÚNG thứ tự chữ pdf.js trả cho phiếu Lotte thật ──────────
def _dong(prod, bc, qty):
    return (f"{prod} {bc} 16-CONFECTIONERY ST-BDX HANG THU 900G 10 BOX {qty} {qty} "
            f"165,000 1,650,000 1 8 900g")


def trang_lotte(slip, dong=(), tot=None, dau=True, trang="1 / 1"):
    """dong = [(prod cd, sale cd, ord qty)]; tot = tổng Ord qty (None = không có dòng Tot)."""
    s = (f"Ord sheet 2611260100100182 Page : {trang} Date 27/11/2026 : 999 NGUOI THU Who : "
         if dau else "")
    s += ("FAX NO Ord dt : 26/11/2026 Route : nhp trc Sply dt Ord slip no Ord fg Batch Sply tm "
          "Mst No. Comp nm Ven cd Nm S P L Y R E C E Mst No. Comp nm Seq Sale cd BarCode Prod nm "
          "Uom Ord unit Ord qty Sply prc Sply amt Prod cd 0800280839 007466 CONG TY THU NGUOI B "
          f"0304741634-008 CONG TY CP TRUNG TAM THUONG MAI LOTTE VIET Hanoi center {slip} "
          "Ban đầu 05/12/2026 00:00 Tax rt Spec Nm Str 1 batch Sply qty 01008 ")
    s += " ".join(_dong(*d) for d in dong)
    if tot is not None:
        s += f" Tot Tot add tax Sply amt Tot 8,510,000 680,800 9,190,800 {tot} {tot}"
    return s + " Date 27/11/2026 09:31:29 MEMO LOTTE MART SUPPLY"


A, B, C = "261126-01001-00182", "261126-01008-00290", "260915-01006-1-0052"
B1, B2, B3, B4, B5, B6 = ("8936110893404", "8936110893398", "8936110890847",
                          "8936110890137", "8936110891363", "8936110891110")
F1 = [  # file nhiều đơn
    trang_lotte(A, [("1-226751-000", B1, 1), ("1-226752-000", B2, 2)], tot=3),
    trang_lotte(B, [("1-161862-000", B3, 1), ("1-161863-000", B4, 4), ("1-170484-000", B5, 1)],
                tot=6, trang="1 / 2"),
    trang_lotte(B, [], tot=6, dau=False),                     # trang nối: chỉ đầu phiếu + Tot
    trang_lotte(C, [("1-166814-000", B6, 2)], tot=None),      # mẫu cũ, không đọc được Tot
    "MEMO LOTTE MART SUPPLY Date 27/11/2026 09:31:29",       # trang không có số đơn → nối
    trang_lotte(A, [("1-226751-000", B1, 1), ("1-226752-000", B2, 2)], tot=3),  # A in lại, KHÔNG liền
]
F2 = [trang_lotte(B, [("1-161862-000", B3, 1), ("1-161863-000", B4, 4), ("1-170484-000", B5, 1)],
                  tot=6, trang="1 / 2"),
      trang_lotte(B, [], tot=6, dau=False)]
COOP = ["Co.opMart POM343 P/O Number: 96122286-00 trang 1", "Co.opMart POM343 trang 2"]
WIN = ["WINMART Số đơn hàng (PO No.) 123 Mã vạch (Barcode)"]

HARNESS = r"""
const CALLS = [], TOASTS = [], MODALS = [], COPIED = [];
let CREATED = 0, FAIL_DOC = false;
const call = async (m, a) => { CALLS.push({ m, a }); return globalThis.EXTRACT || { customer: 'Lotte Mart', items: [] }; };
const errText = (e) => String(e && e.message || e);
const escapeHtml = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const showToast = (m, k) => TOASTS.push([m, k]);
function fakeEl() {
  return { dataset: {}, textContent: '', innerHTML: '', value: '', style: {}, addEventListener() {},
    appendChild() {}, remove() {}, querySelectorAll: () => [], querySelector: () => fakeEl() };
}
let CONTENT = null;
const showModal = (o) => { MODALS.push(o); CONTENT = fakeEl(); return CONTENT; };
const closeModal = () => {};
const document = {
  getElementById: () => null, querySelectorAll: () => [],
  querySelector: (sel) => (sel === '#vc-modal-mount .vc-modal-content' ? CONTENT : null),
  createElement: () => fakeEl(), head: { appendChild() {} }, body: { appendChild() {} },
};
class FileReader { readAsDataURL(f) { this.result = 'data:application/pdf;base64,WHOLE:' + f.name; setTimeout(() => this.onload(), 0); } }
function fakePdfjs(pages) {
  return { GlobalWorkerOptions: {}, getDocument: () => ({ promise: FAIL_DOC ? Promise.reject(new Error('pdf hỏng')) :
    Promise.resolve({ numPages: pages.length, getPage: async (p) => ({
      getTextContent: async () => ({ items: pages[p - 1].split(' ').map((str) => ({ str })) }) }) }) }) };
}
const window = { PDFLib: { PDFDocument: {
  load: async () => ({}),
  create: async () => { const pg = []; return {
    copyPages: async (src, idx) => { COPIED.push(idx); return idx.map((i) => ({ i })); },
    addPage: (p) => pg.push(p), saveAsBase64: async () => 'SUB:' + pg.map((p) => p.i).join(',') }; } } } };
const fakeFile = (name) => ({ name, size: 100, arrayBuffer: async () => new ArrayBuffer(8) });
"""


def run_js(body):
    src = open(JS, encoding="utf-8").read()
    src = re.sub(r"^import .*?;\s*$", "", src, flags=re.M)
    src = re.sub(r"^export ", "", src, flags=re.M)
    code = (HARNESS + src + "\n(async () => {\n" + body +
            "\n})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });\n")
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as f:
        f.write(code)
        tmp = f.name
    try:
        r = subprocess.run(["node", tmp], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(tmp)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "node lỗi").strip()[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def nap(name, pages):
    return (f"pdfCache.clear(); window.pdfjsLib = fakePdfjs({json.dumps(pages, ensure_ascii=False)});"
            f" await addPdfFile(fakeFile({json.dumps(name)}), {json.dumps(name)});")


def main():
    print("=" * 78)
    print("nhap_don_lotte_check — Lotte nhiều đơn/nhiều trang: đủ đơn, đủ dòng, lệch thì nói")
    print("=" * 78)

    # ── 1–3. Nhận diện + tách đơn ──────────────────────────────────────
    muc("1–3. Nhận ra Lotte, tách theo số đơn, trang nối, đơn in lại")
    d = run_js(
        nap("f1.pdf", F1)
        + "const q1 = filesQueue.map((e) => ({ n: e.displayName, p: e.pages, t: e.totalPages, l: e.lotte }));"
        + "filesQueue = []; filesData = {};" + nap("f2.pdf", F2)
        + "const q2 = filesQueue.map((e) => ({ n: e.displayName, p: e.pages, t: e.totalPages, l: e.lotte }));"
        + "filesQueue = []; filesData = {};" + nap("coop.pdf", COOP)
        + "const q3 = filesQueue.map((e) => ({ n: e.displayName, pg: e.pageNum, c: e.isCoopmart, l: e.lotte || null }));"
        + "filesQueue = []; filesData = {};" + nap("win.pdf", WIN)
        + "const q4 = filesQueue.map((e) => ({ n: e.displayName, p: e.pages || null, l: e.lotte || null }));"
        + "filesQueue = []; filesData = {}; FAIL_DOC = true;" + nap("hong.pdf", F1) + "FAIL_DOC = false;"
        + "const q5 = filesQueue.map((e) => ({ n: e.displayName, p: e.pages || null, l: e.lotte || null }));"
        + f"const lt = [isLotteText({json.dumps(F1[0])}), isLotteText({json.dumps(COOP[0])}), "
          f"isLotteText({json.dumps(WIN[0])})];"
        + "console.log(JSON.stringify({ q1, q2, q3, q4, q5, lt }));")
    q1 = d["q1"]
    check("nhận ra trang Lotte; Coopmart / Winmart không phải Lotte", d["lt"] == [True, False, False], str(d["lt"]))
    check("file 6 trang ra 4 đơn (A · B 2 trang · C + trang không số · A in lại)", len(q1) == 4,
          str([x["n"] for x in q1]))
    if len(q1) == 4:
        check("đơn B gồm trang 2–3 (trang nối chỉ có đầu phiếu + Tot)", q1[1]["p"] == [2, 3], str(q1[1]["p"]))
        check("đơn C mẫu số cũ '260915-01006-1-0052' nhận ra; trang KHÔNG có số đơn nối vào C",
              q1[2]["l"]["slip"] == C and q1[2]["p"] == [4, 5], str(q1[2]))
        check("A in lại ở trang 6 (KHÔNG liền) là đơn RIÊNG, không gộp thành gấp đôi",
              q1[0]["p"] == [1] and q1[3]["p"] == [6] and q1[3]["l"]["slip"] == A
              and q1[3]["l"]["kyVong"]["rows"] == 2, str(q1[3]["p"]))
        check("tên hiện: '<file> · <số đơn> (trang …)'",
              q1[1]["n"] == f"f1.pdf · {B} (trang 2–3)" and q1[0]["n"] == f"f1.pdf · {A} (trang 1)",
              q1[1]["n"])
        check("mọi đơn biết tổng số trang của file (để gửi PDF con)", all(x["t"] == 6 for x in q1))
        kv_b, kv_c = q1[1]["l"]["kyVong"], q1[2]["l"]["kyVong"]
        check("kỳ vọng đơn B từ chữ PDF: 3 dòng, đúng 3 mã, tổng SL đặt 6 (Tot lặp ở trang nối không nhân đôi dòng)",
              kv_b == {"rows": 3, "barcodes": [B3, B4, B5], "tongSl": 6}, str(kv_b))
        check("không đọc được dòng Tot ⇒ tongSl = null (không bịa)", kv_c["tongSl"] is None and kv_c["rows"] == 1,
              str(kv_c))
    q2 = d["q2"]
    check("file chỉ MỘT đơn (dù 2 trang) ⇒ một mục, gửi NGUYÊN file như trước (pages = null)",
          len(q2) == 1 and q2[0]["p"] is None and q2[0]["t"] == 1 and q2[0]["n"] == "f2.pdf"
          and q2[0]["l"]["kyVong"]["rows"] == 3, str(q2))
    check("Coopmart vẫn tách từng TRANG như cũ, không mang kỳ vọng Lotte",
          [(x["pg"], x["c"], x["l"]) for x in d["q3"]] == [(1, True, None), (2, True, None)], str(d["q3"]))
    check("chuỗi khác (Winmart) vẫn một mục nguyên file", d["q4"] == [{"n": "win.pdf", "p": None, "l": None}],
          str(d["q4"]))
    check("pdf.js đọc hỏng ⇒ không chết, lùi về gửi nguyên file", d["q5"] == [{"n": "hong.pdf", "p": None, "l": None}],
          str(d["q5"]))

    # ── 4. Gửi đúng trang ──────────────────────────────────────────────
    muc("4. Mỗi đơn gửi Gemini ĐÚNG các trang của nó; một đơn thì gửi nguyên file")
    d = run_js(
        nap("f1.pdf", F1)
        + "for (let i = 0; i < filesQueue.length; i++) await handleFileClick(i);"
        + "const sent = CALLS.map((c) => [c.m, c.a.mime_type, c.a.data_b64]);"
        + "filesQueue = []; filesData = {}; CALLS.length = 0;" + nap("f2.pdf", F2)
        + "await handleFileClick(0);"
        + "const sent2 = CALLS.map((c) => [c.a.mime_type, c.a.data_b64]);"
        + "console.log(JSON.stringify({ sent, sent2, copied: COPIED }));")
    check("4 đơn ⇒ 4 lần đọc, đều là application/pdf qua extract_order",
          len(d["sent"]) == 4 and all(s[0] == "vanchuyen.api.nhap_don.extract_order" and s[1] == "application/pdf"
                                      for s in d["sent"]), str(d["sent"])[:90])
    check("PDF con đúng trang: A=[1], B=[2,3], C=[4,5], A in lại=[6] (chỉ số 0)",
          [s[2] for s in d["sent"]] == ["SUB:0", "SUB:1,2", "SUB:3,4", "SUB:5"], str([s[2] for s in d["sent"]]))
    check("file một đơn ⇒ gửi NGUYÊN file, không cắt", d["sent2"] == [["application/pdf", "WHOLE:f2.pdf"]],
          str(d["sent2"]))

    # ── 5. Đối chiếu ───────────────────────────────────────────────────
    muc("5. Đối chiếu bản đọc với chữ trong PDF: số dòng, mã, tổng SL đặt")
    kv = {"rows": 3, "barcodes": [B3, B4, B5], "tongSl": 6}
    cases = {
        "dung": [{"itemId": B3, "qty": 1}, {"itemId": B4, "qty": 4}, {"itemId": B5, "qty": 1}],
        "sot": [{"itemId": B3, "qty": 1}, {"itemId": B4, "qty": 4}],
        "sai_ma": [{"itemId": B3, "qty": 1}, {"itemId": B4, "qty": 4}, {"itemId": "8936110899999", "qty": 1}],
        "sai_sl": [{"itemId": B3, "qty": 1}, {"itemId": B4, "qty": 1}, {"itemId": B5, "qty": 1}],
        "trung": [{"itemId": B3, "qty": 1}, {"itemId": B3, "qty": 4}, {"itemId": B5, "qty": 1}],
    }
    d = run_js(
        f"const kv = {json.dumps(kv)}; const C = {json.dumps(cases)}; const r = {{}};"
        + "for (const k in C) r[k] = doiChieuLotte(kv, C[k]);"
        + f"r.khong_tin = doiChieuLotte({{ rows: 3, barcodes: ['{B3}'], tongSl: 6 }}, C.sai_ma);"
        + f"r.khong_tin_sot = doiChieuLotte({{ rows: 3, barcodes: ['{B3}'], tongSl: 6 }}, C.sot);"
        + f"r.trung_tren_phieu = doiChieuLotte({{ rows: 2, barcodes: ['{B1}', '{B1}'], tongSl: 2 }},"
          f" [{{ itemId: '{B1}', qty: 2 }}]);"
        + "r.khong_ky_vong = doiChieuLotte({ rows: 0, barcodes: [], tongSl: null }, C.sot);"
        + "r.null_kv = doiChieuLotte(null, C.sot);"
        + f"r.khong_tot = doiChieuLotte({{ rows: 3, barcodes: {json.dumps([B3, B4, B5])}, tongSl: null }}, C.sai_sl);"
        + "console.log(JSON.stringify(r));")
    check("khớp ⇒ không báo", d["dung"] == "", d["dung"])
    check("sót một dòng ⇒ báo số dòng + mã thiếu + tổng SL",
          "phiếu có 3 dòng hàng, bản đọc ra 2 dòng" in d["sot"] and f"thiếu mã {B5}" in d["sot"]
          and "tổng SL đặt trên phiếu 6, bản đọc ra 5" in d["sot"], d["sot"])
    check("đọc sai một mã ⇒ báo mã thiếu + mã không có trên phiếu",
          f"thiếu mã {B5}" in d["sai_ma"] and "mã không có trên phiếu 8936110899999" in d["sai_ma"], d["sai_ma"])
    check("đúng mã, sai số lượng ⇒ chỉ báo tổng SL", d["sai_sl"] == "tổng SL đặt trên phiếu 6, bản đọc ra 3",
          d["sai_sl"])
    check("đọc trùng một mã (đếm cả trùng) ⇒ báo thiếu mã còn lại",
          f"thiếu mã {B4}" in d["trung"] and "mã không có trên phiếu" in d["trung"], d["trung"])
    check("phiếu có HAI dòng cùng mã, bản đọc gộp thành một ⇒ vẫn báo thiếu mã đó",
          d["trung_tren_phieu"] == f"phiếu có 2 dòng hàng, bản đọc ra 1 dòng; thiếu mã {B1}", d["trung_tren_phieu"])
    check("chữ PDF đếm mã ≠ số dòng (không tin được) ⇒ bỏ so mã (mã lạ không bị báo)",
          d["khong_tin"] == "", d["khong_tin"])
    check("… nhưng vẫn so số dòng và tổng SL",
          d["khong_tin_sot"] == "phiếu có 3 dòng hàng, bản đọc ra 2 dòng; tổng SL đặt trên phiếu 6, bản đọc ra 5",
          d["khong_tin_sot"])
    check("không có kỳ vọng (rows 0 / null) ⇒ không báo", d["khong_ky_vong"] == "" and d["null_kv"] == "")
    check("không đọc được Tot ⇒ không so tổng SL", d["khong_tot"] == "", d["khong_tot"])

    # ── 5b–6. Modal + tạo loạt ─────────────────────────────────────────
    muc("5b–6. Modal hiện cảnh báo; 'Tạo đơn loạt' DỪNG ở đơn lệch")
    lech = {"customer": "Lotte Mart", "so_po": B, "items": [
        {"barcode": B3, "ou_qty": 1}, {"barcode": "<x>", "ou_qty": 4}]}
    dung = {"customer": "Lotte Mart", "so_po": B, "items": [
        {"barcode": B3, "ou_qty": 1}, {"barcode": B4, "ou_qty": 4}, {"barcode": B5, "ou_qty": 1}]}
    d = run_js(
        nap("f1.pdf", F1)
        + f"const LECH = {json.dumps(lech)}, DUNG = {json.dumps(dung)};"
        + "currentReviewFile = filesQueue[1]; openReviewModal(LECH);"
        + "const body1 = MODALS[MODALS.length - 1].body, lech1 = CONTENT.dataset.lech;"
        + "openReviewModal(DUNG); const body2 = MODALS[MODALS.length - 1].body, lech2 = CONTENT.dataset.lech;"
        + "createInvoice = async () => { CREATED++; };"
        + "filesData[1].extractedData = LECH; isAutoCreating = true; await continueAutoCreate();"
        + "const r1 = { created: CREATED, auto: isAutoCreating, toast: (TOASTS[TOASTS.length - 1] || [''])[0] };"
        + "filesData[1].extractedData = DUNG; isAutoCreating = true; await continueAutoCreate();"
        + "const r2 = { created: CREATED, auto: isAutoCreating };"
        + "console.log(JSON.stringify({ body1, lech1, body2, lech2, r1, r2 }));")
    check("đơn lệch ⇒ modal có cảnh báo, nêu số đơn",
          f"Theo chữ trong PDF (đơn {B})" in d["body1"] and "phiếu có 3 dòng hàng, bản đọc ra 2 dòng" in d["body1"],
          d["body1"][:120])
    check("mã lạ trong cảnh báo được thoát HTML", "&lt;x&gt;" in d["body1"] and "<x>" not in d["body1"])
    check("đơn khớp ⇒ không có cảnh báo Lotte", "Theo chữ trong PDF" not in d["body2"] and d["lech2"] == "")
    check("modal đánh dấu lệch cho bước tạo loạt", d["lech1"] == "1")
    check("tạo loạt gặp đơn lệch ⇒ KHÔNG tạo, tắt chế độ loạt, báo lý do",
          d["r1"]["created"] == 0 and d["r1"]["auto"] is False and "Dừng tạo loạt" in d["r1"]["toast"],
          str(d["r1"]))
    check("tạo loạt gặp đơn khớp ⇒ tạo như thường", d["r2"]["created"] == 1, str(d["r2"]))

    # ── 7. Prompt + nguồn ──────────────────────────────────────────────
    muc("7. Prompt có luật Lotte nhiều trang; pdf-lib ghim bản, chỉ tải khi cần")
    py = open(PY, encoding="utf-8").read()
    check("prompt: các trang cùng 'Ord slip no' là MỘT đơn, trang nối không thêm gì",
          "LOTTE NHIỀU TRANG" in py and 'Các trang cùng "Ord slip no" là MỘT đơn' in py
          and "trang\nnối, không thêm gì" in py)
    js = open(JS, encoding="utf-8").read()
    check("pdf-lib từ cdnjs, ghim bản 1.17.1",
          'PDFLIB_SRC = "https://cdnjs.cloudflare.com/ajax/libs/pdf-lib/1.17.1/pdf-lib.min.js"' in js)
    ens = js[js.index("async function ensureLibs()"):js.index("// ── CSS")]
    check("pdf-lib KHÔNG tải sẵn trong ensureLibs (chỉ khi gặp file Lotte nhiều đơn)", "PDFLIB" not in ens)

    # ── Tùy chọn: file thật ────────────────────────────────────────────
    that = os.environ.get("LOTTE_PDF")
    if that and os.path.exists(that):
        muc("Tùy chọn: chạy trên file Lotte THẬT (" + os.path.basename(that) + ")")
        try:
            d = run_js(
                "const require = (await import('module')).createRequire(process.cwd() + '/');"
                "window.pdfjsLib = require('pdfjs-dist/legacy/build/pdf.js');"
                "window.PDFLib = require('pdf-lib');"
                "const fs = require('fs'); const buf = fs.readFileSync(process.env.LOTTE_PDF);"
                "const f = { name: 'that.pdf', size: buf.length, arrayBuffer: async () => "
                "buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length) };"
                "await addPdfFile(f, f.name); const out = [];"
                "for (const e of filesQueue) { const b64 = await subPdfBase64(e.file, e.pages || [1]);"
                " const sub = await window.pdfjsLib.getDocument({ data: new Uint8Array(Buffer.from(b64, 'base64')),"
                " verbosity: 0 }).promise; const slips = new Set();"
                " for (let p = 1; p <= sub.numPages; p++) { const t = await pageText(sub, p);"
                " const m = t.match(LOTTE_SLIP_RE); if (m) slips.add(m[0]); }"
                " out.push({ slip: e.lotte && e.lotte.slip, pages: e.pages, n: sub.numPages, slips: [...slips],"
                " rows: e.lotte && e.lotte.kyVong.rows }); }"
                "console.log(JSON.stringify(out));")
            check(f"tách ra {len(d)} đơn", len(d) > 0)
            check("mỗi PDF con chỉ chứa ĐÚNG số đơn của nó, đủ số trang",
                  all(x["slips"] == [x["slip"]] and x["n"] == len(x["pages"] or [1]) for x in d),
                  str([x for x in d if x["slips"] != [x["slip"]]])[:90])
            check("mỗi đơn đọc ra được số dòng hàng từ chữ PDF", all((x["rows"] or 0) > 0 for x in d))
        except RuntimeError as e:
            print(f"  (bỏ qua file thật: {str(e)[:120]})")
    else:
        print("  (bỏ qua phần file thật: chưa đặt LOTTE_PDF)")

    print("=" * 78)
    if ok_all:
        print("KẾT QUẢ: ĐẠT — file Lotte nhiều đơn tách đủ đơn, gửi đúng trang, lệch với PDF thì báo "
              "và dừng tạo loạt.")
        return 0
    print("KẾT QUẢ: CÓ MỤC KHÔNG ĐẠT ❌")
    return 1


if __name__ == "__main__":
    sys.exit(main())
