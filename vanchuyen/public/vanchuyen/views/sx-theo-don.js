// #/sx-theo-don — SẢN XUẤT THEO ĐƠN (Điều hành).
// Cộng mặt hàng của các đơn NHÁP đã tick "Cộng đơn" (custom_cộng_đơn) — theo ngày, theo
// khách hàng, hoặc theo các đơn chọn — rồi xuất Excel / in phiếu đưa tổ sản xuất.
// Server (api/sx_theo_don.py) chỉ đưa dữ liệu; việc cộng làm ở đây để đổi kiểu cộng hay
// tick đơn là thấy ngay, không gọi lại server.
import { call, errText } from "../lib/api.js";
import { skeleton } from "../lib/dom.js";
import { escapeHtml, formatDate, formatNumber } from "../lib/format.js";
import { showToast } from "../components/toast.js";

// Cùng thư viện, cùng bản với Excel của màn Điều hành.
const XLSX_SRC = "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js";

const CHE_DO = [
	["ngay", "Theo ngày"],
	["khach", "Theo khách hàng"],
	["chon", "Theo đơn chọn"],
];

let ROOT = null;
const KHOA_MOT_TRANG = "vc_sx_mot_trang";
const S = { tu: "", den: "", orders: [], chon: new Set(), cheDo: "ngay", biCat: false, gioiHan: 0, luot: 0 };

// ── Cộng hàng (hàm thuần — bộ kiểm gọi thẳng) ────────────────────────────────

// Khoá ĐVT: bỏ dấu, hạ chữ — "Hộp" (NFC hay NFD), "hộp ", "HỘP" đều ra "hop".
function khoaDvt(u) {
	return String(u || "")
		.normalize("NFD")
		.replace(/[̀-ͯ]/g, "")
		.replace(/[đĐ]/g, "d")
		.trim()
		.toLowerCase();
}

function lamTron(n) {
	return Math.round((Number(n) || 0) * 1000) / 1000;
}

// Cộng dòng hàng của các đơn theo MẶT HÀNG — CÙNG LUẬT "Đơn tổng" ở màn Điều hành
// (dieu-phoi.js, exportCombinedExcel) để hai nơi ra cùng con số:
//   ĐVT Hộp           → cộng vào hộp;
//   ĐVT Thùng / trống → phần nguyên là thùng, phần lẻ × quy cách → hộp;
//   cộng xong, hộp đủ một thùng (theo quy cách) thì quy lên thùng.
// HAI CHỖ cố ý KHÁC Đơn tổng, vì với sản xuất cái sai là làm thừa/thiếu hàng thật:
//   * ĐVT khác (Cái, Gói…): Đơn tổng lấy phần nguyên làm THÙNG (120 cái thành 120 thùng).
//     Ở đây giữ riêng, ghi đúng số và ĐVT ở cột "ĐVT khác".
//   * Thùng lẻ mà mặt hàng chưa có quy cách: Đơn tổng bỏ mất phần lẻ. Ở đây giữ ở thùng (2,5).
function congHang(orders) {
	const map = new Map();
	for (const o of orders || []) {
		for (const it of o.items || []) {
			const key = it.item_code || it.item_name || "";
			let p = map.get(key);
			if (!p) {
				p = { item_code: it.item_code || "", item_name: it.item_name || "", quycach: 0, thung: 0, hop: 0, khac: {}, dat: {} };
				map.set(key, p);
			}
			if (!p.quycach) p.quycach = Number(it.quycach) || 0;
			const qty = Number(it.qty) || 0;
			const k = khoaDvt(it.uom);
			// SL đặt theo ĐVT gốc (đối chiếu với hóa đơn): Hộp / Thùng viết MỘT kiểu dù trên đơn gõ
			// "HỘP", " hộp " hay NFD; ĐVT trống tính như Thùng; ĐVT khác giữ tên (NFC).
			const dvt = k === "hop" ? "Hộp" : k === "thung" || k === "" ? "Thùng" : String(it.uom).trim().normalize("NFC");
			p.dat[dvt] = (p.dat[dvt] || 0) + qty;
			if (k === "hop") {
				p.hop += qty;
			} else if (k === "thung" || k === "") {
				const nguyen = Math.floor(qty);
				const le = qty - nguyen;
				p.thung += nguyen;
				if (le > 1e-9) {
					if (p.quycach > 0) p.hop += Math.round(le * p.quycach);
					else p.thung += le;
				}
			} else {
				p.khac[dvt] = (p.khac[dvt] || 0) + qty;
			}
		}
	}
	const rows = [...map.values()];
	const tong = { thung: 0, hop: 0, tongHop: 0, khac: {} };
	for (const p of rows) {
		if (p.quycach > 0 && p.hop >= p.quycach) {
			p.thung += Math.floor(p.hop / p.quycach);
			p.hop = p.hop % p.quycach;
		}
		p.thung = lamTron(p.thung);
		p.hop = lamTron(p.hop);
		for (const u of Object.keys(p.dat)) p.dat[u] = lamTron(p.dat[u]);
		p.tongHop = p.quycach > 0 ? lamTron(p.thung * p.quycach + p.hop) : null;
		tong.thung += p.thung;
		tong.hop += p.hop;
		tong.tongHop += p.tongHop || 0;
		for (const [u, q] of Object.entries(p.khac)) tong.khac[u] = (tong.khac[u] || 0) + q;
	}
	tong.thung = lamTron(tong.thung);
	tong.hop = lamTron(tong.hop);
	tong.tongHop = lamTron(tong.tongHop);
	rows.sort((a, b) => a.item_name.localeCompare(b.item_name, "vi") || a.item_code.localeCompare(b.item_code));
	return { rows, tong, soDon: (orders || []).length };
}

