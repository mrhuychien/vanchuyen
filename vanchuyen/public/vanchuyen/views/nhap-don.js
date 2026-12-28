// #/nhap-don — NHẬP ĐƠN TỰ ĐỘNG (Điều hành). Port từ trang HTML standalone nhưng:
//   - Trích xuất Gemini + tra cứu Item + tạo Sales Invoice đi qua server (vanchuyen.api.nhap_don),
//     KHÔNG để khoá API/logic nghiệp vụ trên trình duyệt.
//   - pdf.js + jszip lazy-load từ cdnjs; trình duyệt chỉ tách trang Coopmart & render ảnh gửi lên,
//     và tách file Lotte nhiều đơn thành PDF con từng đơn (pdf-lib, chỉ tải khi cần).
import { call, errText } from "../lib/api.js";
import { escapeHtml } from "../lib/format.js";
import { showToast } from "../components/toast.js";
import { showModal, closeModal } from "../components/modal.js";

const PDFJS_SRC = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js";
const PDFJS_WORKER = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
// Bản 3.11 cần Safari 15.4 (thuộc tính lớp, structuredClone). Máy cũ hơn không nạp được nó thì file Lotte nhiều đơn bị gửi
// nguyên cả file, đọc ra MỘT đơn, các đơn còn lại mất im lặng — nên máy đó dùng bản "legacy" 2.16.
const PDFJS_CU = "https://cdn.jsdelivr.net/npm/pdfjs-dist@2.16.105/legacy/build/";
const JSZIP_SRC = "https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js";
const PDFLIB_SRC = "https://cdnjs.cloudflare.com/ajax/libs/pdf-lib/1.17.1/pdf-lib.min.js";

// ── State ────────────────────────────────────────────────────────────────────
let ROOT = null;
let filesQueue = [];
let filesData = {};
let currentReviewFile = null;
let currentReviewData = null;
let currentFileIndex = 0;
let isAutoCreating = false;
const pdfCache = new Map();
const pdfLibCache = new Map();

// ── Lazy libs ────────────────────────────────────────────────────────────────
function loadScript(src) {
	return new Promise((res, rej) => {
		const s = document.createElement("script");
		s.src = src;
		s.onload = () => res();
		s.onerror = () => rej(new Error("Không tải được thư viện: " + src));
		document.head.appendChild(s);
	});
}
async function ensureLibs() {
	if (!window.pdfjsLib) {
		let worker = PDFJS_WORKER;
		if (window.structuredClone) await loadScript(PDFJS_SRC);
		if (!window.pdfjsLib) {
			worker = PDFJS_CU + "pdf.worker.min.js";
			await loadScript(PDFJS_CU + "pdf.min.js");
		}
		if (window.pdfjsLib) window.pdfjsLib.GlobalWorkerOptions.workerSrc = worker;
	}
	if (!window.JSZip) await loadScript(JSZIP_SRC);
}

// ── CSS (prefix nd-, inject 1 lần) ───────────────────────────────────────────
const CSS_TEXT = `
.nd-drop { border:2px dashed var(--vc-border,#d1d5db); border-radius:16px; padding:2rem 1rem; text-align:center;
  cursor:pointer; transition:all .25s ease; background:rgba(99,102,241,.03); }
.nd-drop.nd-over, .nd-drop:hover { border-color:#6366f1; background:rgba(99,102,241,.08); }
.nd-drop-icon { font-size:2.4rem; }
.nd-drop h3 { margin:.4rem 0 .2rem; font-size:1.05rem; }
.nd-drop p { margin:0; color:var(--vc-muted,#6b7280); font-size:.85rem; }
.nd-retailers { display:flex; flex-wrap:wrap; gap:.35rem; justify-content:center; margin-top:.75rem; }
.nd-retailer { font-size:.68rem; padding:.2rem .55rem; border-radius:999px; background:rgba(148,163,184,.15); color:var(--vc-muted,#6b7280); }
.nd-file { display:flex; align-items:center; justify-content:space-between; gap:.6rem; padding:.7rem .8rem;
  border:1px solid var(--vc-border,#e5e7eb); border-left-width:4px; border-left-color:transparent; border-radius:12px;
  background:#fff; cursor:pointer; transition:all .15s ease; }
.nd-file:hover { background:#f8fafc; transform:translateX(2px); }
.nd-file.nd-processing { border-left-color:#6366f1; background:rgba(99,102,241,.06); }
.nd-file.nd-completed { border-left-color:#10b981; background:rgba(16,185,129,.06); }
.nd-file.nd-error { border-left-color:#ef4444; background:rgba(239,68,68,.06); }
.nd-file-name { flex:1; min-width:0; font-size:.85rem; font-weight:500; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.nd-file-status { font-size:.72rem; font-weight:600; padding:.25rem .6rem; border-radius:10px; white-space:nowrap; flex-shrink:0; }
.nd-st-pending { background:rgba(148,163,184,.2); color:#64748b; }
.nd-st-processing { background:#6366f1; color:#fff; }
.nd-st-completed { background:#10b981; color:#fff; }
.nd-st-error { background:#ef4444; color:#fff; }
.nd-warn { margin:0 0 .7rem; padding:.55rem .7rem; border-radius:10px; font-size:.8rem; font-weight:600;
  background:rgba(239,68,68,.1); color:#b91c1c; border:1px solid rgba(239,68,68,.3); }
.nd-list { display:flex; flex-direction:column; gap:.5rem; }
.nd-items { width:100%; border-collapse:collapse; font-size:.82rem; }
.nd-items th { text-align:left; font-weight:600; padding:.4rem .5rem; border-bottom:2px solid var(--vc-border,#e5e7eb); color:var(--vc-muted,#6b7280); }
.nd-items td { padding:.35rem .5rem; border-bottom:1px solid var(--vc-border,#f1f5f9); }
.nd-items input { width:100%; padding:.45rem .5rem; border:1px solid var(--vc-border,#d1d5db); border-radius:8px; font-size:.82rem; font-family:inherit; }
.nd-items input:focus { outline:none; border-color:#6366f1; }
.nd-rm { background:#ef4444; color:#fff; border:none; border-radius:8px; padding:.35rem .7rem; font-size:.72rem; font-weight:600; cursor:pointer; }
.nd-result { border:1px solid var(--vc-border,#e5e7eb); border-left-width:4px; border-radius:12px; padding:.8rem 1rem; }
.nd-result.ok { border-left-color:#10b981; }
.nd-result.err { border-left-color:#ef4444; }
.nd-result a { color:#6366f1; font-weight:600; text-decoration:none; }
.nd-modal-form { display:grid; grid-template-columns:1fr 1fr; gap:.75rem; margin-bottom:1rem; }
@media (max-width:600px){ .nd-modal-form { grid-template-columns:1fr; } }
/* iPhone dưới iOS 14.5: gap của khung flex không chạy, thay bằng lề (xem cuối shell.css) */
@supports not (margin-inline: 0) {
  .nd-retailers { margin-bottom:-.35rem; }
  .nd-retailers > * { margin:0 .175rem .35rem; }
  .nd-file > * + * { margin-left:.6rem; }
  .nd-list > * + * { margin-top:.5rem; }
}
`;

