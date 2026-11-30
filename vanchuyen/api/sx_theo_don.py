"""API cho tab #/sx-theo-don — SẢN XUẤT THEO ĐƠN (Điều hành).

Cộng mặt hàng của các đơn (Sales Invoice) còn NHÁP và được tick ô
`custom_cộng_đơn`, để đưa tổ sản xuất làm theo đơn. Trang tự cộng theo ngày,
theo khách hàng hoặc theo các đơn chọn, rồi xuất Excel / in phiếu — server chỉ
đưa dữ liệu. CHỈ ĐỌC: không ghi gì vào hóa đơn.

Đơn = Sales Invoice (Nhập đơn tạo hóa đơn nháp — app này không dùng Sales
Order). Nháp = docstatus 0; hóa đơn trả hàng (is_return) không phải đơn để sản
xuất nên loại ra.

`custom_cộng_đơn` là trường có dấu, do người dùng tạo trên site (không ship
trong app). Cùng chữ "ộ" có hai cách mã hoá Unicode (NFC / NFD — trường tạo từ
máy Mac ra NFD), nên KHÔNG gõ cứng tên cột vào SQL: dò theo khoá bỏ dấu trong
danh sách cột THẬT của bảng (cùng cách `nhap_don._item_field`).
"""

import re
import unicodedata

import frappe
from frappe import _
from frappe.utils import cstr, flt, getdate

TRUONG_CONG_DON = "custom_cộng_đơn"
# Đủ cho hàng tồn đơn nháp của một xưởng; vượt thì báo (bi_cat) để lọc theo ngày,
# chứ không lặng lẽ cộng thiếu.
GIOI_HAN = 1000


def _require_si_read():
	if not frappe.has_permission("Sales Invoice", "read"):
		frappe.throw(_("Bạn không có quyền xem hoá đơn."), frappe.PermissionError)


def _khoa(s):
	"""Khoá so tên cột: bỏ dấu (cả "đ"), hạ chữ, bỏ gạch dưới."""
	t = unicodedata.normalize("NFD", cstr(s))
	t = "".join(c for c in t if not unicodedata.combining(c))
	return t.replace("đ", "d").replace("Đ", "d").lower().replace("_", "")


def _cot(doctype, ten):
	"""Tên cột THẬT trên bảng của `doctype` khớp `ten` theo khoá bỏ dấu, hoặc None."""
	try:
		cols = list(frappe.db.get_table_columns(doctype) or [])
	except Exception:  # noqa: BLE001
		cols = []
	k = _khoa(ten)
	for c in cols:
		if _khoa(c) == k and "`" not in c:
			return c
	return None


def _quy_cach(raw):
	"""`custom_quycach` trên Item có thể là "12", "12 hộp/thùng"… → số nguyên đầu tiên."""
	m = re.search(r"\d+", cstr(raw))
	return int(m.group()) if m else 0


@frappe.whitelist()
def get_don_cong(tu_ngay=None, den_ngay=None):
	"""Đơn NHÁP đã tick `custom_cộng_đơn` (lọc ngày đơn nếu có) kèm dòng hàng.

	Trả {orders: [{name, customer, customer_name, posting_date, po, noi_giao,
	company, items: [{item_code, item_name, qty, uom, quycach}]}], bi_cat, gioi_han}.
	"""
	_require_si_read()
	cot = _cot("Sales Invoice", TRUONG_CONG_DON)
	if not cot:
		frappe.throw(_(
			"Sales Invoice chưa có trường custom_cộng_đơn (ô tick “Cộng đơn”). "
			"Tạo trường kiểu Check tên đó trên Sales Invoice rồi tick các đơn cần đưa sản xuất."
		))

	conds = ["si.docstatus = 0", "COALESCE(si.is_return, 0) = 0", f"COALESCE(si.`{cot}`, 0) = 1"]
	p = {"lim": GIOI_HAN + 1}
	if tu_ngay:
		conds.append("si.posting_date >= %(tu)s")
		p["tu"] = getdate(tu_ngay)
	if den_ngay:
		conds.append("si.posting_date <= %(den)s")
		p["den"] = getdate(den_ngay)
	cot_po = _cot("Sales Invoice", "custom_po_")
	po = f"si.`{cot_po}`" if cot_po else "NULL"

	rows = frappe.db.sql(
		f"""
		SELECT si.name, si.customer, si.customer_name, si.posting_date, {po} AS po,
		       si.shipping_address_name AS noi_giao, si.company
		FROM `tabSales Invoice` si
		WHERE {" AND ".join(conds)}
		ORDER BY si.posting_date, si.customer, si.name
		LIMIT %(lim)s
		""",
		p,
		as_dict=True,
	)
	bi_cat = len(rows) > GIOI_HAN
	rows = rows[:GIOI_HAN]
	names = [r.name for r in rows]

	by = {}
	if names:
		items = frappe.db.sql(
			"""
			SELECT parent, item_code, item_name, qty, uom
			FROM `tabSales Invoice Item`
			WHERE parent IN %(n)s
			ORDER BY parent, idx
			""",
			{"n": names},
			as_dict=True,
		)
		codes = list({i.item_code for i in items if i.item_code})
		qc = {}
		cot_qc = _cot("Item", "custom_quycach")
		if codes and cot_qc:
			for r in frappe.db.sql(
				f"SELECT name, `{cot_qc}` AS qc FROM `tabItem` WHERE name IN %(c)s", {"c": codes}, as_dict=True
			):
				qc[r.name] = _quy_cach(r.qc)
		for i in items:
			by.setdefault(i.parent, []).append({
				"item_code": i.item_code,
				"item_name": i.item_name,
				"qty": flt(i.qty),
				"uom": i.uom,
				"quycach": qc.get(i.item_code, 0),
			})

	orders = [{
		"name": r.name,
		"customer": r.customer,
		"customer_name": r.customer_name or r.customer,
		"posting_date": str(r.posting_date) if r.posting_date else "",
		"po": r.po or "",
		"noi_giao": r.noi_giao or "",
		"company": r.company or "",
		"items": by.get(r.name, []),
	} for r in rows]
	return {"orders": orders, "bi_cat": bi_cat, "gioi_han": GIOI_HAN}
