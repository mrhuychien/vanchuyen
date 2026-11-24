"""Controller `Chuyen Xe` — nguồn sự thật duy nhất của mô hình xếp chuyến/tách đơn.

Quy tắc vàng của tách đơn: *phần còn lại KHÔNG phải là một record — nó là phép trừ.*
Không bao giờ clone/tách Sales Invoice. Child row mang `so_kien`/`the_tich` của phần
lên chuyến đó; "còn lại" = tổng của đơn − tổng đã phân bổ trên các chuyến còn hiệu lực.
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

# ── Hằng số ────────────────────────────────────────────────────────────────
EPS = 0.001            # custom_tổng_kiện là Float → mọi so sánh dùng epsilon
OVERLOAD_HARD = 1.10   # >110% thể tích khả dụng → chặn cứng; >100% → cảnh báo

# Phụ phí cước chuyến (đ) — mặc định theo bảng, đổi được qua site_config.
def _cfg_amt(key, default):
	return flt(frappe.conf.get(key) or default)


PHU_PHI_GUI_XE = "cuoc_gui_xe_moi_don"   # /mỗi đơn tick Gửi xe, mặc định 100k
PHU_PHI_NHIEU_DIEM = "cuoc_nhieu_diem"   # >nguong điểm, mặc định 100k
NGUONG_NHIEU_DIEM = "cuoc_nguong_diem"   # số điểm để tính nhiều điểm, mặc định 4
PHU_PHI_CHUYEN_2 = "cuoc_chuyen_2"       # chuyến thứ 2+ trong ngày/lái xe, mặc định 100k

# Thang bậc trạng thái vận chuyển của Sales Invoice — reconcile CHỈ tiến, không lùi.
VC_RANK = {
	"": 0,
	"Chờ xử lý": 0,
	"Đang xử lý": 1,
	"Đang giao hàng": 2,
	"Đã giao hàng, chụp chứng từ": 3,
	"Đã nộp chứng từ": 4,
}


def _fmt(v):
	"""Số gọn cho message lỗi tiếng Việt (bỏ số 0 thừa): 8, 12, 4.5."""
	return "%g" % flt(v)


# ════════════════════════════════════════════════════════════════════════════
# AGGREGATE HELPERS — dùng chung cho controller + API. KHÔNG lặp lại logic ở nơi khác.
# ════════════════════════════════════════════════════════════════════════════
def da_xep(si, exclude_trip=None):
	"""Tổng kiện của đơn `si` đang được các chuyến GIỮ CHỖ.

	Chuyến nháp/đang giao giữ toàn bộ allocation; chuyến Hoàn thành chỉ giữ phần
	`Đã giao` thật — phần Khách hẹn/Hoàn tự nhả về pool.

	Dùng SQL trực tiếp: cần JOIN parent(trang_thai/docstatus) với child rows và áp
	điều kiện phủ định "Hoàn thành nhưng chưa giao" — ORM get_all không diễn đạt gọn.
	"""
	params = {"si": si}
	exclude_sql = ""
	if exclude_trip:
		exclude_sql = " AND cx.name != %(ex)s"
		params["ex"] = exclude_trip
	val = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(cxd.so_kien), 0)
		FROM `tabChuyen Xe Don Hang` cxd
		JOIN `tabChuyen Xe` cx ON cx.name = cxd.parent
		WHERE cxd.sales_invoice = %(si)s
		  AND cx.docstatus < 2
		  AND NOT (cx.trang_thai = 'Hoàn thành' AND cxd.trang_thai_giao != 'Đã giao')
		"""
		+ exclude_sql,
		params,
	)[0][0]
	return flt(val)