function khacText(khac) {
	return Object.entries(khac || {})
		.map(([u, q]) => `${formatNumber(q, 3)} ${u}`)
		.join(" + ");
}

// Gom đơn theo kiểu cộng. "Theo ngày" / "Theo khách hàng" cộng TẤT CẢ đơn đang hiện;
// "Theo đơn chọn" chỉ cộng các đơn đã tick — một nhóm.
function nhomDon(orders, cheDo, chon) {
	if (cheDo === "chon") {
		const ds = (orders || []).filter((o) => chon.has(o.name));
		return ds.length ? [{ key: "chon", nhan: `Các đơn đã chọn`, orders: ds, cong: congHang(ds) }] : [];
	}
	const by = new Map();
	for (const o of orders || []) {
		const key = cheDo === "ngay" ? o.posting_date || "" : o.customer || "";
		if (!by.has(key)) {
			const nhan = cheDo === "ngay"
				? (key ? `Ngày ${formatDate(key)}` : "(không có ngày)")
				: o.customer_name || o.customer || "(không có khách)";
			by.set(key, { key, nhan, orders: [] });
		}
		by.get(key).orders.push(o);
	}
	const ds = [...by.values()];
	if (cheDo === "ngay") ds.sort((a, b) => a.key.localeCompare(b.key));
	else ds.sort((a, b) => a.nhan.localeCompare(b.nhan, "vi"));
	ds.forEach((g) => {
		g.cong = congHang(g.orders);
	});
	return ds;
}

// Tổng cộng khi có từ 2 nhóm trở lên (một nhóm thì chính nó là tổng).
function tongCong(nhom) {
	if (nhom.length < 2) return null;
	const ds = nhom.flatMap((g) => g.orders);
	return { key: "tong", nhan: "TỔNG CỘNG", orders: ds, cong: congHang(ds) };
}

function nhanCheDo(cheDo) {
	return (CHE_DO.find((x) => x[0] === cheDo) || ["", ""])[1];
}

// ── Phiếu in (hàm thuần) ──────────────────────────────────────────────────────
const PRINT_CSS = `*{box-sizing:border-box}body{font-family:Arial,"Helvetica Neue",sans-serif;color:#000;margin:0;font-size:11pt}
h1{text-align:center;font-size:15pt;margin:0 0 2px}.co{text-align:center;font-weight:bold;font-size:10pt}
.meta{text-align:center;font-size:9.5pt;margin:2px 0 10px}h2{font-size:11.5pt;margin:12px 0 4px}
table{width:100%;border-collapse:collapse;margin-bottom:4px;page-break-inside:auto}tr{page-break-inside:avoid}
th,td{border:0.5pt solid #000;padding:3px 5px;font-size:9.5pt;vertical-align:middle}
th{background:#eee;text-align:center}td.c{text-align:center}td.n{text-align:right}tr.tot td{font-weight:bold}
.don{font-size:8.5pt}.don td{padding:2px 4px}.ky{display:flex;justify-content:space-around;margin-top:22px;text-align:center;font-weight:bold}
.ky div div{font-weight:normal;font-style:italic;font-size:9pt}
.ct{break-inside:avoid;page-break-inside:avoid;margin-top:10px;padding-top:6px;border-top:1px dashed #000}
.meta+.ct{border-top:none;margin-top:0;padding-top:0}.ct-hd{font-size:10.5pt;margin-bottom:2px}
.ct-kh{font-size:9.5pt;margin-bottom:4px}.ct-rong{font-style:italic;font-size:9.5pt}.ct-tong{margin-top:12px;font-weight:bold;font-size:10pt}
.mot-trang .ct+.ct{break-before:page;page-break-before:always;border-top:none;margin-top:0;padding-top:0}
@page{size:A4 portrait;margin:10mm}`;

