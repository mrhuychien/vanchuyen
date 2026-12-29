// Gọi API qua frappe.call (đã có sẵn trên trang www) + tải tệp có CSRF.
//
// frappe.call của TRANG WWW (frappe/website/js/website.js) chỉ gọi `error` cho HTTP 417 (frappe.throw). Mọi kiểu hỏng khác — 403 hết
// phiên hoặc guard chặn, 400 mã bảo mật cũ, 500, 502 lúc máy chủ khởi động lại, mất mạng — nó không gọi gì: promise treo mãi, nút Lưu
// khoá luôn (bấm không ăn, không một chữ báo), mở màn thì khung tải xoay mãi. Nên `call` bắt thêm .fail của jQuery và LUÔN kết thúc,
// với câu tiếng Việt nói đúng chuyện gì xảy ra. Bộ kiểm: docs/verified/bao_loi_api_check.py.

const MANG = "Không có kết nối tới máy chủ — kiểm tra mạng rồi bấm lại.";
const HET_PHIEN = "Phiên đăng nhập đã hết hạn — đăng nhập lại rồi làm tiếp.";
const MA_CU = "Trang mở quá lâu nên mã bảo mật đã cũ — tải lại trang rồi làm tiếp.";
const CHO_TOI_DA = 150000; // ms — quá chừng này coi như máy chủ không trả lời

function csrf() {
	return (window.VC_CONTEXT && window.VC_CONTEXT.csrfToken) || window.frappe?.csrf_token || "";
}

/** 403 có thể là hết phiên HOẶC guard chặn: hỏi Frappe đang đăng nhập ai (khách thì 403). Không hỏi được thì không kết luận. */
async function hetPhien() {
	try {
		const r = await fetch("/api/method/frappe.auth.get_logged_user", { headers: { Accept: "application/json" }, credentials: "same-origin" });
		if (r.status === 401 || r.status === 403) return true;
		if (!r.ok) return false;
		const d = await r.json();
		return !d.message || d.message === "Guest";
	} catch (e) {
		return false;
	}
}

/** Lấy mã bảo mật (CSRF) mới từ trang /vc, giữ nguyên việc đang làm dở. true = đã có mã mới của ĐÚNG người đang dùng. */
async function lamMoiMa() {
	try {
		const html = await (await fetch("/vc", { credentials: "same-origin", cache: "no-store" })).text();
		const ma = (html.match(/"csrfToken":\s*"([^"]+)"/) || [])[1];
		const user = (html.match(/"user":\s*"([^"]*)"/) || [])[1];
		const ctx = window.VC_CONTEXT;
		if (!ma || !ctx || user !== ctx.user) return false; // máy đã đăng nhập người khác: không gửi hộ người đó
		ctx.csrfToken = ma;
		if (window.frappe) window.frappe.csrf_token = ma;
		return true;
	} catch (e) {
		return false;
	}
}

/** Lỗi có câu tiếng Việt cho một phản hồi hỏng. Câu server nói rõ (frappe.throw, guard) thì để nguyên. */
async function loiPhanHoi(status, data) {
	const r = data && typeof data === "object" ? data : {};
	const coTin = !!r._server_messages && r._server_messages !== "[]";
	const loi = (message, them) => ({ ...r, _server_messages: undefined, message, httpStatus: status, ...them });
	const loiServer = () => ({ ...r, message: chuServer(r), httpStatus: status }); // có cả message: nơi đọc thẳng e.message không ra "[object Object]"
	if (status === 400 && r.exc_type === "CSRFTokenError") return loi(MA_CU, { maCu: true });
	if (status === 401 || status === 403 || (status >= 200 && status < 300)) {
		if (await hetPhien()) {
			window.dispatchEvent(new CustomEvent("vc:het-phien")); // shell.js hiện thanh "đăng nhập lại"
			return loi(HET_PHIEN, { hetPhien: true });
		}
		if (coTin) return loiServer();
		return loi(status < 300 ? "Máy chủ trả lời không đúng dạng — tải lại trang rồi thử lại." : "Bạn không có quyền làm thao tác này (máy chủ từ chối).");
	}
	if (coTin) return loiServer();
	if (!status) return loi(MANG);
	if (status === 502 || status === 503 || status === 504) return loi("Máy chủ đang khởi động lại hoặc quá tải — đợi khoảng một phút rồi bấm lại.");
	if (status === 404) return loi("Máy chủ không có chức năng này (404) — có thể app chưa cập nhật xong.");
	return loi(`Máy chủ gặp lỗi (${status}${r.exc_type ? " " + r.exc_type : ""}) — thử lại; vẫn vậy thì báo quản trị viên kèm chữ trong ngoặc.`);
}

