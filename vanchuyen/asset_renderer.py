"""Tệp giao diện của /vc theo ĐƯỜNG DẪN MANG PHIÊN BẢN: /vc-assets/<phiên bản>/<tệp>. Cùng cách với cổng
/bc, /kd, /sx, /ketoan.

Vì sao không để ở /assets rồi gắn ?v=: trình duyệt và CDN giữ /assets một năm, mà `import '../lib/api.js'` trong JS không
mang theo ?v= của tệp gọi nó. Muốn gắn lại phải có import map, iPhone dưới iOS 16.4 không hiểu, nên cập nhật xong máy đó
vẫn chạy tệp cũ. Phiên bản nằm trong đường dẫn thì mọi import tương đối tự mang theo: máy nào cũng nhận trọn bản mới ngay
lần mở đầu.

- <phiên bản> là băm NỘI DUNG mọi tệp giao diện: chỉ đổi khi mã đổi, nên giữa hai lần cập nhật không máy nào phải tải
  lại tệp nào.
- Tệp đọc thẳng từ mã của app, không qua bản sao trong sites/assets.
- Tab mở từ trước lần cập nhật xin tệp theo phiên bản cũ: vẫn nhận nội dung đang có trên máy chủ, và không được giữ lại.
- Tab mở từ hồi còn dùng import map xin ở /assets/vanchuyen/vanchuyen/…: thư mục public/vanchuyen giữ
  nguyên chỗ nên vẫn chạy.

Đăng ký ở hooks.py (page_renderer). Frappe thử renderer của app trước mọi renderer có sẵn (website/path_resolver.py) và giữ
nguyên Cache-Control đặt ở đây; trả lời "public" thì không kèm cookie (app.py: process_response).
"""

import hashlib
import os

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

PREFIX = "vc-assets/"
HOOK = "vanchuyen.asset_renderer.VcAssetRenderer"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public", "vanchuyen")
MIME = {  # chỉ phục vụ hai loại này; tên kiểu khớp gzip_types trong nginx của bench
	".js": "application/javascript; charset=utf-8",
	".css": "text/css; charset=utf-8",
}

# (dấu của các tệp lúc băm, phiên bản) — thay cả cặp một lần, nhiều luồng cùng đọc không lẫn
_da_bam = (None, "")


def _tep():
	"""{đường dẫn tương đối: (đường dẫn đầy đủ, giờ sửa, cỡ)} của mọi tệp phục vụ được."""
	ra = {}
	for thu_muc, con, ten in os.walk(ROOT):
		con.sort()
		for t in sorted(ten):
			if os.path.splitext(t)[1] in MIME:
				full = os.path.join(thu_muc, t)
				st = os.stat(full)
				ra[os.path.relpath(full, ROOT).replace(os.sep, "/")] = (full, st.st_mtime_ns, st.st_size)
	return ra


def asset_version():
	"""12 ký tự đầu SHA-1 của (đường dẫn + nội dung) mọi tệp: các tiến trình cùng mã ra cùng phiên bản. Lần nào cũng xem
	lại giờ sửa và cỡ của từng tệp (chừng nửa mili giây), có tệp đổi mới đọc lại nội dung."""
	global _da_bam
	tep = _tep()
	dau, ver = _da_bam
	if dau != tep:
		h = hashlib.sha1()
		for rel, (full, *_st) in tep.items():
			with open(full, "rb") as f:
				h.update(rel.encode() + b"\0" + f.read() + b"\0")
		ver = h.hexdigest()[:12]
		_da_bam = (tep, ver)
	return ver


def asset_base():
	"""Tiền tố địa chỉ của mọi tệp giao diện, cho vc.html: /vc-assets/<phiên bản>.

	Frappe giữ danh sách hook trong Redis. Cập nhật mã rồi chỉ `bench restart`, không `migrate` hay `clear-cache`, thì danh
	sách đó chưa có renderer này: mọi tệp ở đây trả 404, trang trắng. Trang tự bỏ bản nhớ đó, kèm danh sách
	địa chỉ đã trả 404."""
	if HOOK not in frappe.get_hooks("page_renderer"):
		frappe.cache.delete_value(["app_hooks", "website_404"])
	return f"/{PREFIX}{asset_version()}"


class VcAssetRenderer(BaseRenderer):
	def can_render(self):
		return self.path.startswith(PREFIX)

	def render(self):
		ver, _s, rel = self.path[len(PREFIX):].partition("/")
		tep = _tep().get(rel)  # chỉ những tệp có trong danh sách: không cách ghép đường dẫn nào ra được ngoài thư mục
		if not tep:
			return Response("Not Found", status=404, mimetype="text/plain", headers={"Cache-Control": "no-cache"})
		with open(tep[0], "rb") as f:
			data = f.read()
		resp = Response(data, headers={
			"Content-Type": MIME[os.path.splitext(rel)[1]],
			# Đọc tệp xong mới hỏi phiên bản: tệp vừa đổi giữa chừng thì phiên bản cũng khác, nội dung mới không bị giữ một
			# năm dưới địa chỉ cũ
			"Cache-Control": "public, max-age=31536000, immutable" if ver == asset_version() else "no-cache",
			"X-Content-Type-Options": "nosniff",
		})
		resp.set_etag(hashlib.sha1(data).hexdigest())
		return resp.make_conditional(frappe.local.request)  # chưa đổi so với bản máy khách đang giữ → 304