function injectCss() {
	if (document.getElementById("nd-styles")) return;
	const s = document.createElement("style");
	s.id = "nd-styles";
	s.textContent = CSS_TEXT;
	document.head.appendChild(s);
}

// ── Entry ────────────────────────────────────────────────────────────────────
export async function render({ container }) {
	injectCss();
	ROOT = container;
	filesQueue = [];
	filesData = {};
	isAutoCreating = false;
	pdfCache.clear();
	pdfLibCache.clear();

	container.innerHTML = `
		<div class="vc-view-banner">
			<div>
				<div class="vc-view-banner-title">Nhập đơn tự động</div>
				<div class="vc-view-banner-subtitle">Tải phiếu đặt hàng PDF/ZIP — hệ thống tự đọc & tạo đơn</div>
			</div>
			<div class="vc-view-banner-badge"><i class="fas fa-file-invoice"></i></div>
		</div>

		<div class="vc-card vc-mb-3">
			<div class="nd-drop" id="nd-drop">
				<input type="file" id="nd-input" multiple accept=".pdf,.zip" style="display:none" />
				<div class="nd-drop-icon">📤</div>
				<h3>Kéo &amp; thả hoặc bấm chọn file</h3>
				<p>Hỗ trợ PDF, ZIP · Coopmart, Lotte nhiều trang tự tách đơn riêng</p>
				<div class="nd-retailers">
					${["🛒 Lotte", "🏪 WinMart", "🏬 Emart", "🏢 BRG", "💫 Mega Market", "🌟 BigC", "🎯 Coopmart", "🔷 AEON"]
						.map((r) => `<span class="nd-retailer">${r}</span>`)
						.join("")}
				</div>
			</div>
		</div>

		<div class="vc-card vc-mb-3" id="nd-files-card" style="display:none">
			<div class="vc-flex vc-items-center vc-justify-between vc-gap-2 vc-mb-3" style="flex-wrap:wrap">
				<div class="vc-section-title" style="margin:0">📦 Đơn hàng (<span id="nd-count">0</span>)</div>
				<button class="vc-btn-primary" id="nd-process-all" disabled><i class="fas fa-bolt"></i> Xử lý tất cả</button>
			</div>
			<div class="nd-list" id="nd-list"></div>
		</div>

		<div class="vc-card" id="nd-results-card" style="display:none">
			<div class="vc-section-title">✅ Kết quả tạo đơn</div>
			<div class="nd-list" id="nd-results"></div>
		</div>`;

	bindDrop();
	document.getElementById("nd-process-all").addEventListener("click", processAll);
}

// ── Drop / chọn file ─────────────────────────────────────────────────────────
function bindDrop() {
	const drop = document.getElementById("nd-drop");
	const input = document.getElementById("nd-input");
	drop.addEventListener("click", () => input.click());
	input.addEventListener("change", (e) => handleFiles(e.target.files));
	["dragenter", "dragover", "dragleave", "drop"].forEach((ev) =>
		drop.addEventListener(ev, (e) => {
			e.preventDefault();
			e.stopPropagation();
		})
	);
	drop.addEventListener("dragenter", () => drop.classList.add("nd-over"));
	drop.addEventListener("dragleave", () => drop.classList.remove("nd-over"));
	drop.addEventListener("drop", (e) => {
		drop.classList.remove("nd-over");
		handleFiles(e.dataTransfer.files);
	});
}

async function handleFiles(fileList) {
	const arr = Array.from(fileList || []);
	if (!arr.length) return;
	try {
		await ensureLibs();
	} catch (e) {
		showToast(errText(e), "error");
		return;
	}
	for (const file of arr) {
		const name = file.name.toLowerCase();
		if (name.endsWith(".pdf")) {
			await addPdfFile(file, file.name);
		} else if (name.endsWith(".zip")) {
			try {
				const zip = await window.JSZip.loadAsync(file);
				const pdfNames = Object.keys(zip.files).filter(
					(n) => n.toLowerCase().endsWith(".pdf") && !n.startsWith("__MACOSX")
				);
				for (const pn of pdfNames) {
					const blob = await zip.files[pn].async("blob");
					await addPdfFile(new File([blob], pn, { type: "application/pdf" }), pn);
				}
			} catch (e) {
				showToast(`Lỗi giải nén ${file.name}: ${e.message}`, "error");
			}
		}
	}
	renderFilesList();
	updateProcessAllBtn();
	showToast(`Đã thêm ${filesQueue.length} đơn`, "success");
}