// Bảng cộng theo mặt hàng. coDat: thêm cột "SL đặt" (số lượng + ĐVT gốc trên hóa đơn) — dùng ở
// chi tiết từng đơn để đối chiếu với hóa đơn.
function bangCong(cong, coDat = false) {
	const coKhac = cong.rows.some((p) => Object.keys(p.khac).length);
	const th = ["STT", "Mã hàng", "Tên sản phẩm", "Quy cách"].concat(coDat ? ["SL đặt"] : [], ["Số thùng", "Lẻ (hộp)", "Tổng hộp"],
		coKhac ? ["ĐVT khác"] : []);
	const body = cong.rows
		.map((p, i) => `<tr><td class="c">${i + 1}</td><td>${escapeHtml(p.item_code)}</td><td>${escapeHtml(p.item_name)}</td>
			<td class="c">${p.quycach ? escapeHtml(p.quycach) : ""}</td>${coDat ? `<td class="n">${escapeHtml(khacText(p.dat))}</td>` : ""}
			<td class="n">${formatNumber(p.thung, 3)}</td>
			<td class="n">${p.hop ? formatNumber(p.hop, 3) : ""}</td><td class="n">${p.tongHop === null ? "" : formatNumber(p.tongHop, 3)}</td>
			${coKhac ? `<td>${escapeHtml(khacText(p.khac))}</td>` : ""}</tr>`)
		.join("");
	const t = cong.tong;
	const foot = `<tr class="tot"><td></td><td></td><td>Cộng</td><td></td>${coDat ? "<td></td>" : ""}<td class="n">${formatNumber(t.thung, 3)}</td>
		<td class="n">${formatNumber(t.hop, 3)}</td><td class="n">${formatNumber(t.tongHop, 3)}</td>
		${coKhac ? `<td>${escapeHtml(khacText(t.khac))}</td>` : ""}</tr>`;
	return `<table><thead><tr>${th.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body}${foot}</tbody></table>`;
}

function phieuHtml(nhom, tong, meta) {
	const congTy = [...new Set(nhom.flatMap((g) => g.orders.map((o) => o.company)).filter(Boolean))];
	const phan = nhom
		.map((g) => `<h2>${escapeHtml(g.nhan)} · ${g.cong.soDon} đơn</h2>${bangCong(g.cong)}`)
		.concat(tong ? [`<h2>${escapeHtml(tong.nhan)} · ${tong.cong.soDon} đơn</h2>${bangCong(tong.cong)}`] : [])
		.join("");
	const don = nhom.flatMap((g) => g.orders);
	const dsDon = `<h2>Danh sách đơn đã cộng (${don.length})</h2><table class="don"><thead><tr><th>STT</th><th>Ngày</th>
		<th>Khách hàng</th><th>Số PO</th><th>Nơi giao</th><th>Mã đơn</th></tr></thead><tbody>${don
		.map((o, i) => `<tr><td class="c">${i + 1}</td><td class="c">${escapeHtml(formatDate(o.posting_date))}</td>
			<td>${escapeHtml(o.customer_name || o.customer)}</td><td>${escapeHtml(o.po)}</td><td>${escapeHtml(o.noi_giao)}</td>
			<td>${escapeHtml(o.name)}</td></tr>`)
		.join("")}</tbody></table>`;
	return `<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Phiếu sản xuất theo đơn</title>
		<style>${PRINT_CSS}</style></head><body>
		${congTy.length === 1 ? `<div class="co">${escapeHtml(congTy[0])}</div>` : ""}
		<h1>PHIẾU SẢN XUẤT THEO ĐƠN</h1>
		<div class="meta">${escapeHtml(meta.cheDo)} · ${don.length} đơn · In lúc ${escapeHtml(meta.luc)}</div>
		${phan}${dsDon}
		<div class="ky"><div>Người lập phiếu<div>(Ký, ghi rõ họ tên)</div></div><div>Phụ trách sản xuất<div>(Ký, ghi rõ họ tên)</div></div></div>
		</body></html>`;
}

