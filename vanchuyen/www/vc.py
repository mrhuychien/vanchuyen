"""Controller www page /vc. Bơm VC_CONTEXT (role, driver, csrf) cho SPA.
Chưa login → redirect /login?redirect-to=/vc. Không role nào → trang 'không có quyền'."""

import frappe

from vanchuyen.api.guards import vai_tro_vc
from vanchuyen.asset_renderer import asset_base

SHELL_BUILD = "2026-12-28-p8-duongdan"


def get_context(context):
	context.no_cache = 1

	# Đăng nhập QR: /vc?k=<token> → tìm Driver theo token → login_as (không cần mật khẩu).
	# Token 40 ký tự ngẫu nhiên; tài khoản khoá (enabled=0) thì bỏ qua.
	# KHÔNG redirect sau login_as (Set-Cookie không sống sót qua Redirect → mất đăng nhập).
	# Bám theo `user` cục bộ: sau login_as, frappe.session.user có thể CHƯA cập nhật ngay
	# trong request này → nếu đọc lại sẽ thấy Guest và bị bật về /login. Cookie phiên vẫn được
	# login_as ghi vào response nên các request sau (API của SPA) đã xác thực bình thường.
	user = frappe.session.user
	if user == "Guest":
		token = frappe.form_dict.get("k")
		if token:
			drv = frappe.db.get_value("Driver", {"custom_login_token": token}, ["custom_user"], as_dict=True)
			if drv and drv.custom_user and frappe.db.get_value("User", drv.custom_user, "enabled"):
				frappe.local.login_manager.login_as(drv.custom_user)
				user = drv.custom_user

	if user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/vc"
		raise frappe.Redirect

	# Vai trò (điều phối / lái xe qua role HOẶC Driver link / điều hành = quyền ghi Sales Invoice)
	# tính ở guards.vai_tro_vc — cùng hàm với ô "Vận chuyển" trên trang chủ Desk, nên ai thấy ô
	# thì cũng vào được đây, và ngược lại.
	v = vai_tro_vc(user)

	try:
		csrf = frappe.sessions.get_csrf_token()
	except Exception:
		csrf = ""

	context.vc_context = {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"is_dieu_phoi": v["is_dieu_phoi"],
		"is_lai_xe": v["is_lai_xe"],
		"is_dieu_hanh": v["is_dieu_hanh"],
		"is_admin": v["is_admin"],
		"driver_name": v["driver_name"],
		"csrfToken": csrf,
		"shellBuild": SHELL_BUILD,
	}
	context.has_role = v["vao_duoc"]
	# Mọi tệp giao diện nạp từ /vc-assets/<băm nội dung các tệp>/…
	context.asset_base = asset_base()
	return context