// Safari dưới 14 chưa có file.arrayBuffer(): đọc qua Response thì máy nào cũng được.
function docTep(file) {
	return new Response(file).arrayBuffer();
}

async function pdfDoc(file) {
	const key = `${file.name}_${file.size}`;
	if (pdfCache.has(key)) return pdfCache.get(key);
	const buf = await docTep(file);
	const doc = await window.pdfjsLib.getDocument({ data: buf }).promise;
	pdfCache.set(key, doc);
	return doc;
}

// Chữ của 1 trang (pdf.js), gộp khoảng trắng.
async function pageText(doc, p) {
	const page = await doc.getPage(p);
	const tc = await page.getTextContent();
	return tc.items.map((i) => i.str).join(" ").replace(/\s+/g, " ");
}

function isCoopText(text) {
	return text.includes("Co.opMart") || text.includes("POM343") || text.includes("JDA Software");
}

// ── Lotte: một file nhiều đơn, đơn dài sang trang sau ───────────────────────
//
// File tải từ cổng nhà cung cấp Lotte (splyord_prtPdfDownloadMulti.pdf) gom
// MỌI đơn đã chọn vào MỘT file: mỗi đơn một "Ord sheet"; đơn dài sang trang
// sau thì trang sau LẶP LẠI phần đầu phiếu (cùng "Ord slip no"), có khi chỉ
// còn mỗi dòng "Tot". Gửi nguyên file cho Gemini là chỉ ra MỘT đơn — các đơn
// còn lại mất im lặng.
// Nên tách: các trang LIỀN NHAU cùng số đơn là MỘT đơn → một PDF con → một lần
// đọc, y như file Lotte một đơn trước nay.
//
// pdf.js KHÔNG trả nhãn "Ord slip no" sát giá trị (giá trị nằm sau tên cửa
// hàng), nên nhận số đơn theo DẠNG SỐ: "261126-01001-00182" (mẫu 11/2026),
// "260915-01006-1-0052" (mẫu cũ). Mã hàng "1-226751-000" và MST
// "0304741634-008" không khớp dạng này.
const LOTTE_SLIP_RE = /\b\d{6}-\d{5}-(?:\d{5}|\d-\d{4})\b/;

function isLotteText(text) {
	return /Ord\s*slip\s*no/i.test(text) && /LOTTE|\b007466\b/i.test(text);
}

// Kỳ vọng ĐỌC TỪ CHỮ TRONG PDF — để ĐỐI CHIẾU với bản Gemini đọc, không thay nó:
//   rows     số dòng hàng (mỗi dòng đúng một "Prod cd" dạng 1-226751-000)
//   barcodes các "Sale cd" 13 số
//   tongSl   tổng "Ord qty" ở dòng Tot (null nếu không đọc được)
function lotteKyVong(text) {
	const tot = text.match(/Tot Tot add tax Sply amt Tot [\d,.]+ [\d,.]+ [\d,.]+ ([\d,.]+) [\d,.]+/);
	return {
		rows: (text.match(/\b\d-\d{6}-\d{3}\b/g) || []).length,
		barcodes: text.match(/\b\d{13}\b/g) || [],
		tongSl: tot ? parseFloat(tot[1].replace(/,/g, "")) : null,
	};
}

// texts[i] = chữ trang i+1. Trả các đơn theo thứ tự in. Trang không đọc ra số
// đơn, hoặc cùng số đơn với trang NGAY TRƯỚC, là trang nối của đơn đó.
// Cùng số đơn mà KHÔNG liền trang thì để thành đơn riêng: server chặn trùng
// (khách, số PO) sẽ báo — gộp lại là hai bản in của một đơn thành gấp đôi số lượng.
function lotteDonTuTrang(texts) {
	const don = [];
	texts.forEach((t, i) => {
		const slip = (t.match(LOTTE_SLIP_RE) || [""])[0];
		const cuoi = don[don.length - 1];
		if (cuoi && (!slip || slip === cuoi.slip)) {
			cuoi.pages.push(i + 1);
			cuoi.text += " " + t;
		} else {
			don.push({ slip, pages: [i + 1], text: t });
		}
	});
	return don.map((d) => ({ slip: d.slip, pages: d.pages, kyVong: lotteKyVong(d.text) }));
}

// Đối chiếu dòng hàng ĐÃ CHUẨN HOÁ (normalizeItems) với kỳ vọng. "" = khớp.
function doiChieuLotte(kv, items) {
	if (!kv || !kv.rows) return "";
	const lech = [];
	if (items.length !== kv.rows) lech.push(`phiếu có ${kv.rows} dòng hàng, bản đọc ra ${items.length} dòng`);
	if (kv.barcodes.length === kv.rows) {
		const con = {};
		kv.barcodes.forEach((b) => {
			con[b] = (con[b] || 0) + 1;
		});
		const la = [];
		items.forEach((it) => {
			const b = String(it.itemId || "").trim();
			if (con[b]) con[b] -= 1;
			else la.push(b || "(trống)");
		});
		const thieu = Object.keys(con).filter((b) => con[b] > 0);
		if (thieu.length) lech.push(`thiếu mã ${thieu.join(", ")}`);
		if (la.length) lech.push(`mã không có trên phiếu ${la.join(", ")}`);
	}
	if (kv.tongSl !== null && kv.tongSl !== undefined) {
		const tong = items.reduce((s, it) => s + (parseFloat(it.qty) || 0), 0);
		if (Math.abs(tong - kv.tongSl) > 1e-6) lech.push(`tổng SL đặt trên phiếu ${kv.tongSl}, bản đọc ra ${tong}`);
	}
	return lech.join("; ");
}