// Chi tiết TỪNG ĐƠN đã cộng vào phiếu tổng — đúng các đơn đó, theo thứ tự nhóm của kiểu cộng.
// Mỗi đơn một khối: mã, ngày, PO, khách, nơi giao, bảng mặt hàng (SL đặt theo ĐVT gốc → số
// thùng / lẻ hộp CÙNG LUẬT phiếu tổng). motTrang: mỗi đơn sang trang mới (kèm theo hàng từng đơn);
// không thì in liền, khối đơn không bị cắt ngang trang, kẻ đứt giữa các đơn.
function chiTietHtml(nhom, meta, motTrang) {
	const cacDon = nhom.flatMap((g) => g.orders);
	const congTy = [...new Set(cacDon.map((o) => o.company).filter(Boolean))];
	const khoi = cacDon
		.map((o, i) => {
			const c = congHang([o]);
			return `<div class="ct">
			<div class="ct-hd"><b>Đơn ${i + 1}/${cacDon.length} · ${escapeHtml(o.name)}</b>${
				o.posting_date ? ` · Ngày ${escapeHtml(formatDate(o.posting_date))}` : ""}${o.po ? ` · Số PO: <b>${escapeHtml(o.po)}</b>` : ""}</div>
			<div class="ct-kh">Khách hàng: <b>${escapeHtml(o.customer_name || o.customer)}</b>${
				o.noi_giao ? ` · Nơi giao: ${escapeHtml(o.noi_giao)}` : ""}</div>
			${c.rows.length ? bangCong(c, true) : `<div class="ct-rong">(Đơn chưa có dòng hàng)</div>`}</div>`;
		})
		.join("");
	// Dòng cuối = phiếu tổng: hộp lẻ CÙNG mặt hàng của nhiều đơn đủ thùng thì đã quy lên thùng, nên
	// có thể khác phép cộng tay các dòng "Cộng" ở trên; "hộp quy đổi" thì luôn bằng tổng các đơn.
	const t = congHang(cacDon).tong;
	const cuoi = `<div class="ct-tong">Cộng ${cacDon.length} đơn (như phiếu tổng, hộp lẻ đủ thùng đã quy lên thùng): ${formatNumber(t.thung, 3)} thùng${
		t.hop ? ` + ${formatNumber(t.hop, 3)} hộp lẻ` : ""} · ${formatNumber(t.tongHop, 3)} hộp quy đổi${
		Object.keys(t.khac).length ? ` · ${escapeHtml(khacText(t.khac))}` : ""}</div>`;
	return `<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Chi tiết từng đơn</title>
		<style>${PRINT_CSS}</style></head><body${motTrang ? ' class="mot-trang"' : ""}>
		${congTy.length === 1 ? `<div class="co">${escapeHtml(congTy[0])}</div>` : ""}
		<h1>CHI TIẾT TỪNG ĐƠN</h1>
		<div class="meta">${escapeHtml(meta.cheDo)} · ${cacDon.length} đơn · In lúc ${escapeHtml(meta.luc)}</div>
		${khoi}${cuoi}
		</body></html>`;
}

// ── Excel (hàm thuần dựng mảng; trang chỉ việc ghi) ──────────────────────────
function excelSheets(nhom, tong, meta) {
	const head = ["STT", "Mã hàng", "Tên sản phẩm", "Quy cách (hộp/thùng)", "Số thùng", "Lẻ (hộp)", "Tổng hộp", "ĐVT khác"];
	const cong = [["PHIẾU SẢN XUẤT THEO ĐƠN"], [meta.cheDo, "", "", "", "Xuất lúc", meta.luc], []];
	for (const g of nhom.concat(tong ? [tong] : [])) {
		cong.push([`${g.nhan} · ${g.cong.soDon} đơn`]);
		cong.push(head);
		g.cong.rows.forEach((p, i) => cong.push([i + 1, p.item_code, p.item_name, p.quycach || "", p.thung, p.hop,
			p.tongHop === null ? "" : p.tongHop, khacText(p.khac)]));
		const t = g.cong.tong;
		cong.push(["", "", "Cộng", "", t.thung, t.hop, t.tongHop, khacText(t.khac)]);
		cong.push([]);
	}
	const don = nhom.flatMap((g) => g.orders);
	const dsDon = [["STT", "Ngày", "Khách hàng", "Số PO", "Nơi giao", "Mã đơn"]].concat(
		don.map((o, i) => [i + 1, formatDate(o.posting_date), o.customer_name || o.customer, o.po, o.noi_giao, o.name]));
	const chiTiet = [["Ngày", "Khách hàng", "Số PO", "Mã đơn", "Mã hàng", "Tên sản phẩm", "ĐVT", "Số lượng"]];
	don.forEach((o) => (o.items || []).forEach((it) => chiTiet.push([formatDate(o.posting_date),
		o.customer_name || o.customer, o.po, o.name, it.item_code, it.item_name, it.uom, Number(it.qty) || 0])));
	return [["Cộng hàng", cong], ["Danh sách đơn", dsDon], ["Chi tiết theo đơn", chiTiet]];
}