def da_giao(si):
	"""Tổng kiện đã giao thật của đơn (rows `Đã giao` trên chuyến đã submit)."""
	val = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(cxd.so_kien), 0)
		FROM `tabChuyen Xe Don Hang` cxd
		JOIN `tabChuyen Xe` cx ON cx.name = cxd.parent
		WHERE cxd.sales_invoice = %(si)s
		  AND cxd.trang_thai_giao = 'Đã giao'
		  AND cx.docstatus = 1
		""",
		{"si": si},
	)[0][0]
	return flt(val)


def _si_tong(si):
	return flt(frappe.db.get_value("Sales Invoice", si, "custom_tổng_kiện"))


def _si_the_tich_lo_cm3(si):
	return flt(frappe.db.get_value("Sales Invoice", si, "custom_thể_tích_lô"))


def la_lo_nguyen(si):
	"""Đơn KHÔNG ĐỊNH LƯỢNG ĐƯỢC BẰNG KIỆN — xếp nguyên lô, không tách.

	`custom_tổng_kiện` đếm THÙNG ĐẦY; phần dư không đủ một thùng nằm ở
	`custom_hộp_lẻ`. Đơn nhỏ mà mọi mặt hàng đều đặt ít hơn một quy cách thùng
	(trạm dừng nghỉ, cửa hàng lẻ) ra tổng kiện = 0 nhưng VẪN CÓ HÀNG THẬT —
	89 hộp lẻ vẫn chiếm chỗ trên xe và vẫn phải giao.

	Với những đơn đó, "phần còn lại = phép trừ" không dùng được: hộp lẻ là số DƯ
	cộng dồn của nhiều mặt hàng khác quy cách, không phải một đại lượng chia
	được. Nên chúng đi NGUYÊN LÔ: một chuyến giữ trọn, không xếp một phần.

	⚠ Khai ở ĐÚNG MỘT CHỖ này. `dieu_phoi.get_pool` và màn Xếp chuyến đều hỏi
	lại khái niệm này; ba nơi tự định nghĩa lại là ba nơi lệch nhau.
	"""
	return _si_tong(si) <= 0


def da_giu_nguyen_lo(si, exclude_trip=None):
	"""Lô nguyên đã nằm trên chuyến nào còn hiệu lực chưa (True/False).

	Với lô nguyên, `da_xep` LUÔN bằng 0 (nó cộng `so_kien`, mà dòng lô nguyên
	mang 0 kiện), nên bất đẳng thức cross-trip `khac + so_kien > tong + EPS`
	thành `0 > 0.001` — không bao giờ đúng. Tức là chốt chặn tách-đơn DUY NHẤT
	của app mất tác dụng đúng ở loại đơn này: cùng một lô gán được cho 3 lái xe
	trong một ngày, mỗi người tưởng mình chở đủ, không một cảnh báo nào.

	Hàm này là chốt thay thế: đếm CHUYẾN chứ không cộng KIỆN.
	"""
	return any(t.name != exclude_trip for t in _trips_holding(si))


def da_giao_nguyen_lo(si):
	"""Lô nguyên đã được giao thật chưa — đếm DÒNG 'Đã giao', không cộng kiện."""
	val = frappe.db.sql(
		"""
		SELECT COUNT(*)
		FROM `tabChuyen Xe Don Hang` cxd
		JOIN `tabChuyen Xe` cx ON cx.name = cxd.parent
		WHERE cxd.sales_invoice = %(si)s
		  AND cxd.trang_thai_giao = 'Đã giao'
		  AND cx.docstatus = 1
		""",
		{"si": si},
	)[0][0]
	return cint(val) > 0


def con_lai(si):
	"""Số kiện của đơn chưa được xếp lên chuyến nào (còn trong pool)."""
	return _si_tong(si) - da_xep(si)


def the_tich_con_lai(si):
	"""Thể tích (m³) của phần còn lại — pro-rata theo tỉ lệ kiện.

	Lô nguyên: trả TRỌN thể tích lô. Bản cũ trả 0.0 cho mọi đơn tổng kiện = 0 —
	guard chống chia-0 nuốt luôn giá trị thật của `custom_thể_tích_lô`, vốn được
	tính trên TOÀN BỘ số lượng (kể cả phần hộp lẻ). Vì vậy badge "0 m³" trên màn
	Xếp chuyến KHÔNG chứng minh lô không chiếm chỗ — chính app tự xoá đi.

	⚠ Công thức này bị CHÉP LẠI inline ở `dieu_phoi.get_pool` (bản đang chạy
	thật). Sửa ở đây mà quên chỗ kia thì không đổi gì trên màn hình.
	"""
	the_tich_lo = _si_the_tich_lo_cm3(si) / 1_000_000.0
	tong = _si_tong(si)
	if tong <= 0:
		return the_tich_lo
	return the_tich_lo * con_lai(si) / tong


def _trips_holding(si):
	"""Các chuyến (docstatus<2) đang giữ allocation cho đơn `si`, sắp theo creation.

	cx.name là PK nên GROUP BY cx.name hợp lệ dưới ONLY_FULL_GROUP_BY."""
	return frappe.db.sql(
		"""
		SELECT cx.name, cx.lai_xe, cx.ten_lai_xe, cx.sdt_lai_xe, cx.xe,
		       cx.trang_thai, cx.creation
		FROM `tabChuyen Xe` cx
		JOIN `tabChuyen Xe Don Hang` cxd ON cxd.parent = cx.name
		WHERE cxd.sales_invoice = %(si)s
		  AND cx.docstatus < 2
		  AND NOT (cx.trang_thai = 'Hoàn thành' AND cxd.trang_thai_giao != 'Đã giao')
		GROUP BY cx.name
		ORDER BY cx.creation ASC
		""",
		{"si": si},
		as_dict=True,
	)


# ════════════════════════════════════════════════════════════════════════════
# RECONCILE — stamp ngược kết quả về Sales Invoice (đơn đã submit).
# Luôn frappe.db.set_value(update_modified=False): KHÔNG đụng timestamp kế toán.
# ════════════════════════════════════════════════════════════════════════════
def reconcile(si_list):
	for si in {s for s in si_list if s}:
		_reconcile_one(si)


def _reconcile_one(si):
	tong = _si_tong(si)
	trips = _trips_holding(si)
	xep = da_xep(si)
	giao = da_giao(si)

	chuyen_str = ", ".join(t.name for t in trips)
	latest = max(trips, key=lambda t: t.creation) if trips else None
	values = {
		"custom_chuyến_xe": chuyen_str,
		# Field Link mới (app sở hữu) → BẤM MỞ nhanh chuyến MỚI NHẤT còn hiệu lực. Đơn tách
		# nhiều chuyến vẫn xem đủ mã ở custom_chuyến_xe (Data). "" khi không còn chuyến nào.
		"custom_chuyen_xe_link": latest.name if latest else "",
		# Link chỉ chứa 1 giá trị → driver của chuyến MỚI NHẤT còn hiệu lực.
		"custom_lái_xe": latest.lai_xe if latest else "",
		"custom_tên_lái_xe": " / ".join((t.ten_lai_xe or "") for t in trips),
		# Chuỗi GỘP "SĐT1 / SĐT2" khi đơn tách nhiều chuyến — nên field này là Data TRƠN, KHÔNG
		# `options: Phone`: set_value ở đây không qua kiểm tra, nhưng lần kế toán Lưu / Cập nhật
		# đơn sau đó thì save() so cả chuỗi với regex số điện thoại của Frappe (không "/", tối
		# đa 20 ký tự) và chết "… is not a valid Phone Number". Xem docs/verified/sdt_lai_xe_check.py.
		"custom_điện_thoại_lái_xe": " / ".join((t.sdt_lai_xe or "") for t in trips),
		"custom_xe": " / ".join((t.xe or "") for t in trips),
	}

	# Lô nguyên đo bằng CÓ CHUYẾN GIỮ hay không, không đo bằng kiện (luôn = 0).
	# Bản cũ gate cả hai nhánh sau `tong > 0` nên đơn tổng kiện = 0 vĩnh viễn
	# mang "Chưa xếp" — mà `get_pool` lọc `!= 'Đủ'`, nên nó KHÔNG BAO GIỜ rời
	# pool kể cả khi đã giao xong ngoài đời. Pool tự bẩn dần, không thao tác nào
	# gỡ được. (Spec ở docs/build-brief-vanchuyen.md §"Đủ nếu da_xep ≥ tổng −
	# EPS" không hề có điều kiện `tong > 0` — guard đó là thêm về sau.)
	if tong <= 0:
		values["custom_trang_thai_xep"] = "Đủ" if trips else "Chưa xếp"
	elif xep >= tong - EPS:
		values["custom_trang_thai_xep"] = "Đủ"
	elif xep > EPS:
		values["custom_trang_thai_xep"] = "Một phần"
	else:
		values["custom_trang_thai_xep"] = "Chưa xếp"

	# Trạng thái vận chuyển: CHỈ field này được bảo vệ (§2.4) — ghi tiến (rank tăng) + KHÔNG BAO
	# GIỜ ghi đè khi đang 'Đã nộp chứng từ', không hạ cấp. Các field chuyến/lái xe/SĐT/xe ở TRÊN
	# VẪN ghi bình thường: đơn phải thấy thông tin chuyến kể cả khi trạng thái đã 'Đã nộp chứng từ'.
	cur = frappe.db.get_value("Sales Invoice", si, "custom_trạng_thái_vận_chuyển") or ""
	new_vc = None
	# Lô nguyên: "đã giao" là một DÒNG được tick Đã giao trên chuyến đã submit —
	# `da_giao` cộng kiện nên luôn ra 0 và nhánh này thành code chết. Hệ quả cũ:
	# lái xe giao xong, chụp chứng từ đủ, mà đơn kẹt "Đang giao hàng" mãi, và
	# `tong_quan` đếm thiếu tỉ lệ giao của cả hệ thống.
	if tong <= 0 and da_giao_nguyen_lo(si):
		new_vc = "Đã giao hàng, chụp chứng từ"
	elif tong > 0 and giao >= tong - EPS:
		new_vc = "Đã giao hàng, chụp chứng từ"
	elif any(t.trang_thai == "Đang giao" for t in trips):
		new_vc = "Đang giao hàng"
	if new_vc and cur != "Đã nộp chứng từ" and VC_RANK.get(new_vc, 0) > VC_RANK.get(cur, 0):
		values["custom_trạng_thái_vận_chuyển"] = new_vc

	frappe.db.set_value("Sales Invoice", si, values, update_modified=False)


def _format_dia_chi(shipping_address, tinh):
	"""Dòng đầu của shipping_address (bỏ <br> + mọi tag) + tỉnh."""
	txt = shipping_address or ""
	first = re.split(r"<br\s*/?>", txt, maxsplit=1, flags=re.IGNORECASE)[0]
	first = re.sub(r"<[^>]+>", "", first).strip()
	parts = [p for p in (first, tinh) if p]
	return ", ".join(parts)


# ════════════════════════════════════════════════════════════════════════════
class ChuyenXe(Document):
	def before_validate(self):
		# Backfill master (lái xe/xe) không phụ thuộc client fetch, rồi enrich rows.
		self._fetch_master()
		self._enrich_rows()

	def validate(self):
		# Check cấu trúc từng dòng: LUÔN chạy (kể cả sau submit).
		self._validate_structural()
		# Check pool-integrity + cross-trip + throw quá tải: khi dựng nháp, khi SUBMIT
		# (0→1: giữa lúc dựng và submit có thể chuyến khác đã chiếm chỗ), hoặc khi adjust
		# thêm/bớt đơn. KHÔNG chạy khi Lái Xe chỉ cập nhật trạng thái điểm giao — nếu không,
		# admin đổi hình thức VC giữa chừng sẽ CHẶN lái xe ghi giao hàng.
		heavy = self._needs_heavy_validation()
		if heavy:
			self._validate_pool_and_crosstrip()
		self._compute_totals(warn_overload=heavy)
		self._compute_cuoc()

	def _compute_cuoc(self):
		"""Tính cước chuyến cho lái xe:
		  - cước gốc = đơn giá địa điểm XA NHẤT (max) trong chuyến (bảng Cuoc Chuyen theo Tỉnh).
		  - phụ phí gửi xe = 100k × số ĐƠN có custom_gửi_xe.
		  - phụ phí nhiều điểm = 100k nếu số điểm (đơn) > 4.
		  - phụ phí chuyến 2+ = 100k nếu lái xe đã có chuyến khác cùng ngày (sớm hơn).
		  - phụ phí xe = Vehicle.custom_phu_phi_xe.
		Số tiền phụ phí đổi được qua site_config; bảng giá địa điểm sửa trên Desk."""
		sis = list({r.sales_invoice for r in self.don_hang if r.sales_invoice})
		base = 0.0
		gui_count = 0
		if sis:
			rows = frappe.db.sql(
				"""SELECT `custom_tỉnh` AS tinh, COALESCE(`custom_gửi_xe`, 0) AS gui
				   FROM `tabSales Invoice` WHERE name IN %(n)s""",
				{"n": sis}, as_dict=True,
			)
			tinhs = {r.tinh for r in rows if r.tinh}
			rate_map = {}
			if tinhs:
				for c in frappe.get_all(
					"Cuoc Chuyen", filters={"dia_diem": ["in", list(tinhs)], "active": 1},
					fields=["dia_diem", "gia"],
				):
					rate_map[c.dia_diem] = flt(c.gia)
			base = max((rate_map.get(r.tinh, 0.0) for r in rows), default=0.0)
			gui_count = sum(1 for r in rows if cint(r.gui))

		diem = len(sis)
		self.cuoc_goc = base
		self.phu_phi_gui_xe = gui_count * _cfg_amt(PHU_PHI_GUI_XE, 100000)
		self.phu_phi_nhieu_diem = (
			_cfg_amt(PHU_PHI_NHIEU_DIEM, 100000) if diem > cint(_cfg_amt(NGUONG_NHIEU_DIEM, 4)) else 0.0
		)

		# Chuyến thứ 2+ trong ngày của lái xe (có chuyến khác SỚM HƠN cùng ngày).
		self.phu_phi_chuyen_2 = 0.0
		if self.lai_xe and self.ngay_giao:
			ref = self.creation or frappe.utils.now()
			earlier = frappe.db.sql(
				"""SELECT COUNT(*) FROM `tabChuyen Xe`
				   WHERE lai_xe = %(lx)s AND ngay_giao = %(ng)s AND docstatus < 2
				     AND name != %(nm)s AND creation < %(ref)s""",
				{"lx": self.lai_xe, "ng": self.ngay_giao, "nm": self.name or "", "ref": ref},
			)[0][0]
			if cint(earlier) >= 1:
				self.phu_phi_chuyen_2 = _cfg_amt(PHU_PHI_CHUYEN_2, 100000)

		self.phu_phi_xe = flt(frappe.db.get_value("Vehicle", self.xe, "custom_phu_phi_xe")) if self.xe else 0.0
		# Nếu điều phối đã SỬA TAY tổng cước (cuoc_thu_cong) → giữ nguyên, không ghi đè.
		if not cint(self.get("cuoc_thu_cong")):
			self.tong_cuoc = flt(self.cuoc_goc) + flt(self.phu_phi_gui_xe) + flt(self.phu_phi_nhieu_diem) + flt(self.phu_phi_chuyen_2) + flt(self.phu_phi_xe)

	def _needs_heavy_validation(self):
		if self.docstatus == 0:
			return True  # đang dựng nháp
		before = self.get_doc_before_save()
		if before is None or before.docstatus == 0:
			return True  # đang submit (0→1) → phải validate pool + cross-trip
		# đã submit từ trước → chỉ heavy khi thành phần (sales_invoice, so_kien) đổi (adjust)
		sig = lambda doc: sorted((r.sales_invoice, round(flt(r.so_kien), 3)) for r in doc.don_hang)
		return sig(self) != sig(before)

	def on_submit(self):
		self.db_set("trang_thai", "Đang giao")
		reconcile([r.sales_invoice for r in self.don_hang])

	def on_update_after_submit(self):
		# Reconcile cả đơn bị GỠ khỏi chuyến → hợp rows hiện tại ∪ rows trước khi lưu.
		sis = {r.sales_invoice for r in self.don_hang}
		before = self.get_doc_before_save()
		if before:
			sis |= {r.sales_invoice for r in before.don_hang}
		reconcile(list(sis))

	def on_cancel(self):
		reconcile([r.sales_invoice for r in self.don_hang])

	def complete(self):
		"""Hoàn thành chuyến (chỉ gọi qua API, đã guard Điều Phối). Nhả phần chưa giao."""
		if self.docstatus != 1:
			frappe.throw(_("Chỉ hoàn thành được chuyến đã submit."))
		if self.trang_thai == "Hoàn thành":
			return
		self.db_set("trang_thai", "Hoàn thành")
		reconcile([r.sales_invoice for r in self.don_hang])

	# ── internal ────────────────────────────────────────────────────────────
	def _fetch_master(self):
		if self.lai_xe:
			d = frappe.db.get_value("Driver", self.lai_xe, ["full_name", "cell_number"], as_dict=True)
			if d:
				self.ten_lai_xe = d.full_name
				self.sdt_lai_xe = d.cell_number
		if self.xe:
			self.the_tich_xe = flt(frappe.db.get_value("Vehicle", self.xe, "custom_the_tich_kha_dung"))

	def _enrich_rows(self):
		"""Server copy phần hiển thị (snapshot chủ đích) + auto pro-rata thể tích.
		Đừng tin client: chỉ điền khi trống để giữ snapshot lịch sử giao hàng."""
		for row in self.don_hang:
			if not row.sales_invoice:
				continue
			si = frappe.db.get_value(
				"Sales Invoice",
				row.sales_invoice,
				["customer_name", "shipping_address", "custom_tỉnh", "custom_po_",
				 "custom_hộp_lẻ", "custom_thể_tích_lô", "custom_tổng_kiện"],
				as_dict=True,
			)
			if not si:
				continue
			if not row.khach_hang:
				row.khach_hang = si.get("customer_name")
			if not row.dia_chi:
				row.dia_chi = _format_dia_chi(si.get("shipping_address"), si.get("custom_tỉnh"))
			if not row.so_po:
				row.so_po = si.get("custom_po_")
			if not row.hop_le:
				row.hop_le = flt(si.get("custom_hộp_lẻ"))
			tong = flt(si.get("custom_tổng_kiện"))
			the_tich_lo = flt(si.get("custom_thể_tích_lô")) / 1_000_000.0
			if not row.the_tich:
				if tong <= 0:
					# Lô nguyên đi trọn một chuyến -> mang trọn thể tích, không
					# pro-rata (không có mẫu số). Thiếu nhánh này thì dòng lô
					# nguyên luôn 0 m³, `_compute_totals` cộng ra 0, và chốt
					# chặn quá tải 110% MÙ HOÀN TOÀN với loại hàng này — đổi một
					# lỗi chặn cứng lấy một lỗi âm thầm nguy hiểm hơn.
					row.the_tich = the_tich_lo
				elif row.so_kien:
					row.the_tich = the_tich_lo * flt(row.so_kien) / tong

	def _validate_structural(self):
		"""Ràng buộc cấu trúc mỗi dòng — an toàn để chạy mọi lúc (kể cả sau submit)."""
		seen = set()
		for row in self.don_hang:
			# Âm thì luôn sai, không cần hỏi đơn.
			if flt(row.so_kien) < 0:
				frappe.throw(_("Dòng {0}: số kiện không được âm.").format(row.idx))
			# 0 kiện chỉ hợp lệ với LÔ NGUYÊN (đơn không định lượng được bằng
			# kiện). Hỏi đơn CHỈ khi gặp dòng 0 kiện -> chuyến bình thường không
			# tốn thêm truy vấn nào.
			#
			# ⚠ Hàm này chạy VÔ ĐIỀU KIỆN, kể cả khi lái xe cập nhật điểm giao
			# trên chuyến đã submit (lai_xe.update_stop_status -> doc.save()).
			# Nới bừa cho mọi dòng 0 kiện là để một dòng rác lọt vào rồi nằm im;
			# giữ nguyên chặn cứng thì lô nguyên không bao giờ xếp được. Phân
			# biệt bằng chính đơn hàng là đường duy nhất đúng cả hai phía.
			if flt(row.so_kien) <= 0 and not la_lo_nguyen(row.sales_invoice):
				frappe.throw(_("Dòng {0}: số kiện phải lớn hơn 0.").format(row.idx))
			if flt(row.the_tich) < 0:
				frappe.throw(_("Dòng {0}: thể tích không được âm.").format(row.idx))
			if row.sales_invoice in seen:
				frappe.throw(
					_("Đơn {0} xuất hiện 2 lần trong chuyến — sửa số kiện ở dòng đã có, đừng thêm dòng mới.").format(
						row.sales_invoice
					)
				)
			seen.add(row.sales_invoice)

	def _validate_pool_and_crosstrip(self):
		"""Pool-integrity (SI submit/return/hình thức) + ràng buộc tách đơn cross-trip.
		Chỉ chạy khi dựng/điều chỉnh chuyến (thành phần dòng đổi) — xem validate()."""
		for row in self.don_hang:
			si = row.sales_invoice
			info = frappe.db.get_value(
				"Sales Invoice",
				si,
				["docstatus", "is_return", "custom_hình_thức_vận_chuyển", "custom_tổng_kiện"],
				as_dict=True,
			)
			if not info or info.docstatus != 1:
				frappe.throw(_("Đơn {0} chưa được submit — không xếp chuyến.").format(si))
			if info.is_return:
				frappe.throw(_("Đơn {0} là hoá đơn trả (return) — không xếp chuyến.").format(si))
			if info.get("custom_hình_thức_vận_chuyển") != "Tự vận chuyển":
				frappe.throw(_("Đơn {0} không phải hình thức 'Tự vận chuyển'.").format(si))

			tong = flt(info.get("custom_tổng_kiện"))

			# ── LÔ NGUYÊN: đếm CHUYẾN, không cộng KIỆN ───────────────────
			#
			# Bất đẳng thức cross-trip bên dưới là chốt chặn tách-đơn DUY NHẤT
			# của app, và nó thuần trên SUM(so_kien). Với lô nguyên (tổng = 0,
			# so_kien = 0) nó thành `0 > 0.001` — luôn False, tức KHÔNG CHẶN GÌ.
			# Không có nhánh này thì cùng một lô 89 hộp lẻ gán được cho 3 lái xe
			# cùng ngày mà không một cảnh báo nào: mỗi người tưởng mình chở đủ.
			#
			# Nên lô nguyên bị SIẾT CHẶT HƠN lô thường: tối đa MỘT chuyến còn
			# hiệu lực, không tách.
			if tong <= 0:
				if flt(row.so_kien) > EPS:
					frappe.throw(
						_("{0}: đơn không có kiện nào (chỉ có hộp lẻ) — xếp nguyên lô, "
						  "không nhập số kiện.").format(si)
					)
				if da_giu_nguyen_lo(si, exclude_trip=self.name):
					giu = ", ".join(t.name for t in _trips_holding(si) if t.name != self.name)
					frappe.throw(
						_("{0}: lô này đi nguyên lô và đã nằm trên chuyến {1} — "
						  "bỏ khỏi chuyến kia trước, không xếp được hai nơi.").format(si, giu)
					)
				continue

			# Cross-trip: đã xếp ở chuyến khác + phần lên chuyến này ≤ tổng của đơn.
			khac = da_xep(si, exclude_trip=self.name)
			if khac + flt(row.so_kien) > tong + EPS:
				frappe.throw(
					_("{0}: đã xếp {1}/{2} kiện ở chuyến khác, chỉ còn {3} kiện — không thể xếp {4}.").format(
						si, _fmt(khac), _fmt(tong), _fmt(tong - khac), _fmt(row.so_kien)
					)
				)

	def _compute_totals(self, warn_overload=True):
		if not self.the_tich_xe and self.xe:
			self.the_tich_xe = flt(frappe.db.get_value("Vehicle", self.xe, "custom_the_tich_kha_dung"))
		self.tong_don = len(self.don_hang)
		self.tong_kien = sum(flt(r.so_kien) for r in self.don_hang)
		self.tong_the_tich = sum(flt(r.the_tich) for r in self.don_hang)

		the_tich_xe = flt(self.the_tich_xe)
		if the_tich_xe > 0:
			ratio = self.tong_the_tich / the_tich_xe
			self.ti_le_tai = ratio * 100
			# Chỉ chặn/cảnh báo tải khi đang dựng/điều chỉnh chuyến (không khi lái xe cập nhật điểm).
			if warn_overload and ratio > OVERLOAD_HARD:
				frappe.throw(
					_("Quá tải {0}% (ngưỡng chặn {1}%): {2} m³ vượt thể tích khả dụng {3} m³. Giảm bớt đơn.").format(
						_fmt(ratio * 100), int(OVERLOAD_HARD * 100), _fmt(self.tong_the_tich), _fmt(the_tich_xe)
					)
				)
			if warn_overload and ratio > 1.0:
				frappe.msgprint(
					_("Cảnh báo tải trọng: {0}% > 100% thể tích khả dụng ({1} m³).").format(
						_fmt(ratio * 100), _fmt(the_tich_xe)
					),
					indicator="orange",
					title=_("Vượt tải"),
				)
		else:
			self.ti_le_tai = 0