// PDF con chỉ gồm các trang của MỘT đơn (pdf-lib, chỉ tải khi gặp file Lotte nhiều đơn).
async function subPdfBase64(file, pages) {
	if (!window.PDFLib) await loadScript(PDFLIB_SRC);
	const key = `${file.name}_${file.size}`;
	let src = pdfLibCache.get(key);
	if (!src) {
		src = await window.PDFLib.PDFDocument.load(await docTep(file));
		pdfLibCache.set(key, src);
	}
	const out = await window.PDFLib.PDFDocument.create();
	const copied = await out.copyPages(src, pages.map((p) => p - 1));
	copied.forEach((pg) => out.addPage(pg));
	return out.saveAsBase64();
}

async function addPdfFile(file, name) {
	let doc = null;
	let first = "";
	try {
		doc = await pdfDoc(file);
		first = await pageText(doc, 1);
	} catch (e) {
		/* không đọc được chữ: gửi nguyên file như cũ, lỗi (nếu có) báo ở bước đọc */
	}
	if (isCoopText(first)) {
		const numPages = (doc && doc.numPages) || 1;
		for (let p = 1; p <= numPages; p++) {
			const displayName = numPages > 1 ? `${name} (Trang ${p}/${numPages})` : name;
			filesQueue.push({ file, pageNum: p, totalPages: numPages, displayName, isCoopmart: true });
			filesData[filesQueue.length - 1] = { displayName, status: "pending" };
		}
		return;
	}
	if (doc && isLotteText(first)) {
		const texts = [first];
		for (let p = 2; p <= doc.numPages; p++) texts.push(await pageText(doc, p));
		const ds = lotteDonTuTrang(texts);
		const motDon = ds.length === 1;
		ds.forEach((d, k) => {
			const trang = d.pages.length > 1
				? `trang ${d.pages[0]}–${d.pages[d.pages.length - 1]}`
				: `trang ${d.pages[0]}`;
			const displayName = motDon ? name : `${name} · ${d.slip || "đơn " + (k + 1)} (${trang})`;
			// Một đơn (kể cả dài nhiều trang): gửi nguyên file như trước — `pages: null`.
			filesQueue.push({
				file, pageNum: null, totalPages: motDon ? 1 : doc.numPages, pages: motDon ? null : d.pages,
				displayName, isCoopmart: false, lotte: { slip: d.slip, kyVong: d.kyVong },
			});
			filesData[filesQueue.length - 1] = { displayName, status: "pending" };
		});
		return;
	}
	filesQueue.push({ file, pageNum: null, totalPages: 1, displayName: name, isCoopmart: false });
	filesData[filesQueue.length - 1] = { displayName: name, status: "pending" };
}

function renderFilesList() {
	const card = document.getElementById("nd-files-card");
	const list = document.getElementById("nd-list");
	document.getElementById("nd-count").textContent = filesQueue.length;
	card.style.display = filesQueue.length ? "" : "none";
	list.innerHTML = "";
	filesQueue.forEach((info, index) => {
		const status = filesData[index]?.status || "pending";
		const div = document.createElement("div");
		div.className = `nd-file nd-${status}`;
		div.innerHTML = `<span class="nd-file-name">${escapeHtml(info.displayName)}</span>
			<span class="nd-file-status nd-st-${status}">${statusLabel(status, filesData[index])}</span>`;
		div.addEventListener("click", () => handleFileClick(index));
		list.appendChild(div);
	});
}

function statusLabel(status, data) {
	if (status === "completed") return "✅ Đã tạo đơn";
	if (status === "processing") return "⚙️ Đang xử lý";
	if (status === "error") return "❌ Lỗi";
	return data?.extractedData ? "⏳ Chờ tạo đơn" : "⏳ Chờ xử lý";
}

function updateFileStatus(index, status) {
	filesData[index].status = status;
	const items = document.querySelectorAll("#nd-list .nd-file");
	if (items[index]) {
		items[index].className = `nd-file nd-${status}`;
		const st = items[index].querySelector(".nd-file-status");
		st.className = `nd-file-status nd-st-${status}`;
		st.textContent = statusLabel(status, filesData[index]);
	}
}

function updateProcessAllBtn() {
	const btn = document.getElementById("nd-process-all");
	if (btn) btn.disabled = !filesQueue.some((_, i) => !filesData[i]?.invoiceName);
}

// ── Render 1 trang PDF → base64 PNG ──────────────────────────────────────────
async function renderPageBase64(file, pageNum) {
	const doc = await pdfDoc(file);
	const page = await doc.getPage(pageNum);
	const viewport = page.getViewport({ scale: 2.0 });
	const canvas = document.createElement("canvas");
	const ctx = canvas.getContext("2d");
	canvas.width = viewport.width;
	canvas.height = viewport.height;
	await page.render({ canvasContext: ctx, viewport }).promise;
	return canvas.toDataURL("image/png").split(",")[1];
}
function fileToBase64(file) {
	return new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.readAsDataURL(file);
		reader.onload = () => resolve(reader.result.split(",")[1]);
		reader.onerror = reject;
	});
}