// ── Màn hình ─────────────────────────────────────────────────────────────────
const CSS_TEXT = `
.sx-toolbar { display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; justify-content:space-between; margin-bottom:.75rem; }
.sx-actions { display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; }
.sx-mot-trang { display:inline-flex; align-items:center; gap:.35rem; font-size:.82rem; color:var(--vc-text-2,#475569); cursor:pointer; }
.sx-kpi { font-size:.85rem; color:var(--vc-text-2,#475569); margin:.25rem 0 .75rem; }
.sx-nhom { margin-bottom:1rem; }
.sx-nhom-title { font-weight:700; margin:.6rem 0 .35rem; }
.sx-tot td { font-weight:700; background:var(--vc-surface-2,#f8fafc); }
.sx-num { text-align:right; white-space:nowrap; }
.sx-note { font-size:.82rem; padding:.5rem .7rem; border-radius:10px; background:rgba(245,158,11,.1); color:#92400e; margin-bottom:.6rem; }
.sx-check { width:18px; height:18px; cursor:pointer; }
@media (max-width: 767px) { .sx-num { text-align:right; } .sx-tot td:empty { display:none; } }
/* iPhone dưới iOS 14.5: gap của khung flex không chạy, thay bằng lề (xem cuối shell.css) */
@supports not (margin-inline: 0) {
  .sx-toolbar { margin-right:-.5rem; margin-bottom:.25rem; }
  .sx-toolbar > *, .sx-actions > * { margin-right:.5rem !important; margin-bottom:.5rem !important; }   /* !important: tiêu đề viết thẳng margin:0 */
  .sx-toolbar > .vc-chip-group, .sx-toolbar > .sx-actions { margin-right:0 !important; margin-bottom:0 !important; }   /* ô con của chúng đã có lề */
  .sx-mot-trang > input { margin-right:.35rem; }
}
`;

function injectCss() {
	if (document.getElementById("sx-styles")) return;
	const s = document.createElement("style");
	s.id = "sx-styles";
	s.textContent = CSS_TEXT;
	document.head.appendChild(s);
}

export async function render({ container }) {
	injectCss();
	ROOT = container;
	container.innerHTML = `
		<div class="vc-view-banner">
			<div>
				<div class="vc-view-banner-title">SX theo đơn</div>
				<div class="vc-view-banner-subtitle">Cộng hàng các đơn NHÁP đã tick “Cộng đơn” để đưa sản xuất</div>
			</div>
			<div class="vc-view-banner-badge"><i class="fas fa-industry"></i></div>
		</div>
		<div class="vc-filters vc-mb-3">
			<input class="vc-input" type="date" id="sx-tu" title="Từ ngày (ngày đơn)" />
			<input class="vc-input" type="date" id="sx-den" title="Đến ngày (ngày đơn)" />
			<button class="vc-btn-ghost" id="sx-tai" type="button"><i class="fas fa-rotate"></i> Tải lại</button>
		</div>
		<div class="vc-card vc-mb-3">
			<div class="sx-toolbar">
				<div class="vc-section-title" style="margin:0">📋 Đơn nháp đã tick “Cộng đơn” (<span id="sx-n">0</span>)</div>
				<button class="vc-btn-ghost" id="sx-chon-het" type="button">Chọn tất cả</button>
			</div>
			<div id="sx-kpi" class="sx-kpi"></div>
			<div id="sx-ds">${skeleton(60, 3)}</div>
		</div>
		<div class="vc-card">
			<div class="sx-toolbar">
				<div class="vc-chip-group" id="sx-che-do"></div>
				<div class="sx-actions">
					<button class="vc-btn-primary" id="sx-excel" type="button"><i class="fas fa-file-excel"></i> Xuất Excel</button>
					<button class="vc-btn-ghost" id="sx-in" type="button"><i class="fas fa-print"></i> In phiếu tổng</button>
					<button class="vc-btn-ghost" id="sx-in-ct" type="button"><i class="fas fa-list-ol"></i> In chi tiết đơn</button>
					<label class="sx-mot-trang" title="In chi tiết đơn: mỗi đơn sang một trang mới">
						<input type="checkbox" id="sx-mot-trang" /> Mỗi đơn 1 trang</label>
				</div>
			</div>
			<div id="sx-cong"></div>
		</div>`;
	document.getElementById("sx-tai").addEventListener("click", load);
	document.getElementById("sx-tu").addEventListener("change", load);
	document.getElementById("sx-den").addEventListener("change", load);
	document.getElementById("sx-chon-het").addEventListener("click", chonHet);
	document.getElementById("sx-excel").addEventListener("click", xuatExcel);
	document.getElementById("sx-in").addEventListener("click", inPhieu);
	document.getElementById("sx-in-ct").addEventListener("click", inChiTiet);
	// "Mỗi đơn 1 trang" nhớ theo từng máy; trình duyệt chặn lưu trữ thì mặc định in liền.
	const motTrang = document.getElementById("sx-mot-trang");
	try {
		motTrang.checked = localStorage.getItem(KHOA_MOT_TRANG) === "1";
	} catch (e) {
		/* chặn lưu trữ */
	}
	motTrang.addEventListener("change", () => {
		try {
			localStorage.setItem(KHOA_MOT_TRANG, motTrang.checked ? "1" : "0");
		} catch (e) {
			/* không nhớ được thì thôi */
		}
	});
	await load();
}

