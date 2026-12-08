"""Guards dùng chung cho mọi whitelisted method. Gọi Ở DÒNG ĐẦU mỗi method.

Nguyên tắc: Lái Xe = zero DocType permission; mọi truy cập qua method có guard.
Chỉ Điều Phối tạo/submit/hoàn thành/hủy chuyến — guard cứng server, không chỉ ẩn nút."""

import frappe
from frappe import _

DIEU_PHOI_ROLE = "Điều Phối Vận Chuyển"
LAI_XE_ROLE = "Lái Xe"


def vai_tro_vc(user):
	"""Vai trò trên portal /vc — MỘT nguồn cho cả vc.py (ai vào được, thấy tab nào) lẫn ô
	"Vận chuyển" trên trang chủ Desk (has_app_permission), để hai nơi không bao giờ lệch nhau.

	Lái xe / tổ trưởng dùng tài khoản Website User; một số cấu hình Frappe không giữ role tuỳ
	biến trên Website User → nhận diện QUA Driver link (nguồn tin cậy) thay vì chỉ role.
	Điều hành = admin logistics đã có quyền ghi Sales Invoice."""
	roles = set(frappe.get_roles(user))
	drv = frappe.db.get_value("Driver", {"custom_user": user}, ["name", "custom_is_to_truong"], as_dict=True)
	v = {
		"is_dieu_phoi": DIEU_PHOI_ROLE in roles or bool(drv and drv.custom_is_to_truong),
		"is_lai_xe": LAI_XE_ROLE in roles or bool(drv),
		"is_dieu_hanh": bool(frappe.has_permission("Sales Invoice", "write", user=user)),
		"is_admin": user == "Administrator" or "System Manager" in roles,
		"driver_name": drv.name if drv else None,
	}
	v["vao_duoc"] = v["is_dieu_phoi"] or v["is_lai_xe"] or v["is_dieu_hanh"]
	return v


def has_app_permission():
	"""Hook `add_to_apps_screen.has_permission` (hooks.py): ô "Vận chuyển" trên trang chủ Desk chỉ
	hiện với người mở được /vc — đúng luật của vc.py (vai_tro_vc).

	KHÔNG được throw: Frappe gọi hook này cho MỌI người dùng lúc dựng trang chủ Desk, và v16 gọi
	thẳng không bọc try — một lỗi ở đây (vd. site chưa migrate field Driver.custom_user) làm hỏng
	trang chủ Desk của tất cả mọi người. Lỗi thì coi như không có ô; /vc vẫn tự báo lỗi riêng."""
	user = frappe.session.user
	if not user or user == "Guest":
		return False
	try:
		return bool(vai_tro_vc(user)["vao_duoc"])
	except Exception:
		return False


def is_admin(user=None):
	"""Administrator hoặc System Manager = quản trị viên (được làm mọi thao tác quản lý)."""
	user = user or frappe.session.user
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def require_admin():
	"""Chỉ quản trị viên (Administrator / System Manager)."""
	if not is_admin():
		frappe.throw(_("Chỉ quản trị viên được phép thao tác này."), frappe.PermissionError)


def is_to_truong(user=None):
	"""Tổ trưởng = có role Điều Phối HOẶC Driver gắn cờ custom_is_to_truong.

	Cờ trên Driver là nguồn tin cậy: tài khoản portal là Website User, một số cấu hình
	Frappe không giữ role tuỳ biến trên Website User → không thể chỉ dựa vào role."""
	user = user or frappe.session.user
	if DIEU_PHOI_ROLE in frappe.get_roles(user):
		return True
	return bool(frappe.db.get_value("Driver", {"custom_user": user, "custom_is_to_truong": 1}, "name"))


def require_dieu_phoi():
	"""Throw PermissionError nếu không phải tổ trưởng (role Điều Phối / cờ Driver) hay quản trị viên."""
	if not is_to_truong() and not is_admin():
		frappe.throw(_("Chỉ Điều Phối Vận Chuyển được phép thao tác này."), frappe.PermissionError)


def can_quan_ly_xe(user=None):
	"""Quản lý xe = tổ trưởng (role Điều Phối / cờ Driver), điều hành (có quyền ghi
	Sales Invoice — cùng cổng với các view điều hành) hoặc quản trị viên.
	Lái xe thường KHÔNG vào được."""
	user = user or frappe.session.user
	return is_to_truong(user) or is_admin(user) or bool(frappe.has_permission("Sales Invoice", "write", user=user))


def require_quan_ly_xe():
	"""Throw PermissionError nếu không được quản lý xe (xem can_quan_ly_xe)."""
	if not can_quan_ly_xe():
		frappe.throw(_("Bạn không có quyền quản lý xe."), frappe.PermissionError)


def require_driver():
	"""Trả về Driver.name có custom_user == session user; throw nếu không map được."""
	driver = frappe.db.get_value("Driver", {"custom_user": frappe.session.user}, "name")
	if not driver:
		frappe.throw(
			_("Tài khoản của bạn chưa được gán cho lái xe nào. Liên hệ điều phối."),
			frappe.PermissionError,
		)
	return driver


def require_own_trip(trip_name):
	"""Driver của session phải là lái xe của chuyến. Trả về Driver.name."""
	driver = require_driver()
	lai_xe = frappe.db.get_value("Chuyen Xe", trip_name, "lai_xe")
	if not lai_xe or lai_xe != driver:
		frappe.throw(_("Chuyến này không thuộc về bạn."), frappe.PermissionError)
	return driver