// ── Click file → trích xuất → mở modal ───────────────────────────────────────
async function handleFileClick(index) {
	if (filesData[index]?.invoiceName) {
		window.open(`/app/sales-invoice/${encodeURIComponent(filesData[index].invoiceName)}`, "_blank");
		return;
	}
	currentFileIndex = index;
	currentReviewFile = filesQueue[index];
	updateFileStatus(index, "processing");
	try {
		if (!filesData[index].extractedData) {
			let b64, mime;
			if (currentReviewFile.pageNum !== null && currentReviewFile.totalPages > 1) {
				b64 = await renderPageBase64(currentReviewFile.file, currentReviewFile.pageNum);
				mime = "image/png";
			} else if (currentReviewFile.pages) {
				// Một đơn trong file Lotte nhiều đơn: chỉ gửi ĐÚNG các trang của đơn đó.
				b64 = await subPdfBase64(currentReviewFile.file, currentReviewFile.pages);
				mime = "application/pdf";
			} else {
				b64 = await fileToBase64(currentReviewFile.file);
				mime = "application/pdf";
			}
			filesData[index].extractedData = await call("vanchuyen.api.nhap_don.extract_order", {
				data_b64: b64,
				mime_type: mime,
			});
		}
		currentReviewData = filesData[index].extractedData;
		updateFileStatus(index, "pending");
		openReviewModal(currentReviewData);
	} catch (e) {
		updateFileStatus(index, "error");
		showToast(errText(e), "error");
		if (isAutoCreating) continueAutoCreate();
	}
}