async function load() {
	S.tu = document.getElementById("sx-tu").value || "";
	S.den = document.getElementById("sx-den").value || "";
	const box = document.getElementById("sx-ds");
	box.innerHTML = skeleton(60, 3);
	// Đổi ngày liên tiếp / rời màn khi đang tải: chỉ lượt tải MỚI NHẤT, và chỉ khi màn còn trên
	// trang, mới được vẽ — không để kết quả cũ đè kết quả mới hay vẽ vào màn đã đóng.
	const luot = ++S.luot;
	const conHieuLuc = () => luot === S.luot && box.isConnected;
	let res;
	try {
		res = await call("vanchuyen.api.sx_theo_don.get_don_cong", { tu_ngay: S.tu || undefined, den_ngay: S.den || undefined });
	} catch (e) {
		if (!conHieuLuc()) return;
		S.orders = [];
		box.innerHTML = `<div class="vc-empty"><div class="vc-empty-icon">⚠️</div><div class="vc-empty-title">Không tải được</div>
			<p class="vc-text-muted">${escapeHtml(errText(e))}</p></div>`;
		document.getElementById("sx-cong").innerHTML = "";
		document.getElementById("sx-n").textContent = "0";
		document.getElementById("sx-kpi").innerHTML = "";
		return;
	}
	if (!conHieuLuc()) return;
	S.orders = (res && res.orders) || [];
	S.biCat = !!(res && res.bi_cat);
	S.gioiHan = (res && res.gioi_han) || 0;
	// Giữ các đơn đã tick nếu vẫn còn trong danh sách mới.
	const con = new Set(S.orders.map((o) => o.name));
	S.chon = new Set([...S.chon].filter((n) => con.has(n)));
	veDanhSach();
	veCong();
}