/** Gọi whitelisted method. LUÔN kết thúc: resolve = message, reject = đối tượng lỗi (errText ra câu tiếng Việt). */
export function call(method, args = {}) {
	return new Promise((resolve, reject) => {
		if (!window.frappe || !window.frappe.call) {
			reject({ message: "frappe.call chưa sẵn sàng" });
			return;
		}
		let xong = false;
		let hen = 0;
		const mot = (fn) => (v) => {
			if (xong) return;
			xong = true;
			clearTimeout(hen);
			fn(v);
		};
		const duoc = mot(resolve);
		const hong = mot(reject);
		hen = setTimeout(() => hong({ message: "Máy chủ không trả lời — kiểm tra mạng rồi bấm lại." }), CHO_TOI_DA);
		const goi = (daLamMoi) => {
			const yc = window.frappe.call({
				method,
				args,
				// Frappe đời cũ gọi cả callback cho 417: có exc_type mà không có message là lỗi, không phải kết quả rỗng
				callback: (r) => (r && r.exc_type && r.message === undefined ? hong({ ...r, httpStatus: 417 }) : duoc(r ? r.message : undefined)),
				error: (r) => hong(r),
			});
			if (!yc || typeof yc.fail !== "function") return;
			yc.fail((xhr) => {
				const st = (xhr && xhr.status) || 0;
				// 417: `error` ở trên lo, chạy ngay sau .fail này (jQuery gọi .fail trước statusCode); không ai lo thì tự lo.
				setTimeout(async () => {
					if (xong) return;
					const loi = await loiPhanHoi(st, xhr && xhr.responseJSON);
					if (loi.maCu && !daLamMoi && (await lamMoiMa())) goi(true);
					else hong(loi);
				}, 0);
			});
		};
		goi(false);
	});
}

/** Upload multipart (ảnh chứng từ). fields = object các tham số kèm theo. */
export async function upload(method, file, fields = {}) {
	const gui = async () => {
		const fd = new FormData();
		fd.append("file", file, file.name || "chungtu.jpg");
		for (const [k, v] of Object.entries(fields)) fd.append(k, v);
		const res = await fetch("/api/method/" + method, { method: "POST", headers: { "X-Frappe-CSRF-Token": csrf() }, body: fd });
		let data = {};
		try {
			data = await res.json();
		} catch (e) {
			/* thân không phải JSON */
		}
		return { res, data };
	};
	let kq;
	try {
		kq = await gui();
	} catch (e) {
		throw { message: MANG };
	}
	if (kq.res.ok) return kq.data.message;
	let loi = await loiPhanHoi(kq.res.status, kq.data);
	if (loi.maCu && (await lamMoiMa())) {
		kq = await gui();
		if (kq.res.ok) return kq.data.message;
		loi = await loiPhanHoi(kq.res.status, kq.data);
	}
	throw loi;
}

/** Câu đầu tiên trong _server_messages (chuỗi JSON của chuỗi JSON), bỏ thẻ HTML; không có thì "". */
function chuServer(r) {
	try {
		const msgs = r && r._server_messages ? JSON.parse(r._server_messages) : null;
		if (!msgs || !msgs.length) return "";
		const m = JSON.parse(msgs[0]);
		return String(m.message || m).replace(/<[^>]+>/g, "");
	} catch (e) {
		return "";
	}
}

/** Trích message lỗi tiếng Việt gọn nhất từ response frappe (bỏ HTML/traceback). */
export function errText(err) {
	try {
		if (!err) return "Có lỗi xảy ra";
		if (typeof err === "string") return err;
		// fetch rớt mạng: Chrome "Failed to fetch", Safari "Load failed", Firefox "NetworkError…"
		if (err instanceof TypeError && /fetch|network|load failed/i.test(err.message)) return MANG;
		const tin = chuServer(err);
		if (tin) return tin;
		if (err.message) return String(err.message).replace(/<[^>]+>/g, "");
		return "Có lỗi xảy ra";
	} catch (e) {
		return "Có lỗi xảy ra";
	}
}