// ── Nhận diện chuỗi: CHUẨN HOÁ, không so chuỗi cứng ──────────────────────────
//
// Gemini là mô hình đặt trên dịch vụ ngoài — Google đổi bản thì chữ nó trả về
// đổi theo, mã app thì đứng im. Trước đây mọi nhánh so `data.customer ===
// "Coopmart"` nguyên văn; mô hình trả "Co.opMart" (đúng y cách in trên phiếu,
// và CHÍNH LÀ chuỗi nằm trong prompt nhận diện) là nhánh Coopmart tắt ngóm,
// app âm thầm rơi về tra theo barcode, mã SKU Coopmart không bao giờ khớp —
// ra đúng "không tra cứu được mã" dù mã trên phiếu đúng.
//
// Giá trị trả về là TÊN CANONICAL, vì nó đi thẳng vào field `customer` của
// Sales Invoice (Link → Customer) chứ không chỉ để điều hướng.
// ── HAI VIỆC KHÁC NHAU, ĐỪNG GỘP LÀM MỘT ────────────────────────────────────
//
// (A) `canonCustomer` -> TÊN RECORD Customer, đi thẳng vào ô `customer`
//     (Link → Customer). Nó quyết định sổ công nợ và hạn thanh toán, nên phải
//     CHẶT: khớp đúng y khoá, không nhận ra thì giữ nguyên văn cho người sửa
//     và để Frappe báo không tìm thấy Customer — ồn ào còn hơn sai âm thầm.
//
// (B) `lookupTypeFor` -> CHỌN CỘT MÃ trên Item để tra. Việc này NỚI được, và
//     nên nới: chọn sai cột thì ra "không tìm thấy mã" kèm câu lỗi rõ ràng,
//     KHÔNG BAO GIỜ ra một mã số thuế sai. Nên nó khớp theo HỌ CHUỖI.
//
// ── HAI DỮ KIỆN ĐÃ XÁC MINH, ĐỪNG TRANH LUẬN LẠI ────────────────────────
//
// 1. MST người mua trên hoá đơn KHÔNG lấy từ Customer mà lấy từ ĐỊA CHỈ GIAO
//    HÀNG — docs/legacy/Fields.csv dòng 79:
//    `custom_mã_số_thuế ← shipping_address_name.custom_mã_số_thuế`.
//    Nên việc gộp hay không gộp banner ở (A) KHÔNG hề đụng tới số thuế.
// 2. Trên hệ thống có ĐÚNG MỘT Customer dùng chung cho cả Saigon Co.op (chủ
//    hệ thống xác nhận 08/10/2026). SOP mục 2.4 nói ~8 PHÁP NHÂN Co.op mỗi
//    bên gửi một bảng kê — đó là chuyện ĐỐI SOÁT THANH TOÁN, không phải là
//    số Customer record. Hai thứ khác nhau; lẫn chúng là chỗ đã làm hỏng một
//    lần (xem f4af77e).
//
// ⇒ Gộp mọi banner Saigon Co.op về "Coopmart" là ĐÚNG, khớp đúng master.
//
// Mọi banner của Saigon Co.op (Co.opmart / Co.opXtra / Co.op Food) cũng dùng
// CÙNG cột `custom_mã_coopmart` trên Item, nên (B) phải nhận hết. Trước đây
// hai việc dùng chung một bảng, nên bỏ một alias ở (A) là lặng lẽ làm (B) rơi
// về tra barcode — đúng con bug Coopmart vừa phải sửa.
//
// (B) vẫn khớp theo họ chuỗi dù (A) đã đủ: nó đỡ cho trường hợp ô Khách hàng
// bị gõ tay thành một tên lạ mang chữ "Co.op". Khi đó (A) giữ nguyên tên để
// Frappe báo không tìm thấy Customer — ồn ào, đúng ý — mà việc tra mã vẫn
// không rơi về barcode.
function _khoaTen(raw) {
	return String(raw || "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

// (A) — khớp ĐÚNG Y khoá.
const CHUOI_MAP = [
	["Coopmart", ["coopmart", "coop", "coopmartvn", "saigoncoop", "saigoncoopmart",
		"coopxtra", "coopextra", "coopfood"]],
	["Mega Market", ["megamarket", "mmmegamarket", "mm", "mmmega"]],
	["BigC", ["bigc", "bigcvietnam", "bigcvn", "gomarket", "go"]],
	["Lotte Mart", ["lottemart", "lotte"]],
	["Winmart", ["winmart", "wincommerce", "winmartplus", "vinmart"]],
	["EMART", ["emart", "thisoretail", "thiso"]],
	["BRG Retail", ["brgretail", "brg", "fujimart"]],
	["AEON", ["aeon", "aeonvietnam", "aeonvn", "aeonhcm"]],
];

// (B) — khớp theo HỌ CHUỖI, nhận cả tên pháp nhân dài mà kế toán gõ tay
// ("Co.opXtra Linh Trung", "TNHH MTV Co.opMart Hà Nội"…).
const HO_CHUOI = [
	["coopmart", ["coop"]],
	["megamarket", ["megamarket", "mmmega"]],
];

function canonCustomer(raw) {
	const k = _khoaTen(raw);
	if (!k) return "";
	for (const [ten, keys] of CHUOI_MAP) if (keys.includes(k)) return ten;
	return String(raw || "").trim(); // không nhận ra → giữ nguyên để người sửa
}

function lookupTypeFor(customer) {
	const k = _khoaTen(customer);
	for (const [lt, pats] of HO_CHUOI) if (pats.some((p) => k.includes(p))) return lt;
	return "barcode";
}

// Tên key trong JSON của Gemini cũng trôi theo bản mô hình. `custom_macop` và
// `mamm` là key app TỰ ĐẶT trong prompt, không phải từ thông dụng — đúng loại
// key mô hình dễ đổi cách gọi nhất (sang "sku_number", "sku", "macop"…).
// Key trôi ⇒ itemId rỗng ⇒ server bỏ qua hết dòng ⇒ cùng một câu lỗi.
const COOP_KEYS = ["custom_macop", "macop", "ma_coop", "ma_coopmart", "sku_number", "skunumber", "sku"];
const MM_KEYS = ["mamm", "custom_mamm", "ma_mm", "ma_san_pham_nguoi_mua", "buyer_item_code"];
const BARCODE_KEYS = ["barcode", "ma_vach", "article", "sale_cd", "unit_barcode"];

function pickKey(item, keys) {
	for (const k of keys) {
		const v = item[k];
		if (v !== undefined && v !== null && String(v).trim() !== "") return String(v).trim();
	}
	return "";
}

// ── Modal kiểm tra ───────────────────────────────────────────────────────────
function itemIdHeader(customer) {
	const lt = lookupTypeFor(canonCustomer(customer));
	if (lt === "coopmart") return "Mã Coopmart";
	if (lt === "megamarket") return "Mã MM";
	return "Barcode";
}

function normalizeItems(data) {
	const cust = canonCustomer(data.customer);
	const lookupType = lookupTypeFor(cust);
	const isCoop = lookupType === "coopmart";
	const isMM = lookupType === "megamarket";
	return (data.items || []).map((item) => {
		let uom = "Thùng";
		let qty = item.ou_qty || 0;
		let itemId = pickKey(item, BARCODE_KEYS) || pickKey(item, COOP_KEYS) || pickKey(item, MM_KEYS);
		if (isCoop) {
			itemId = pickKey(item, COOP_KEYS) || itemId;
			const q = parseFloat(item.ou_qty || 0);
			const qp = parseFloat(item.ou_qty_pcs || 0);
			if (Number.isInteger(q) && q > 0) {
				uom = "Thùng";
				qty = q;
			} else if (qp > 0) {
				uom = "Hộp";
				qty = qp;
			}
		} else if (isMM) {
			itemId = pickKey(item, MM_KEYS) || itemId;
			uom = "Hộp";
		} else if (cust === "Winmart") uom = "Hộp";
		else if (cust === "EMART") uom = "Thùng";
		else if (cust === "BRG Retail") uom = "Hộp";
		else if (cust === "AEON") uom = "Thùng";
		return { itemId, qty: qty || 1, uom, lookupType };
	});
}

function itemRowHtml(it, ph) {
	return `<tr>
		<td><input type="text" class="nd-it-id" value="${escapeHtml(it.itemId)}" placeholder="${escapeHtml(ph)}" data-lt="${escapeHtml(it.lookupType)}"></td>
		<td><input type="number" class="nd-it-qty" value="${escapeHtml(it.qty)}" min="1"></td>
		<td><input type="text" class="nd-it-uom" value="${escapeHtml(it.uom)}"></td>
		<td><button class="nd-rm" type="button">Xóa</button></td>
	</tr>`;
}

function openReviewModal(data) {
	const ph = itemIdHeader(data.customer);
	const items = normalizeItems(data);
	// Ô Khách hàng nhận TÊN CANONICAL, không phải chữ thô Gemini trả về: nó là
	// Link → Customer của Sales Invoice, và nó cũng quyết định kiểu tra mã.
	const custCanon = canonCustomer(data.customer);
	const thieuMa = items.filter((it) => !it.itemId).length;
	const canhBao = thieuMa
		? `<div class="nd-warn">⚠ ${thieuMa}/${items.length} dòng KHÔNG đọc được mã từ phiếu — kiểm lại mẫu phiếu hoặc điền tay trước khi tạo đơn.</div>`
		: "";
	// Lotte: đối chiếu với chữ trong chính file PDF (số dòng, mã, tổng SL đặt) —
	// đơn nhiều trang mà Gemini sót một dòng thì lộ ra ở đây, không lặng lẽ thành hóa đơn thiếu hàng.
	const lotte = currentReviewFile && currentReviewFile.lotte;
	const lech = doiChieuLotte(lotte && lotte.kyVong, items);
	const canhBaoLotte = lech
		? `<div class="nd-warn">⚠ Theo chữ trong PDF${lotte.slip ? ` (đơn ${escapeHtml(lotte.slip)})` : ""}: ${escapeHtml(lech)}. Kiểm lại trước khi tạo đơn.</div>`
		: "";
	const body = `
		${canhBao}${canhBaoLotte}
		<div class="nd-modal-form">
			<div class="vc-field"><label>Khách hàng *</label><input class="vc-input" id="nd-r-customer" value="${escapeHtml(custCanon)}"></div>
			<div class="vc-field"><label>Số PO *</label><input class="vc-input" id="nd-r-po" value="${escapeHtml(data.so_po || "")}"></div>
			<div class="vc-field"><label>Ngày PO</label><input class="vc-input" type="date" id="nd-r-podate" value="${escapeHtml(data.po_date || "")}"></div>
			<div class="vc-field"><label>Địa chỉ giao hàng</label><input class="vc-input" id="nd-r-deliver" value="${escapeHtml(data.delivered_to || "")}"></div>
		</div>
		<div class="vc-section-title" style="margin-top:.5rem">📦 Sản phẩm (<span id="nd-it-count">0</span>)</div>
		<div style="overflow-x:auto">
			<table class="nd-items">
				<thead><tr><th style="width:42%">${escapeHtml(ph)}</th><th style="width:20%">SL</th><th style="width:22%">ĐVT</th><th style="width:16%"></th></tr></thead>
				<tbody id="nd-it-body">${items.map((it) => itemRowHtml(it, ph)).join("")}</tbody>
			</table>
		</div>
		<button class="vc-btn-ghost vc-btn-block vc-mt-2" id="nd-add-item" type="button"><i class="fas fa-plus"></i> Thêm sản phẩm</button>`;
	const footer = `
		<button class="vc-btn-ghost" data-vc-close type="button">Hủy</button>
		<button class="vc-btn-ghost" id="nd-skip" type="button">⏭ Bỏ qua</button>
		<button class="vc-btn-primary" id="nd-auto" type="button"><i class="fas fa-bolt"></i> Tạo đơn loạt</button>
		<button class="vc-btn-success" id="nd-create" type="button"><i class="fas fa-check"></i> Tạo đơn</button>`;

	const content = showModal({ title: "📝 Kiểm tra đơn hàng", body, footer });
	if (!content) return;
	content.dataset.lech = lech ? "1" : "";
	const tbody = content.querySelector("#nd-it-body");
	const refreshCount = () => {
		content.querySelector("#nd-it-count").textContent = tbody.querySelectorAll("tr").length;
	};
	const bindRow = (tr) => tr.querySelector(".nd-rm").addEventListener("click", () => {
		tr.remove();
		refreshCount();
	});
	tbody.querySelectorAll("tr").forEach(bindRow);
	refreshCount();
	content.querySelector("#nd-add-item").addEventListener("click", () => {
		const tmp = document.createElement("tbody");
		tmp.innerHTML = itemRowHtml({ itemId: "", qty: 1, uom: "Thùng", lookupType: "barcode" }, ph);
		const tr = tmp.firstElementChild;
		tbody.appendChild(tr);
		bindRow(tr);
		refreshCount();
	});
	content.querySelector("#nd-skip").addEventListener("click", skipCurrentFile);
	content.querySelector("#nd-auto").addEventListener("click", startAutoCreate);
	content.querySelector("#nd-create").addEventListener("click", () => createInvoice(content));
}

function collectModal(content) {
	const customer = canonCustomer(content.querySelector("#nd-r-customer").value.trim());
	const header = {
		customer,
		so_po: content.querySelector("#nd-r-po").value.trim(),
		po_date: content.querySelector("#nd-r-podate").value || null,
		delivered_to: content.querySelector("#nd-r-deliver").value.trim(),
	};
	// Kiểu tra mã suy từ Ô KHÁCH HÀNG lúc bấm Tạo đơn, KHÔNG lấy `dataset.lt`
	// đóng băng lúc render. Trước đây sửa tay ô Khách hàng thành "Coopmart"
	// không hề làm các dòng đổi sang tra mã Coopmart — cách chữa hiển nhiên
	// nhất lại vô tác dụng, nên không ai lần ra được nguyên nhân.
	const lookupType = lookupTypeFor(customer);
	const items = [];
	content.querySelectorAll("#nd-it-body tr").forEach((tr) => {
		const itemId = tr.querySelector(".nd-it-id").value.trim();
		const qty = parseFloat(tr.querySelector(".nd-it-qty").value) || 0;
		const uom = tr.querySelector(".nd-it-uom").value.trim();
		if (itemId && qty > 0) items.push({ itemId, qty, uom, lookupType });
	});
	return { header, items };
}

// ── Tạo đơn ──────────────────────────────────────────────────────────────────
async function createInvoice(content) {
	const btn = content.querySelector("#nd-create");
	const { header, items } = collectModal(content);
	if (!header.customer || !header.so_po) {
		showToast("Nhập đủ Khách hàng và Số PO", "error");
		return;
	}
	if (!items.length) {
		showToast("Chưa có sản phẩm hợp lệ", "error");
		return;
	}
	if (!header.delivered_to && !window.confirm("⚠️ Đơn không có địa chỉ giao hàng. Vẫn tạo?")) return;

	btn.disabled = true;
	const orig = btn.innerHTML;
	btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Đang tạo...';
	try {
		const res = await call("vanchuyen.api.nhap_don.create_sales_invoice", {
			header: JSON.stringify(header),
			items: JSON.stringify(items),
		});
		if (res.missing && res.missing.length) {
			// In ra ĐÚNG mã bị bỏ — "Bỏ qua N mã" không cho ai lần ra mã nào.
			showToast(
				`Bỏ qua ${res.missing.length} mã không tìm thấy: ${res.missing.slice(0, 5).join(", ")}` +
					(res.missing.length > 5 ? "…" : ""),
				"warning"
			);
		}
		// Thiếu khối người mua là việc PHẢI làm trước khi ghi sổ, không phải
		// thông báo cho vui: ghi sổ rồi thì Frappe không fetch lại 6 ô đó nữa
		// (đều không có allow_on_submit) nên cách duy nhất là HỦY hóa đơn — mà
		// hủy một hóa đơn đã đẩy MISA có thể sinh hóa đơn thứ hai cho một lần
		// bán. Vì vậy nó đi vào THẺ KẾT QUẢ (ở lại trên màn hình) chứ không chỉ
		// là một toast trôi qua sau 3 giây.
		if ((res.thieu_nguoi_mua && res.thieu_nguoi_mua.length) || res.canh_bao_dia_chi) {
			showToast("⚠ Thiếu thông tin người mua — mở hóa đơn chọn Địa chỉ giao hàng trước khi ghi sổ", "error");
		}
		filesData[currentFileIndex].invoiceName = res.name;
		filesData[currentFileIndex].status = "completed";
		updateFileStatus(currentFileIndex, "completed");
		updateProcessAllBtn();
		addResult(currentReviewFile.displayName, res.name, res.created, true, res);
		showToast(`Đã tạo ${res.name}`, "success");
		if (isAutoCreating) {
			await continueAutoCreate();
		} else {
			closeModal();
		}
	} catch (e) {
		showToast(errText(e), "error");
		if (isAutoCreating) {
			if (window.confirm(`Lỗi: ${errText(e)}\n\nBỏ qua đơn này và tiếp tục?`)) {
				skipCurrentFile();
			} else {
				isAutoCreating = false;
				closeModal();
			}
		}
	} finally {
		btn.disabled = false;
		btn.innerHTML = orig;
	}
}

function skipCurrentFile() {
	filesData[currentFileIndex].status = "pending";
	updateFileStatus(currentFileIndex, "pending");
	showToast("Đã bỏ qua đơn này", "info");
	if (isAutoCreating) continueAutoCreate();
	else closeModal();
}

async function startAutoCreate() {
	isAutoCreating = true;
	showToast("🚀 Bắt đầu tạo đơn loạt...", "info");
	const content = document.querySelector("#vc-modal-mount .vc-modal-content");
	if (content) await createInvoice(content);
}

async function continueAutoCreate() {
	if (!isAutoCreating) return;
	const next = filesQueue.findIndex((_, i) => filesData[i]?.extractedData && !filesData[i]?.invoiceName);
	if (next === -1) {
		showToast("✅ Đã tạo xong tất cả đơn đã đọc!", "success");
		isAutoCreating = false;
		closeModal();
		return;
	}
	currentFileIndex = next;
	currentReviewFile = filesQueue[next];
	currentReviewData = filesData[next].extractedData;
	openReviewModal(currentReviewData);
	await new Promise((r) => setTimeout(r, 300));
	const content = document.querySelector("#vc-modal-mount .vc-modal-content");
	// Đơn lệch với chữ trong PDF: DỪNG loạt ở đây cho người xem — tạo loạt là
	// không ai nhìn modal, cảnh báo sẽ trôi qua thành hóa đơn thiếu/thừa hàng.
	if (content && content.dataset.lech === "1") {
		isAutoCreating = false;
		showToast("⏸ Dừng tạo loạt: đơn này lệch với PDF — kiểm lại, rồi bấm Tạo đơn hoặc Tạo đơn loạt để đi tiếp", "warning");
		return;
	}
	if (content) await createInvoice(content);
}

// ── Xử lý tất cả (đọc lần lượt) ──────────────────────────────────────────────
async function processAll() {
	const pending = filesQueue.some((_, i) => !filesData[i]?.invoiceName);
	if (!pending) {
		showToast("Không có đơn nào cần xử lý", "info");
		return;
	}
	for (let i = 0; i < filesQueue.length; i++) {
		if (filesData[i]?.invoiceName) continue;
		await handleFileClick(i);
		await new Promise((r) => setTimeout(r, 800));
	}
}

// ── Kết quả ──────────────────────────────────────────────────────────────────
function addResult(fileName, invoiceName, itemsCount, ok, res) {
	const card = document.getElementById("nd-results-card");
	const grid = document.getElementById("nd-results");
	card.style.display = "";
	const div = document.createElement("div");
	div.className = `nd-result ${ok ? "ok" : "err"}`;
	// Việc còn phải làm trên hóa đơn nháp — Ở LẠI trên màn hình, không trôi như
	// toast. Phải làm TRƯỚC khi ghi sổ: sau submit, sáu ô người mua không được
	// fetch lại nữa nên chỉ còn đường hủy hóa đơn.
	let viec = "";
	if (ok && res) {
		const d = [];
		if (res.canh_bao_dia_chi) d.push(escapeHtml(res.canh_bao_dia_chi));
		if (res.thieu_nguoi_mua && res.thieu_nguoi_mua.length) {
			d.push(`Hóa đơn chưa có: <b>${escapeHtml(res.thieu_nguoi_mua.join(", "))}</b>. ` +
				"Mở hóa đơn, chọn <b>Địa chỉ giao hàng</b> rồi mới ghi sổ — " +
				"ghi sổ xong thì phải hủy hóa đơn mới sửa được ô này.");
		}
		if (d.length) viec = `<div class="nd-warn vc-mt-1">⚠ ${d.join("<br>")}</div>`;
	}
	div.innerHTML = ok
		? `<div style="font-weight:600">📄 ${escapeHtml(fileName)}</div>
			<div class="vc-mt-1" style="font-size:.85rem">✅ ${itemsCount} sản phẩm ·
			<a href="/app/sales-invoice/${encodeURIComponent(invoiceName)}" target="_blank">Xem ${escapeHtml(invoiceName)} →</a></div>${viec}`
		: `<div style="font-weight:600">📄 ${escapeHtml(fileName)}</div>
			<div class="vc-mt-1" style="font-size:.85rem;color:#ef4444">❌ Tạo đơn thất bại</div>`;
	grid.appendChild(div);
}