function veDanhSach() {
	document.getElementById("sx-n").textContent = S.orders.length;
	const box = document.getElementById("sx-ds");
	const all = congHang(S.orders);
	document.getElementById("sx-kpi").innerHTML = S.orders.length
		? `${S.orders.length} đơn · ${all.rows.length} mặt hàng · ${formatNumber(all.tong.thung, 3)} thùng` +
			(all.tong.hop ? ` + ${formatNumber(all.tong.hop, 3)} hộp lẻ` : "") +
			(S.biCat ? ` <span class="vc-text-danger">· chỉ hiện ${S.gioiHan} đơn đầu — lọc theo ngày để cộng đủ</span>` : "")
		: "";
	if (!S.orders.length) {
		box.innerHTML = `<div class="vc-empty"><div class="vc-empty-icon">📭</div>
			<div class="vc-empty-title">Không có đơn nháp nào được tick “Cộng đơn”${S.tu || S.den ? " trong khoảng ngày này" : ""}</div>
			<p class="vc-text-muted">Tick ô “Cộng đơn” trên hóa đơn nháp cần đưa sản xuất.</p></div>`;
		return;
	}
	const rows = S.orders.map((o) => {
		const t = congHang([o]).tong;
		return `<tr>
			<td data-label="Chọn"><input type="checkbox" class="sx-check" data-n="${escapeHtml(o.name)}" ${S.chon.has(o.name) ? "checked" : ""}></td>
			<td data-label="Ngày">${escapeHtml(formatDate(o.posting_date))}</td>
			<td data-label="Khách hàng">${escapeHtml(o.customer_name || o.customer)}</td>
			<td data-label="Số PO">${escapeHtml(o.po)}</td>
			<td data-label="Nơi giao">${escapeHtml(o.noi_giao)}</td>
			<td data-label="Thùng" class="sx-num">${formatNumber(t.thung, 3)}${t.hop ? ` + ${formatNumber(t.hop, 3)} hộp` : ""}${
				Object.keys(t.khac).length ? ` + ${escapeHtml(khacText(t.khac))}` : ""}</td>
			<td data-label="Đơn"><a href="/app/sales-invoice/${encodeURIComponent(o.name)}" target="_blank" rel="noopener">${escapeHtml(o.name)}</a></td>
		</tr>`;
	});
	box.innerHTML = `<div style="overflow-x:auto"><table class="vc-table"><thead><tr>
		<th style="width:42px"></th><th>Ngày</th><th>Khách hàng</th><th>Số PO</th><th>Nơi giao</th><th class="sx-num">Thùng</th><th>Đơn</th>
		</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
	box.querySelectorAll(".sx-check").forEach((c) =>
		c.addEventListener("change", () => {
			if (c.checked) S.chon.add(c.dataset.n);
			else S.chon.delete(c.dataset.n);
			capNhatNutChon();
			veCong();
		})
	);
	capNhatNutChon();
}

function capNhatNutChon() {
	const b = document.getElementById("sx-chon-het");
	if (b) b.textContent = S.orders.length && S.chon.size === S.orders.length ? "Bỏ chọn tất cả" : "Chọn tất cả";
}

function chonHet() {
	S.chon = S.orders.length && S.chon.size === S.orders.length ? new Set() : new Set(S.orders.map((o) => o.name));
	veDanhSach();
	veCong();
}

function nhomHienTai() {
	const nhom = nhomDon(S.orders, S.cheDo, S.chon);
	return { nhom, tong: tongCong(nhom) };
}

function veCong() {
	const chips = document.getElementById("sx-che-do");
	chips.innerHTML = CHE_DO.map(([k, nhan]) => `<button type="button" class="vc-chip-btn ${S.cheDo === k ? "active" : ""}" data-k="${k}"
		aria-pressed="${S.cheDo === k}"><span>${escapeHtml(nhan)}${k === "chon" ? ` (${S.chon.size})` : ""}</span></button>`).join("");
	chips.querySelectorAll("[data-k]").forEach((b) =>
		b.addEventListener("click", () => {
			S.cheDo = b.dataset.k;
			veCong();
		})
	);
	const box = document.getElementById("sx-cong");
	const { nhom, tong } = nhomHienTai();
	if (!nhom.length) {
		box.innerHTML = `<div class="vc-empty"><div class="vc-empty-icon">${S.cheDo === "chon" ? "☑️" : "📭"}</div>
			<div class="vc-empty-title">${S.cheDo === "chon" ? "Chưa chọn đơn nào — tick ô đầu dòng ở danh sách trên" : "Chưa có đơn để cộng"}</div></div>`;
		return;
	}
	const ghiChu = S.cheDo === "chon" ? "" : `<div class="vc-text-muted vc-text-sm vc-mb-2">Cộng TẤT CẢ đơn trong danh sách trên. Muốn cộng một phần: tick đơn rồi chọn “Theo đơn chọn”.</div>`;
	const coKhac = nhom.some((g) => Object.keys(g.cong.tong.khac).length);
	const canhBao = coKhac
		? `<div class="sx-note">⚠ Có dòng hàng ĐVT khác Thùng/Hộp — để riêng ở cột “ĐVT khác”, không quy thành thùng. Kiểm lại ĐVT trên đơn nếu là nhập nhầm.</div>`
		: "";
	box.innerHTML = ghiChu + canhBao + nhom.concat(tong ? [tong] : []).map(nhomHtml).join("");
}

function nhomHtml(g) {
	const coKhac = g.cong.rows.some((p) => Object.keys(p.khac).length);
	const rows = g.cong.rows.map((p, i) => `<tr>
		<td data-label="STT">${i + 1}</td>
		<td data-label="Mã hàng">${escapeHtml(p.item_code)}</td>
		<td data-label="Tên sản phẩm">${escapeHtml(p.item_name)}</td>
		<td data-label="Quy cách" class="sx-num">${p.quycach ? escapeHtml(p.quycach) : "—"}</td>
		<td data-label="Số thùng" class="sx-num">${formatNumber(p.thung, 3)}</td>
		<td data-label="Lẻ (hộp)" class="sx-num">${p.hop ? formatNumber(p.hop, 3) : ""}</td>
		<td data-label="Tổng hộp" class="sx-num">${p.tongHop === null ? "—" : formatNumber(p.tongHop, 3)}</td>
		${coKhac ? `<td data-label="ĐVT khác">${escapeHtml(khacText(p.khac))}</td>` : ""}
	</tr>`).join("");
	const t = g.cong.tong;
	return `<div class="sx-nhom">
		<div class="sx-nhom-title">${escapeHtml(g.nhan)} · ${g.cong.soDon} đơn</div>
		<div style="overflow-x:auto"><table class="vc-table"><thead><tr>
			<th>STT</th><th>Mã hàng</th><th>Tên sản phẩm</th><th class="sx-num">Quy cách</th><th class="sx-num">Số thùng</th>
			<th class="sx-num">Lẻ (hộp)</th><th class="sx-num">Tổng hộp</th>${coKhac ? "<th>ĐVT khác</th>" : ""}
		</tr></thead><tbody>${rows}
			<tr class="sx-tot"><td data-label="">Cộng</td><td></td><td></td><td></td>
			<td data-label="Số thùng" class="sx-num">${formatNumber(t.thung, 3)}</td>
			<td data-label="Lẻ (hộp)" class="sx-num">${formatNumber(t.hop, 3)}</td>
			<td data-label="Tổng hộp" class="sx-num">${formatNumber(t.tongHop, 3)}</td>
			${coKhac ? `<td data-label="ĐVT khác">${escapeHtml(khacText(t.khac))}</td>` : ""}</tr>
		</tbody></table></div></div>`;
}

function luc() {
	const d = new Date();
	const p = (n) => String(n).padStart(2, "0");
	return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function loadXLSX() {
	if (window.XLSX) return Promise.resolve();
	return new Promise((res, rej) => {
		const s = document.createElement("script");
		s.src = XLSX_SRC;
		s.onload = () => res();
		s.onerror = () => rej(new Error("Không tải được thư viện Excel"));
		document.head.appendChild(s);
	});
}

async function xuatExcel() {
	const { nhom, tong } = nhomHienTai();
	if (!nhom.length) {
		showToast(S.cheDo === "chon" ? "Chưa chọn đơn nào" : "Không có đơn để xuất", "warning");
		return;
	}
	try {
		await loadXLSX();
	} catch (e) {
		showToast(e.message, "error");
		return;
	}
	const wb = window.XLSX.utils.book_new();
	const rong = { "Cộng hàng": [6, 16, 42, 12, 10, 10, 10, 18], "Danh sách đơn": [6, 12, 34, 20, 34, 22],
		"Chi tiết theo đơn": [12, 30, 18, 22, 16, 40, 8, 10] };
	for (const [ten, aoa] of excelSheets(nhom, tong, { cheDo: nhanCheDo(S.cheDo), luc: luc() })) {
		const ws = window.XLSX.utils.aoa_to_sheet(aoa);
		ws["!cols"] = (rong[ten] || []).map((wch) => ({ wch }));
		window.XLSX.utils.book_append_sheet(wb, ws, ten);
	}
	const ngay = new Date().toISOString().split("T")[0];
	window.XLSX.writeFile(wb, `SX-theo-don_${S.cheDo}_${ngay}.xlsx`);
	showToast(`Đã xuất Excel ${nhom.reduce((s, g) => s + g.cong.soDon, 0)} đơn`, "success");
}

function inPhieu() {
	const { nhom, tong } = nhomHienTai();
	if (!nhom.length) {
		showToast(S.cheDo === "chon" ? "Chưa chọn đơn nào" : "Không có đơn để in", "warning");
		return;
	}
	inHtml(phieuHtml(nhom, tong, { cheDo: nhanCheDo(S.cheDo), luc: luc() }));
}

// Chi tiết từng đơn của ĐÚNG phiếu tổng đang xem: cùng kiểu cộng, cùng các đơn.
function inChiTiet() {
	const { nhom } = nhomHienTai();
	if (!nhom.length) {
		showToast(S.cheDo === "chon" ? "Chưa chọn đơn nào" : "Không có đơn để in chi tiết", "warning");
		return;
	}
	const motTrang = document.getElementById("sx-mot-trang");
	inHtml(chiTietHtml(nhom, { cheDo: nhanCheDo(S.cheDo), luc: luc() }, !!(motTrang && motTrang.checked)));
}

// In một trang HTML qua khung ẩn (không mở tab mới nên không bị chặn popup).
function inHtml(html) {
	const cu = document.getElementById("sx-print-frame");
	if (cu) cu.remove();
	const ifr = document.createElement("iframe");
	ifr.id = "sx-print-frame";
	ifr.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden;";
	document.body.appendChild(ifr);
	const d = ifr.contentWindow.document;
	d.open();
	d.write(html);
	d.close();
	setTimeout(() => {
		try {
			ifr.contentWindow.focus();
			ifr.contentWindow.print();
		} catch (e) {
			showToast("Không mở được hộp thoại in: " + e.message, "error");
		}
		setTimeout(() => ifr.remove(), 60000);
	}, 300);
}
