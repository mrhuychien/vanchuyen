#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""am_lich_check — LỊCH ÂM của "Quỹ dầu" (phần đầu màn #/tra-cuoc) theo giờ VIỆT NAM, không theo lịch Trung Quốc.

Con bug: `solarToLunar` trong views/quy-dau.js đổi dương → âm bằng bảng LUNAR_INFO của lịch TRUNG QUỐC (tính cho
kinh tuyến 120°Đ, UTC+8). Lịch Việt Nam tính cho 105°Đ (UTC+7): điểm sóc rơi vào 16:00–17:00 UTC là đã sang ngày ở
Bắc Kinh mà chưa sang ngày ở Hà Nội → CẢ THÁNG âm lệch một ngày. 2020–2035 sai 150 ngày trong 5 tháng âm (12/2020–
01/2021, 02–03/2030 — Tết 2030 hiện 03/02 thay vì 02/02 —, 04–05/2031 — tháng 3 nhuận bắt đầu 21/04 chứ không phải
22/04 —, 03–04/2032, 09–10/2034); có năm lệch cả tháng nhuận (1987: Việt Nam nhuận tháng 7, Trung Quốc nhuận tháng 6)
hay cả Tết (1985: Việt Nam 21/01, Trung Quốc 20/02). Sai ở cả ba chỗ hiện âm lịch: đầu lịch "Tháng … — can chi", số
âm nhỏ dưới mỗi ô ngày, nhãn "(ngày/tháng ÂL)" cạnh từng nhóm ngày của danh sách chi.

Đáp số đối chiếu (TET, THANG, NHUAN, KHAC_TQ bên dưới) sinh MỘT LẦN từ phép tính thiên văn ĐỘC LẬP ở UTC+7 — KHÔNG
lấy từ mã đang kiểm.

════════════════════════════════════════════════════════════════════════════
NHỮNG ĐIỀU LỊCH ÂM HỨA
════════════════════════════════════════════════════════════════════════════

(a) Tết (mùng 1 tháng Giêng, không nhuận) mọi năm 1984–2045 rơi ĐÚNG ngày Việt Nam và không rơi vào ngày nào khác
    của tháng 1–2; năm âm (`year`, để tính can chi) đổi đúng ngày Tết.
(b) Mọi tháng âm bắt đầu trong 1984–2045: mùng 1 = ngày của điểm sóc theo giờ Việt Nam (sóc + 7 giờ), đúng số tháng /
    nhuận / năm; hôm trước là ngày 29 hoặc 30 (đúng độ dài tháng trước). Từng ngày 1984–2045 khớp tham chiếu.
(c) Tháng nhuận 1984–2045 đúng số tháng, bắt đầu đúng ngày, nhuận trọn tháng; không ngày nào khác bị gắn nhuận.
(d) Những chỗ Việt Nam khác Trung Quốc ra phía VIỆT NAM: 02/02/2030 là 1/1, 03/02/2030 là 2/1; 17/02/2007 và
    21/01/1985 là 1/1; 21/04/2031 là mùng 1 tháng 3 nhuận; 14/12/2020 là 1/11; 1987 nhuận tháng 7 (không phải 6).
(e) Năm âm hai bên Tết 2030: 01/02/2030 → 2029, 02/02/2030 → 2030; canChi(2030) = "Canh Tuất".
(f) Ngày ngoài dải 1900–2100 không ném lỗi (trả toàn số 0 như trước). Trong dải: không ném lỗi, đúng dạng
    { year, month, day, isLeap }, ngày âm nối liền, tháng / nhuận / năm nối đúng, Tết mỗi năm đúng một lần trong
    21/01–20/02.
(g) Màn THẬT #/tra-cuoc trong Chromium, đồng hồ trình duyệt cố định 02/02/2030 (giờ VN): lịch mở 02/2030, ô ngày 2
    ghi "1/1", ô ngày 3 ghi "2", đầu lịch "Tháng Chạp — Kỷ Dậu" (đầu lịch lấy âm lịch của NGÀY 1 tháng dương:
    1/2/2030 = 29 tháng Chạp năm Kỷ Dậu), mọi ô của lưới khớp tham chiếu, nhãn âm trong danh sách chi đúng; bấm ›
    qua 12/2030 và 01/2031 (mọi ô khớp tham chiếu, kể cả ô mờ thuộc NĂM SAU / NĂM TRƯỚC), tới 04/2031 (ô 21 ghi
    "3/1" — mùng 1 tháng 3 nhuận) và 05/2031 (đầu lịch "Tháng Ba nhuận — Tân Hợi"). Không lỗi trang / console /
    HTTP, không request nào ra ngoài.

Cách chạy phần lịch: cắt khối `// ===== LUNAR =====` … `// ===== HẾT LUNAR =====` của quy-dau.js ra một .mjs tạm (thêm
dòng export), chạy bằng node cho MỌI ngày 1900–2100 rồi so. Phần giao diện: shell.js + import map của vc.html +
shell.css thật (dựng trang bằng hàm của `thu_hoi_ui_check`), chỉ `frappe.call` là giả; trình duyệt lái bằng playwright
của NODE — máy kiểm có playwright cho node (bộ giao diện của bc cũng dùng) chứ không có cho Python. Không mở cổng nào:
mọi request do playwright trả thẳng từ đĩa, request ra ngoài bị chặn và ghi lại.

Thử phá (đã làm khi viết, mỗi lần đỏ ĐÚNG mục): múi giờ 8 thay 7; đặt lại bảng lịch Trung Quốc cũ; chỉ điểm sóc,
hay chỉ kinh độ Mặt Trời tính theo giờ +8 (cái sau chỉ đỏ Tết 1985 và nhuận 1987); bỏ cờ nhuận; bỏ dòng "tháng 11,
Chạp thuộc năm trước"; ngày âm lệch 1; bỏ bước chống "ngày 0" (chỉ mục toàn dải đỏ: 07/05/2054, 09/04/2062); ném lỗi
ngoài dải; khối LUNAR gọi hàm nằm ngoài khối; mất dòng đóng khối; đầu lịch lấy ngày 2 thay ngày 1; ô mùng 1 ghi
"ngày/tháng" thay "tháng/ngày" (Tết 1/1 không lộ — tháng 3 nhuận 2031 mới lộ); ô mờ của lưới tháng 1 / tháng 12
lấy sai năm (chỉ lưới 01/2031, 12/2030 lộ); điểm sóc sớm 144 giây (chỉ lật tháng 8/1998 — mục TỪNG NGÀY lộ).

Chạy KHÔNG cần bench:
    python3 docs/verified/am_lich_check.py [--shots THƯ_MỤC]
Không có node thì BỎ QUA (thoát 0). Có node mà thiếu playwright cho node / Chromium ở /opt/pw-browsers thì chỉ bỏ qua
phần giao diện (nói rõ), phần lịch vẫn chạy.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from bisect import bisect_right
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from thu_hoi_ui_check import DIEU_HANH, PUB, build_page_parts, chromium_path, page_html  # noqa: E402

QUY_DAU = os.path.join(PUB, "views", "quy-dau.js")
DAU_KHOI, CUOI_KHOI = "// ===== LUNAR =====", "// ===== HẾT LUNAR ====="

# ═══ ĐÁP SỐ ĐỐI CHIẾU ═══════════════════════════════════════════════════════════════════════════════════════════
# Sinh MỘT LẦN từ phép tính thiên văn ĐỘC LẬP ở UTC+7 (PyEphem; Meeus viết tay và Skyfield + JPL DE421 cho ra y hệt):
# mọi điểm sóc và trung khí 1983–2046; mùng 1 = ngày (giờ VN) của điểm sóc; tháng 11 = tháng chứa ngày Đông chí; năm
# 13 tháng thì tháng nhuận = tháng đầu tiên không có trung khí. KHÔNG tính bằng mã đang kiểm — mã ra khác thì mã sai,
# đừng sửa số ở đây theo mã.

# Mùng 1 Tết (giờ Việt Nam) 1984–2045.
TET = """
1984-02-02 1985-01-21 1986-02-09 1987-01-29 1988-02-17 1989-02-06 1990-01-27 1991-02-15
1992-02-04 1993-01-23 1994-02-10 1995-01-31 1996-02-19 1997-02-07 1998-01-28 1999-02-16
2000-02-05 2001-01-24 2002-02-12 2003-02-01 2004-01-22 2005-02-09 2006-01-29 2007-02-17
2008-02-07 2009-01-26 2010-02-14 2011-02-03 2012-01-23 2013-02-10 2014-01-31 2015-02-19
2016-02-08 2017-01-28 2018-02-16 2019-02-05 2020-01-25 2021-02-12 2022-02-01 2023-01-22
2024-02-10 2025-01-29 2026-02-17 2027-02-06 2028-01-26 2029-02-13 2030-02-02 2031-01-23
2032-02-11 2033-01-31 2034-02-19 2035-02-08 2036-01-28 2037-02-15 2038-02-04 2039-01-24
2040-02-12 2041-02-01 2042-01-22 2043-02-10 2044-01-30 2045-02-17
"""

# Mùng 1 của MỌI tháng âm bắt đầu trong 1984–2045 (kèm tháng 11 cuối 1983 — tháng chứa 01/01/1984).
# Mỗi mục "tháng-ngày dương:tháng âm", "n" = tháng nhuận.
THANG = """
1983: 12-04:11
1984: 01-03:12 02-02:1 03-03:2 04-01:3 05-01:4 05-30:5 06-29:6 07-28:7 08-27:8 09-25:9 10-24:10 11-23:11 12-22:12
1985: 01-21:1 02-20:2 03-21:2n 04-20:3 05-20:4 06-18:5 07-18:6 08-16:7 09-15:8 10-14:9 11-12:10 12-12:11
1986: 01-10:12 02-09:1 03-10:2 04-09:3 05-09:4 06-07:5 07-07:6 08-06:7 09-04:8 10-04:9 11-02:10 12-01:11 12-31:12
1987: 01-29:1 02-28:2 03-29:3 04-28:4 05-27:5 06-26:6 07-26:7 08-24:7n 09-23:8 10-23:9 11-21:10 12-21:11
1988: 01-19:12 02-17:1 03-18:2 04-16:3 05-16:4 06-14:5 07-14:6 08-12:7 09-11:8 10-11:9 11-09:10 12-09:11
1989: 01-08:12 02-06:1 03-08:2 04-06:3 05-05:4 06-04:5 07-03:6 08-01:7 08-31:8 09-30:9 10-29:10 11-28:11 12-28:12
1990: 01-27:1 02-25:2 03-27:3 04-25:4 05-24:5 06-23:5n 07-22:6 08-20:7 09-19:8 10-18:9 11-17:10 12-17:11
1991: 01-16:12 02-15:1 03-16:2 04-15:3 05-14:4 06-12:5 07-12:6 08-10:7 09-08:8 10-08:9 11-06:10 12-06:11
1992: 01-05:12 02-04:1 03-04:2 04-03:3 05-03:4 06-01:5 06-30:6 07-30:7 08-28:8 09-26:9 10-26:10 11-24:11 12-24:12
1993: 01-23:1 02-21:2 03-23:3 04-22:3n 05-21:4 06-20:5 07-19:6 08-18:7 09-16:8 10-15:9 11-14:10 12-13:11
1994: 01-12:12 02-10:1 03-12:2 04-11:3 05-11:4 06-09:5 07-09:6 08-07:7 09-06:8 10-05:9 11-03:10 12-03:11
1995: 01-01:12 01-31:1 03-01:2 03-31:3 04-30:4 05-29:5 06-28:6 07-27:7 08-26:8 09-24:8n 10-24:9 11-22:10 12-22:11
1996: 01-20:12 02-19:1 03-19:2 04-18:3 05-17:4 06-16:5 07-15:6 08-14:7 09-13:8 10-12:9 11-11:10 12-10:11
1997: 01-09:12 02-07:1 03-09:2 04-07:3 05-07:4 06-05:5 07-05:6 08-03:7 09-02:8 10-01:9 10-31:10 11-30:11 12-29:12
1998: 01-28:1 02-27:2 03-28:3 04-26:4 05-26:5 06-24:5n 07-23:6 08-22:7 09-21:8 10-20:9 11-19:10 12-19:11
1999: 01-17:12 02-16:1 03-18:2 04-16:3 05-15:4 06-14:5 07-13:6 08-11:7 09-10:8 10-09:9 11-08:10 12-08:11
2000: 01-07:12 02-05:1 03-06:2 04-05:3 05-04:4 06-02:5 07-02:6 07-31:7 08-29:8 09-28:9 10-27:10 11-26:11 12-26:12
2001: 01-24:1 02-23:2 03-25:3 04-23:4 05-23:4n 06-21:5 07-21:6 08-19:7 09-17:8 10-17:9 11-15:10 12-15:11
2002: 01-13:12 02-12:1 03-14:2 04-13:3 05-12:4 06-11:5 07-10:6 08-09:7 09-07:8 10-06:9 11-05:10 12-04:11
2003: 01-03:12 02-01:1 03-03:2 04-02:3 05-01:4 05-31:5 06-30:6 07-29:7 08-28:8 09-26:9 10-25:10 11-24:11 12-23:12
2004: 01-22:1 02-20:2 03-21:2n 04-19:3 05-19:4 06-18:5 07-17:6 08-16:7 09-14:8 10-14:9 11-12:10 12-12:11
2005: 01-10:12 02-09:1 03-10:2 04-09:3 05-08:4 06-07:5 07-06:6 08-05:7 09-04:8 10-03:9 11-02:10 12-01:11 12-31:12
2006: 01-29:1 02-28:2 03-29:3 04-28:4 05-27:5 06-25:6 07-25:7 08-24:7n 09-22:8 10-22:9 11-21:10 12-20:11
2007: 01-19:12 02-17:1 03-19:2 04-17:3 05-17:4 06-15:5 07-14:6 08-13:7 09-11:8 10-11:9 11-10:10 12-10:11
2008: 01-08:12 02-07:1 03-08:2 04-06:3 05-05:4 06-04:5 07-03:6 08-01:7 08-31:8 09-29:9 10-29:10 11-27:11 12-27:12
2009: 01-26:1 02-25:2 03-26:3 04-25:4 05-24:5 06-23:5n 07-22:6 08-20:7 09-19:8 10-18:9 11-17:10 12-16:11
2010: 01-15:12 02-14:1 03-16:2 04-14:3 05-14:4 06-12:5 07-12:6 08-10:7 09-08:8 10-08:9 11-06:10 12-06:11
2011: 01-04:12 02-03:1 03-05:2 04-03:3 05-03:4 06-02:5 07-01:6 07-31:7 08-29:8 09-27:9 10-27:10 11-25:11 12-25:12
2012: 01-23:1 02-22:2 03-22:3 04-21:4 05-21:4n 06-19:5 07-19:6 08-17:7 09-16:8 10-15:9 11-14:10 12-13:11
2013: 01-12:12 02-10:1 03-12:2 04-10:3 05-10:4 06-08:5 07-08:6 08-07:7 09-05:8 10-05:9 11-03:10 12-03:11
2014: 01-01:12 01-31:1 03-01:2 03-31:3 04-29:4 05-29:5 06-27:6 07-27:7 08-25:8 09-24:9 10-24:9n 11-22:10 12-22:11
2015: 01-20:12 02-19:1 03-20:2 04-19:3 05-18:4 06-16:5 07-16:6 08-14:7 09-13:8 10-13:9 11-12:10 12-11:11
2016: 01-10:12 02-08:1 03-09:2 04-07:3 05-07:4 06-05:5 07-04:6 08-03:7 09-01:8 10-01:9 10-31:10 11-29:11 12-29:12
2017: 01-28:1 02-26:2 03-28:3 04-26:4 05-26:5 06-24:6 07-23:6n 08-22:7 09-20:8 10-20:9 11-18:10 12-18:11
2018: 01-17:12 02-16:1 03-17:2 04-16:3 05-15:4 06-14:5 07-13:6 08-11:7 09-10:8 10-09:9 11-07:10 12-07:11
2019: 01-06:12 02-05:1 03-06:2 04-05:3 05-05:4 06-03:5 07-03:6 08-01:7 08-30:8 09-29:9 10-28:10 11-26:11 12-26:12
2020: 01-25:1 02-23:2 03-24:3 04-23:4 05-23:4n 06-21:5 07-21:6 08-19:7 09-17:8 10-17:9 11-15:10 12-14:11
2021: 01-13:12 02-12:1 03-13:2 04-12:3 05-12:4 06-10:5 07-10:6 08-08:7 09-07:8 10-06:9 11-05:10 12-04:11
2022: 01-03:12 02-01:1 03-03:2 04-01:3 05-01:4 05-30:5 06-29:6 07-29:7 08-27:8 09-26:9 10-25:10 11-24:11 12-23:12
2023: 01-22:1 02-20:2 03-22:2n 04-20:3 05-19:4 06-18:5 07-18:6 08-16:7 09-15:8 10-15:9 11-13:10 12-13:11
2024: 01-11:12 02-10:1 03-10:2 04-09:3 05-08:4 06-06:5 07-06:6 08-04:7 09-03:8 10-03:9 11-01:10 12-01:11 12-31:12
2025: 01-29:1 02-28:2 03-29:3 04-28:4 05-27:5 06-25:6 07-25:6n 08-23:7 09-22:8 10-21:9 11-20:10 12-20:11
2026: 01-19:12 02-17:1 03-19:2 04-17:3 05-17:4 06-15:5 07-14:6 08-13:7 09-11:8 10-10:9 11-09:10 12-09:11
2027: 01-08:12 02-06:1 03-08:2 04-07:3 05-06:4 06-05:5 07-04:6 08-02:7 09-01:8 09-30:9 10-29:10 11-28:11 12-28:12
2028: 01-26:1 02-25:2 03-26:3 04-25:4 05-24:5 06-23:5n 07-22:6 08-20:7 09-19:8 10-18:9 11-16:10 12-16:11
2029: 01-15:12 02-13:1 03-15:2 04-14:3 05-13:4 06-12:5 07-11:6 08-10:7 09-08:8 10-08:9 11-06:10 12-05:11
2030: 01-04:12 02-02:1 03-04:2 04-03:3 05-02:4 06-01:5 07-01:6 07-30:7 08-29:8 09-27:9 10-27:10 11-25:11 12-25:12
2031: 01-23:1 02-21:2 03-23:3 04-21:3n 05-21:4 06-20:5 07-19:6 08-18:7 09-17:8 10-16:9 11-15:10 12-14:11
2032: 01-13:12 02-11:1 03-11:2 04-10:3 05-09:4 06-08:5 07-07:6 08-06:7 09-05:8 10-04:9 11-03:10 12-03:11
2033: 01-01:12 01-31:1 03-01:2 03-31:3 04-29:4 05-28:5 06-27:6 07-26:7 08-25:8 09-23:9 10-23:10 11-22:11 12-22:11n
2034: 01-20:12 02-19:1 03-20:2 04-19:3 05-18:4 06-16:5 07-16:6 08-14:7 09-12:8 10-12:9 11-11:10 12-11:11
2035: 01-09:12 02-08:1 03-10:2 04-08:3 05-08:4 06-06:5 07-05:6 08-04:7 09-02:8 10-01:9 10-31:10 11-30:11 12-29:12
2036: 01-28:1 02-27:2 03-28:3 04-26:4 05-26:5 06-24:6 07-23:6n 08-22:7 09-20:8 10-19:9 11-18:10 12-17:11
2037: 01-16:12 02-15:1 03-17:2 04-15:3 05-15:4 06-14:5 07-13:6 08-11:7 09-10:8 10-09:9 11-07:10 12-07:11
2038: 01-05:12 02-04:1 03-06:2 04-04:3 05-04:4 06-03:5 07-02:6 08-01:7 08-30:8 09-29:9 10-28:10 11-26:11 12-26:12
2039: 01-24:1 02-23:2 03-25:3 04-23:4 05-23:5 06-22:5n 07-21:6 08-20:7 09-18:8 10-18:9 11-16:10 12-15:11
2040: 01-14:12 02-12:1 03-13:2 04-11:3 05-11:4 06-10:5 07-09:6 08-08:7 09-06:8 10-06:9 11-05:10 12-04:11
2041: 01-03:12 02-01:1 03-02:2 04-01:3 04-30:4 05-30:5 06-28:6 07-28:7 08-26:8 09-25:9 10-25:10 11-24:11 12-23:12
2042: 01-22:1 02-20:2 03-22:2n 04-20:3 05-19:4 06-18:5 07-17:6 08-16:7 09-14:8 10-14:9 11-13:10 12-12:11
2043: 01-11:12 02-10:1 03-11:2 04-10:3 05-09:4 06-07:5 07-07:6 08-05:7 09-03:8 10-03:9 11-02:10 12-01:11 12-31:12
2044: 01-30:1 02-29:2 03-29:3 04-28:4 05-27:5 06-25:6 07-25:7 08-23:7n 09-21:8 10-21:9 11-19:10 12-19:11
2045: 01-18:12 02-17:1 03-19:2 04-17:3 05-17:4 06-15:5 07-14:6 08-13:7 09-11:8 10-10:9 11-09:10 12-08:11
"""

# Tháng nhuận bắt đầu trong 1984–2045: (mùng 1, nhuận tháng mấy, số ngày).
NHUAN = [
    ("1985-03-21", 2, 30),
    ("1987-08-24", 7, 30),
    ("1990-06-23", 5, 29),
    ("1993-04-22", 3, 29),
    ("1995-09-24", 8, 30),
    ("1998-06-24", 5, 29),
    ("2001-05-23", 4, 29),
    ("2004-03-21", 2, 29),
    ("2006-08-24", 7, 29),
    ("2009-06-23", 5, 29),
    ("2012-05-21", 4, 29),
    ("2014-10-24", 9, 29),
    ("2017-07-23", 6, 30),
    ("2020-05-23", 4, 29),
    ("2023-03-22", 2, 29),
    ("2025-07-25", 6, 29),
    ("2028-06-23", 5, 29),
    ("2031-04-21", 3, 30),
    ("2033-12-22", 11, 29),
    ("2036-07-23", 6, 30),
    ("2039-06-22", 5, 29),
    ("2042-03-22", 2, 29),
    ("2044-08-23", 7, 29),
]

# Những ngày lịch Việt Nam KHÁC lịch Trung Quốc: (ngày dương, (ngày, tháng, nhuận, năm âm) phía VN, ghi chú).
KHAC_TQ = [
    ("2030-02-02", (1, 1, False, 2030), "Tết 2030; lịch Trung Quốc: 30 tháng Chạp"),
    ("2030-02-03", (2, 1, False, 2030), "lịch Trung Quốc: mùng 1 Tết"),
    ("2007-02-17", (1, 1, False, 2007), "Tết 2007; Trung Quốc: Tết 18/02"),
    ("1985-01-21", (1, 1, False, 1985), "Tết 1985; Trung Quốc: Tết 20/02 (Đông chí 1984 khác ngày → khác tháng 11)"),
    ("2031-04-21", (1, 3, True, 2031), "mùng 1 tháng 3 nhuận; Trung Quốc: 22/04"),
    ("2020-12-14", (1, 11, False, 2020), "mùng 1 tháng 11; Trung Quốc: 15/12"),
    ("1987-07-26", (1, 7, False, 1987), "tháng 7 thường; Trung Quốc: mùng 1 tháng 6 nhuận"),
    ("1987-08-24", (1, 7, True, 1987), "mùng 1 tháng 7 nhuận; Trung Quốc: tháng 7 thường"),
]

# Đầu lịch = âm lịch của NGÀY 1 tháng dương (renderCalendar gọi solarToLunar(năm, tháng, 1)):
# 1/2/2030 = 29 tháng Chạp năm Kỷ Dậu (2029); 1/4/2031 = 10 tháng Ba; 1/5/2031 = 11 tháng Ba nhuận, năm Tân Hợi.
DAU_LICH = {"2030-02": "Tháng Chạp — Kỷ Dậu", "2031-04": "Tháng Ba — Tân Hợi", "2031-05": "Tháng Ba nhuận — Tân Hợi"}

# Ngoài dải 1900–2100 (cả dữ liệu rỗng): không ném lỗi, trả toàn số 0 như trước.
NGOAI_DAI = [[1899, 12, 31], [2101, 1, 1], [1000, 6, 15], [9999, 12, 31], [0, 1, 1], [-44, 3, 15], [None, None, None]]
SWEEP = (date(1900, 1, 1), date(2100, 12, 31))  # chạy solarToLunar cho MỌI ngày trong dải này


def _d(s):
    return date.fromisoformat(s)


TET_NGAY = {int(s[:4]): _d(s) for s in TET.split()}
MUNG_MOT = []  # (ngày dương, tháng âm, nhuận) theo thứ tự
for _dong in THANG.strip().splitlines():
    _nam, _muc = _dong.split(":", 1)
    for _m in _muc.split():
        _md, _th = _m.split(":")
        MUNG_MOT.append((_d(f"{_nam}-{_md}"), int(_th.rstrip("n")), _th.endswith("n")))
_TET_SAP = sorted(TET_NGAY.values())
_MM_NGAY = [x[0] for x in MUNG_MOT]


def _kiem_dap_so():
    """Chống gõ nhầm bảng đáp số: số năm, thứ tự, độ dài tháng, tháng nối tháng, khớp TET / NHUAN."""
    assert sorted(TET_NGAY) == list(range(1984, 2046)) and _TET_SAP == [TET_NGAY[y] for y in sorted(TET_NGAY)]
    for (s0, t0, n0), (s1, t1, n1) in zip(MUNG_MOT, MUNG_MOT[1:]):
        assert (s1 - s0).days in (29, 30), s1
        assert (t1 == t0 and n1 and not n0) or (not n1 and t1 == t0 % 12 + 1), s1
    assert MUNG_MOT[0][0] <= date(1984, 1, 1) < MUNG_MOT[1][0] and MUNG_MOT[-1][0] <= date(2045, 12, 31)
    assert [s for s, t, n in MUNG_MOT if t == 1 and not n] == [TET_NGAY[y] for y in range(1984, 2046)]
    nhuan = [(s.isoformat(), t, (s1 - s).days) for (s, t, n), (s1, _, _) in zip(MUNG_MOT, MUNG_MOT[1:]) if n]
    assert nhuan == NHUAN, nhuan


def nam_am(d):
    """Năm âm của ngày d = năm của Tết gần nhất không sau d (theo bảng TET); trước Tết 1984 là 1983."""
    i = bisect_right(_TET_SAP, d)
    return _TET_SAP[i - 1].year if i else _TET_SAP[0].year - 1


def am_tham_chieu(d):
    """(ngày, tháng, nhuận, năm âm) tham chiếu của ngày d trong 04/12/1983 – 31/12/2045."""
    s, thang, nhuan = MUNG_MOT[bisect_right(_MM_NGAY, d) - 1]
    return ((d - s).days + 1, thang, nhuan, nam_am(d))


def cac_ngay(tu, den):
    """Các ngày từ `tu` tới `den` (gồm cả hai đầu)."""
    return [tu + timedelta(i) for i in range((den - tu).days + 1)]


def vn(d):
    return d.strftime("%d/%m/%Y")


def am(x):
    if not x:
        return "—"
    return f"{x[0]}/{x[1]}{' nhuận' if x[2] else ''}/{x[3]}"


# ═══ CHẠY KHỐI LUNAR BẰNG NODE ══════════════════════════════════════════════════════════════════════════════════
# Một lượt: mọi ngày trong SWEEP (ngày âm dạng [ngày, tháng, nhuận 0/1, năm]; lỗi / sai dạng → {"loi": …}),
# các ngày ngoài dải (trả nguyên đối tượng) và canChi của vài năm.
CHAY_JS = r"""
import { readFileSync } from "fs";
import { solarToLunar, canChi } from "./am_lich.mjs";
const q = JSON.parse(readFileSync(process.argv[2], "utf8"));
const dungDang = (r) => !!r && Object.keys(r).sort().join() === "day,isLeap,month,year"
	&& [r.day, r.month, r.year].every(Number.isInteger) && typeof r.isLeap === "boolean";
function goi(y, m, d) {
	try {
		const r = solarToLunar(y, m, d);
		return dungDang(r) ? r : { loi: "sai dạng: " + JSON.stringify(r) };
	} catch (e) {
		return { loi: String(e) };
	}
}
const kq = [];
for (let t = Date.UTC(q.tu[0], q.tu[1] - 1, q.tu[2]); t <= Date.UTC(q.den[0], q.den[1] - 1, q.den[2]); t += 864e5) {
	const d = new Date(t), r = goi(d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate());
	kq.push(r.loi ? r : [r.day, r.month, r.isLeap ? 1 : 0, r.year]);
}
const ngoai = q.ngoai.map(([y, m, d]) => goi(y, m, d));
const canchi = q.canchi.map((y) => { try { return canChi(y); } catch (e) { return "LỖI " + e; } });
process.stdout.write(JSON.stringify({ kq, ngoai, canchi }));
"""


def cat_khoi(src):
    """Khối LUNAR của quy-dau.js (từ dòng mở tới dòng đóng), không có thì None."""
    m = re.search(r"^" + re.escape(DAU_KHOI) + r"\n.*?^" + re.escape(CUOI_KHOI) + r"$", src, re.S | re.M)
    return m.group(0) if m else None


def chay_khoi(node, tmp, khoi):
    with open(os.path.join(tmp, "am_lich.mjs"), "w", encoding="utf-8") as f:
        f.write(khoi + "\nexport { solarToLunar, canChi };\n")
    with open(os.path.join(tmp, "chay.mjs"), "w", encoding="utf-8") as f:
        f.write(CHAY_JS)
    hoi = {"tu": [SWEEP[0].year, SWEEP[0].month, SWEEP[0].day], "den": [SWEEP[1].year, SWEEP[1].month, SWEEP[1].day],
           "ngoai": NGOAI_DAI, "canchi": [2029, 2030]}
    with open(os.path.join(tmp, "hoi.json"), "w", encoding="utf-8") as f:
        json.dump(hoi, f)
    p = subprocess.run([node, "chay.mjs", "hoi.json"], cwd=tmp, capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        return None, (p.stderr.strip().splitlines() or ["?"])[-1]
    return json.loads(p.stdout), None


def kiem_lich(out, expect):
    """(a)–(f) trên kết quả node."""
    AM, LOI = {}, {}
    for d, r in zip(cac_ngay(*SWEEP), out["kq"]):
        if isinstance(r, dict):
            LOI[d] = r["loi"]
        else:
            AM[d] = (r[0], r[1], bool(r[2]), r[3])
    expect(f"chạy đủ {len(out['kq'])} ngày {vn(SWEEP[0])} – {vn(SWEEP[1])}",
           len(out["kq"]) == (SWEEP[1] - SWEEP[0]).days + 1)

    # (a) Tết 1984–2045
    sai_tet, sai_nam = [], []
    for y in range(1984, 2046):
        t = TET_NGAY[y]
        trung = [d for d in cac_ngay(date(y, 1, 1), date(y, 3, 1) - timedelta(1))
                 if AM.get(d, (0,))[:3] == (1, 1, False)]
        if trung != [t]:
            sai_tet.append(f"{y}: Tết {vn(t)}, mã ra {', '.join(map(vn, trung)) or 'không ngày nào'}")
        truoc, hom = AM.get(t - timedelta(1)), AM.get(t)
        if not (hom and truoc and hom[3] == y and truoc[3] == y - 1):
            sai_nam.append(f"{y}: hôm trước Tết {am(truoc)}, ngày Tết {am(hom)}")
    expect("(a) Tết 1984–2045 (62 năm): mùng 1 tháng Giêng rơi đúng ngày Việt Nam, không ngày nào khác của tháng 1–2",
           not sai_tet, "; ".join(sai_tet[:6]) + (f" … ({len(sai_tet)} năm)" if len(sai_tet) > 6 else ""))
    expect("(a) năm âm đổi ĐÚNG ngày Tết 1984–2045: hôm trước Tết còn năm cũ, ngày Tết sang năm mới",
           not sai_nam, "; ".join(sai_nam[:4]) + (f" … ({len(sai_nam)} năm)" if len(sai_nam) > 4 else ""))

    # (b) mùng 1 các tháng 1984–2045, rồi từng ngày
    sai_mm = []
    for (s0, t0, n0), (s, t, n) in zip(MUNG_MOT, MUNG_MOT[1:]):
        h = s - timedelta(1)
        can, can_h = (1, t, n, nam_am(s)), ((s - s0).days, t0, n0, nam_am(h))
        if AM.get(s) != can or AM.get(h) != can_h:
            sai_mm.append(f"{vn(s)} phải {am(can)} (hôm trước {am(can_h)}), "
                          f"mã ra {am(AM.get(s))} (hôm trước {am(AM.get(h))})")
    expect(f"(b) mùng 1 MỌI tháng âm bắt đầu 1984–2045 ({len(MUNG_MOT) - 1} tháng) = ngày sóc giờ VN (sóc + 7 giờ), "
           "đúng tháng / nhuận / năm; hôm trước là ngày 29 hoặc 30 (đúng độ dài tháng trước)",
           not sai_mm, "; ".join(sai_mm[:3]) + (f" … ({len(sai_mm)} tháng)" if len(sai_mm) > 3 else ""))
    ngay_b = cac_ngay(date(1984, 1, 1), date(2045, 12, 31))
    lech = [d for d in ngay_b if AM.get(d) != am_tham_chieu(d)]
    theo_thang = {}
    for d in lech:
        theo_thang[d.strftime("%m/%Y")] = theo_thang.get(d.strftime("%m/%Y"), 0) + 1
    expect(f"(b) TỪNG NGÀY 1984–2045 ({len(ngay_b)} ngày) khớp ngày / tháng / nhuận / năm âm tham chiếu", not lech,
           f"{len(lech)} ngày lệch: " + ", ".join(f"{k}: {v}" for k, v in list(theo_thang.items())[:12])
           + (f"; vd {vn(lech[0])} phải {am(am_tham_chieu(lech[0]))}, mã ra {am(AM.get(lech[0]))}" if lech else ""))

    # (c) tháng nhuận 1984–2045
    sai_nh, khoang = [], set()
    for s, thang, dai in NHUAN:
        s = _d(s)
        e = s + timedelta(dai - 1)
        khoang.update(cac_ngay(s, e))
        dau, cuoi, truoc, sau = AM.get(s), AM.get(e), AM.get(s - timedelta(1)), AM.get(e + timedelta(1))
        if not (dau == (1, thang, True, nam_am(s)) and cuoi == (dai, thang, True, nam_am(e))
                and truoc and truoc[1:3] == (thang, False) and truoc[0] in (29, 30)
                and sau and sau[:3] == (1, thang % 12 + 1, False)):
            sai_nh.append(f"nhuận {thang}/{s.year} từ {vn(s)}: mã ra {am(truoc)} | {am(dau)} … {am(cuoi)} | {am(sau)}")
    ds = ", ".join(f"{t}/{s[:4]}" for s, t, _ in NHUAN)
    expect(f"(c) tháng nhuận 1984–2045 ({ds}): đúng số tháng, bắt đầu đúng ngày, nhuận trọn tháng, trước là tháng "
           "thường cùng số, sau là mùng 1 tháng kế", not sai_nh, "; ".join(sai_nh[:3]))
    thua = [d for d in cac_ngay(date(1984, 1, 1), date(2045, 12, 31)) if AM.get(d) and AM[d][2] != (d in khoang)]
    expect("(c) không ngày nào khác trong 1984–2045 bị gắn (hay bỏ sót) 'nhuận'", not thua,
           f"{len(thua)} ngày, vd " + ", ".join(f"{vn(d)} → {am(AM[d])}" for d in thua[:4]))

    # (d) chỗ Việt Nam khác Trung Quốc
    for s, can, ghi_chu in KHAC_TQ:
        co = AM.get(_d(s))
        expect(f"(d) {vn(_d(s))} là {am(can)} — {ghi_chu}", co == can, f"mã ra {am(co)}")

    # (e) năm âm hai bên Tết 2030 + can chi
    a, b = AM.get(date(2030, 2, 1)), AM.get(date(2030, 2, 2))
    expect("(e) năm âm hai bên Tết 2030: 01/02/2030 → 2029, 02/02/2030 → 2030",
           bool(a and b) and a[3] == 2029 and b[3] == 2030, f"mã ra {am(a)} và {am(b)}")
    expect('(e) canChi(2029) = "Kỷ Dậu", canChi(2030) = "Canh Tuất"', out["canchi"] == ["Kỷ Dậu", "Canh Tuất"],
           str(out["canchi"]))

    # (f) ngoài dải + toàn dải 1900–2100
    sai_ng = [f"{x} → {r}" for x, r in zip(NGOAI_DAI, out["ngoai"])
              if r != {"year": 0, "month": 0, "day": 0, "isLeap": False}]
    expect("(f) ngoài dải 1900–2100 (31/12/1899, 01/01/2101, năm 1000, 9999, 0, -44, rỗng): không ném lỗi, trả "
           "{year, month, day, isLeap} toàn số 0 như trước", not sai_ng, "; ".join(sai_ng[:4]))
    vo = [f"{vn(d)}: {m}" for d, m in list(LOI.items())[:3]]
    for d0 in cac_ngay(SWEEP[0], SWEEP[1] - timedelta(1)):
        r, s = AM.get(d0), AM.get(d0 + timedelta(1))
        if not (r and s):
            continue
        if not (1 <= r[0] <= 30 and 1 <= r[1] <= 12 and r[3] in (d0.year - 1, d0.year)):
            vo.append(f"{vn(d0)} → {am(r)}")
        elif s[0] == 1:
            thang_dung = (s[2] and not r[2] and s[1] == r[1]) or (not s[2] and s[1] == r[1] % 12 + 1)
            nam_dung = s[3] == r[3] + (1 if s[1:3] == (1, False) else 0)
            if not (r[0] in (29, 30) and thang_dung and nam_dung):
                vo.append(f"{vn(d0)} → {am(r)} rồi {am(s)}")
        elif s != (r[0] + 1, r[1], r[2], r[3]):
            vo.append(f"{vn(d0)} → {am(r)} rồi {am(s)}")
        if len(vo) > 6:
            break
    for y in range(SWEEP[0].year, SWEEP[1].year + 1):
        tet = [d for d in cac_ngay(date(y, 1, 1), date(y, 12, 31)) if AM.get(d, (0,))[:3] == (1, 1, False)]
        if len(tet) != 1 or not date(y, 1, 21) <= tet[0] <= date(y, 2, 20):
            vo.append(f"năm {y}: Tết rơi vào {', '.join(map(vn, tet)) or 'không ngày nào'}")
    expect(f"(f) toàn dải 1900–2100: không ném lỗi ({len(LOI)} ngày lỗi), đúng dạng {{year, month, day, isLeap}}, "
           "ngày âm nối liền (hết 29/30 mới sang mùng 1), tháng / nhuận / năm nối đúng, Tết mỗi năm đúng một lần "
           "trong 21/01–20/02", not vo and not LOI, "; ".join(vo[:6]))
    return AM


# ═══ GIAO DIỆN: #/tra-cuoc THẬT TRONG CHROMIUM ══════════════════════════════════════════════════════════════════
# frappe.call giả: Quỹ dầu gọi kiểu `await frappe.call(...)` (cần Promise → {message}, như jqXHR của frappe.call thật),
# phần trả cước gọi kiểu callback (lib/api.js) — giả được cả hai. Sổ quỹ có 3 bút toán quanh Tết 2030.
MOCK_JS = r"""
(function () {
	const GL = [
		{ name: "GLE-3", posting_date: "2030-02-03", remarks: "Đổ dầu xe 29C-12345", debit: 0, credit: 500000,
		  voucher_type: "Journal Entry", voucher_no: "ACC-JV-2030-00003", against: "6412 - Chi phí bán hàng GT - HGC" },
		{ name: "GLE-2", posting_date: "2030-02-02", remarks: "Chi lái xe trực Tết", debit: 0, credit: 200000,
		  voucher_type: "Journal Entry", voucher_no: "ACC-JV-2030-00002", against: "6412 - Chi phí bán hàng GT - HGC" },
		{ name: "GLE-1", posting_date: "2030-02-01", remarks: "Nạp quỹ dầu", debit: 3000000, credit: 0,
		  voucher_type: "Journal Entry", voucher_no: "ACC-JV-2030-00001", against: "1111 - Tiền mặt - HGC" },
	];
	const H = {
		"frappe.client.get_list": (a) => (a.doctype === "GL Entry" ? GL : []),
		"vanchuyen.api.chi_cuoc.get_pay_calendar": () => ({}),
		"vanchuyen.api.chi_cuoc.get_trips_for_pay": () => [],
	};
	window.__calls = [];
	window.frappe = { csrf_token: "x", call({ method, args, callback, error }) {
		window.__calls.push(method);
		return new Promise((resolve, reject) => setTimeout(() => {
			if (!H[method]) {
				const e = { message: "no mock " + method };
				if (error) error(e); else reject(e);
				return;
			}
			const r = { message: JSON.parse(JSON.stringify(H[method](args || {}))) };
			if (callback) callback(r);
			resolve(r);
		}, 5));
	} };
})();
"""

# Lái Chromium bằng playwright của node. KHÔNG mở cổng: context.route trả mọi request của gốc giả từ đĩa (trang dựng
# sẵn, mock, file thật trong public/vanchuyen), request ra gốc khác bị chặn và ghi lại. In JSON cái thấy trên màn.
GIAO_DIEN_JS = r"""
import { createRequire } from "module";
import { existsSync, readFileSync } from "fs";
import path from "path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [exe, dir, pub, shots] = process.argv.slice(2);
const GOC = "http://quy-dau.test", BASE = "/assets/vanchuyen/vanchuyen/";
const LOAI = { ".js": "text/javascript", ".css": "text/css" };
const LUOI = () => ({
	thang: document.getElementById("qd-cal-month-year").textContent.trim(),
	am: document.getElementById("qd-cal-lunar").textContent.trim(),
	homnay: (document.querySelector("#qd-cal-grid .qd-cal-day.today") || { dataset: {} }).dataset.date || null,
	o: [...document.querySelectorAll("#qd-cal-grid .qd-cal-day")].map((c) => [c.dataset.date || null,
		c.querySelector(".qd-cal-day-solar").textContent.trim(),
		c.querySelector(".qd-cal-day-lunar").textContent.trim(), c.classList.contains("other-month")]),
});
const out = { loi: [], ngoai: [], luoi: {} };
const browser = await chromium.launch({ executablePath: exe });
try {
	const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, timezoneId: "Asia/Ho_Chi_Minh",
		locale: "vi-VN" });
	await ctx.route("**/*", (r) => {
		const u = new URL(r.request().url());
		if (u.origin !== GOC) {
			out.ngoai.push(u.href);
			return r.abort();
		}
		const tra = (body, contentType) => r.fulfill({ status: 200, contentType, body });
		if (u.pathname === "/page") return tra(readFileSync(path.join(dir, "page.html")), "text/html; charset=utf-8");
		if (u.pathname === "/mock.js") return tra(readFileSync(path.join(dir, "mock.js")), "text/javascript");
		if (u.pathname.startsWith(BASE)) {
			const f = path.normalize(path.join(pub, decodeURIComponent(u.pathname.slice(BASE.length))));
			if (f.startsWith(pub + path.sep) && existsSync(f)) {
				return tra(readFileSync(f), LOAI[path.extname(f)] || "text/plain");
			}
		}
		return r.fulfill({ status: 404, contentType: "text/plain", body: "404" });
	});
	const p = await ctx.newPage();
	p.on("pageerror", (e) => out.loi.push(String(e)));
	p.on("console", (m) => {
		if (m.type() === "error" && !(m.location().url || "").endsWith("/favicon.ico")) {
			out.loi.push("console: " + m.text());
		}
	});
	p.on("response", (r) => {
		if (r.status() >= 400 && !r.url().endsWith("/favicon.ico")) out.loi.push(`HTTP ${r.status()} ${r.url()}`);
	});
	p.setDefaultTimeout(5000);
	const chup = async (ten) => {
		if (shots) await p.locator(".qd-main-grid .qd-card").first().screenshot({ path: path.join(shots, ten) });
	};
	await p.clock.setFixedTime(new Date("2030-02-02T09:00:00+07:00"));
	await p.goto(GOC + "/page#/tra-cuoc");
	await p.waitForSelector("#qd-cal-grid .qd-cal-day[data-date]");
	await p.waitForSelector("#qd-expense-list .qd-date-group");
	out.luoi["2030-02"] = await p.evaluate(LUOI);
	out.nhom = await p.$$eval("#qd-expense-list .qd-date-group", (gs) => gs.map((g) => [
		g.querySelector(".qd-date-group-label").textContent.replace(/\s+/g, " ").trim(),
		g.querySelector(".qd-date-group-lunar").textContent.trim()]));
	await chup("am_lich_2030_02.png");
	const den = (thang) => p.waitForFunction(
		(t) => document.getElementById("qd-cal-month-year").textContent.trim() === t, thang);
	for (let i = 1; i <= 14; i++) {
		await p.click("#qd-cal-next");
		if (i === 10 || i === 11) {  // 12/2030 (ô mờ đầu 01/2031 — năm sau), 01/2031 (ô mờ cuối 12/2030 — năm trước)
			const k = i === 10 ? "2030-12" : "2031-01";
			await den(i === 10 ? "Tháng 12, 2030" : "Tháng 1, 2031");
			out.luoi[k] = await p.evaluate(LUOI);
		}
	}
	out.luoi["2031-04"] = await p.evaluate(LUOI);
	await chup("am_lich_2031_04.png");
	await p.click("#qd-cal-next");
	out.luoi["2031-05"] = await p.evaluate(LUOI);
	await chup("am_lich_2031_05.png");
	await p.waitForTimeout(300);
} catch (e) {
	out.dung = `${e.name}: ${String(e.message).split("\n")[0]}`;
} finally {
	await browser.close();
}
process.stdout.write(JSON.stringify(out));
"""


def luoi_tham_chieu(y, m):
    """Các ô lưới tháng (y, m) như renderCalendar vẽ (tuần bắt đầu T2), chữ âm theo tham chiếu:
    [data-date | None, số dương, số âm, ô mờ]. Ô trong tháng: mùng 1 ghi "tháng/1"; ô mờ chỉ ghi ngày âm."""
    dau = date(y, m, 1)
    cuoi = date(y + (m == 12), m % 12 + 1, 1) - timedelta(1)
    sau = (7 - (dau.weekday() + cuoi.day) % 7) % 7
    o = []
    for d in cac_ngay(dau - timedelta(dau.weekday()), cuoi + timedelta(sau)):
        ngay, thang = am_tham_chieu(d)[:2]
        trong = d.month == m
        chu = f"{thang}/1" if trong and ngay == 1 else str(ngay)
        o.append([d.isoformat() if trong else None, str(d.day), chu, not trong])
    return o


def kiem_giao_dien(ui, expect):
    luoi = ui.get("luoi", {})
    if ui.get("dung"):
        expect("giao diện: kịch bản chạy hết", False, ui["dung"])

    def o_ngay(k, ds):
        return next((x[2] for x in luoi.get(k, {}).get("o", []) if x[0] == ds), None)

    def khop_luoi(k):
        co = luoi.get(k, {}).get("o")
        y, m = map(int, k.split("-"))
        can = luoi_tham_chieu(y, m)
        if co is None:
            return "không lấy được lưới"
        if len(co) != len(can):
            return f"{len(co)} ô, phải {len(can)}"
        sai = [f"ô {c[1]}{' (mờ)' if c[3] else ''} ghi '{a[2]}' phải '{c[2]}'" for a, c in zip(co, can) if a != c]
        return "; ".join(sai[:6]) + (f" … ({len(sai)} ô)" if len(sai) > 6 else "")

    f = luoi.get("2030-02", {})
    expect("giao diện: đồng hồ trình duyệt cố định 02/02/2030 (giờ VN) → #/tra-cuoc mở lịch Quỹ dầu đúng "
           "'Tháng 2, 2030', ô hôm nay là ngày 2",
           f.get("thang") == "Tháng 2, 2030" and f.get("homnay") == "2030-02-02",
           f"{f.get('thang')} / hôm nay {f.get('homnay')}")
    expect("giao diện: ô ngày 2 ghi '1/1' (Tết Việt Nam), ô ngày 3 ghi '2'",
           (o_ngay("2030-02", "2030-02-02"), o_ngay("2030-02", "2030-02-03")) == ("1/1", "2"),
           f"ô 2: {o_ngay('2030-02', '2030-02-02')!r}, ô 3: {o_ngay('2030-02', '2030-02-03')!r}")
    expect(f"giao diện: đầu lịch 02/2030 '{DAU_LICH['2030-02']}' (âm lịch của ngày 1/2/2030)",
           f.get("am") == DAU_LICH["2030-02"], repr(f.get("am")))
    loi = khop_luoi("2030-02")
    expect("giao diện: MỌI ô lưới 02/2030 (cả ô mờ cuối tháng 1, đầu tháng 3) khớp ngày âm tham chiếu", not loi, loi)
    can_nhom = [f"({am_tham_chieu(d)[0]}/{am_tham_chieu(d)[1]} ÂL)" for d in (date(2030, 2, 3), date(2030, 2, 2),
                                                                           date(2030, 2, 1))]
    co_nhom = [x[1] for x in ui.get("nhom") or []]
    expect("giao diện: danh sách chi, nhãn âm cạnh ngày — 03/02 " + ", 02/02 ".join(can_nhom[:2]) + ", 01/02 "
           + can_nhom[2], co_nhom == can_nhom, " | ".join(x[0] for x in ui.get("nhom") or []) or "không có nhóm ngày")
    for k, o_mo in (("2030-12", "ô mờ đầu tháng 1/2031 — NĂM SAU"), ("2031-01", "ô mờ cuối tháng 12/2030 — NĂM TRƯỚC")):
        g, (y, m), loi = luoi.get(k, {}), map(int, k.split("-")), khop_luoi(k)
        expect(f"giao diện: bấm › qua {m:02d}/{y} — MỌI ô lưới khớp tham chiếu, kể cả {o_mo}",
               g.get("thang") == f"Tháng {m}, {y}" and not loi, f"{g.get('thang')} / {loi}")
    a = luoi.get("2031-04", {})
    loi = khop_luoi("2031-04")
    expect(f"giao diện: bấm › sang 04/2031 — ô 21 ghi '3/1' (mùng 1 tháng 3 nhuận), ô 22 ghi '2', đầu lịch "
           f"'{DAU_LICH['2031-04']}', mọi ô khớp tham chiếu",
           a.get("thang") == "Tháng 4, 2031" and (o_ngay("2031-04", "2031-04-21"), o_ngay("2031-04", "2031-04-22"))
           == ("3/1", "2") and a.get("am") == DAU_LICH["2031-04"] and not loi,
           f"{a.get('thang')} / {a.get('am')!r} / ô 21: {o_ngay('2031-04', '2031-04-21')!r} / {loi}")
    b = luoi.get("2031-05", {})
    loi = khop_luoi("2031-05")
    expect(f"giao diện: sang 05/2031 — đầu lịch '{DAU_LICH['2031-05']}', mọi ô khớp tham chiếu",
           b.get("thang") == "Tháng 5, 2031" and b.get("am") == DAU_LICH["2031-05"] and not loi,
           f"{b.get('thang')} / {b.get('am')!r} / {loi}")
    expect("giao diện: không lỗi trang / console / HTTP, không request nào ra ngoài",
           not ui.get("loi") and not ui.get("ngoai"), " | ".join((ui.get("loi") or []) + (ui.get("ngoai") or []))[:400])


def chay_giao_dien(node, tmp, shots):
    """Chạy phần giao diện; trả (kết quả, None) hoặc (None, lý do bỏ qua)."""
    exe = chromium_path()
    if not exe:
        return None, "không tìm thấy Chromium ở /opt/pw-browsers"
    if subprocess.run([node, "-e", "require('playwright')"], cwd=tmp, capture_output=True).returncode != 0:
        return None, "node chưa có playwright (require('playwright') không được)"
    shell = open(os.path.join(PUB, "shell.js"), encoding="utf-8").read()
    build = re.search(r'const BUILD = "([^"]+)"', shell).group(1)
    imap, body = build_page_parts()
    for ten, noi_dung in (("page.html", page_html(imap, body, dict(DIEU_HANH, shellBuild=build))),
                          ("mock.js", MOCK_JS), ("giao_dien.mjs", GIAO_DIEN_JS)):
        with open(os.path.join(tmp, ten), "w", encoding="utf-8") as f:
            f.write(noi_dung)
    p = subprocess.run([node, "giao_dien.mjs", exe, tmp, os.path.abspath(PUB), os.path.abspath(shots) if shots else ""],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    try:
        return json.loads(p.stdout), None
    except ValueError:
        return {"dung": f"node thoát {p.returncode}: " + " ".join(p.stderr.strip().splitlines()[-2:])}, None


def _bo_qua(msg):
    print("=" * 82)
    print("LỊCH ÂM QUỸ DẦU (vanchuyen) — GIỜ VIỆT NAM UTC+7")
    print("=" * 82)
    print(f"  ⚠ BỎ QUA — {msg}")
    print("=" * 82)
    print("KẾT QUẢ: BỎ QUA — không có node, KHÔNG kết luận gì")
    return 0


def main():
    shots = None
    if "--shots" in sys.argv:
        shots = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(shots, exist_ok=True)
    node = shutil.which("node")
    if not node:
        return _bo_qua("không có node trong PATH")
    _kiem_dap_so()
    ok, bad = [], []

    def expect(label, cond, detail=""):
        (ok if cond else bad).append(label + (f"  ({detail})" if detail and not cond else ""))

    bo_qua_ui = None
    with tempfile.TemporaryDirectory(prefix="am-lich-") as tmp:
        khoi = cat_khoi(open(QUY_DAU, encoding="utf-8").read())
        expect(f"quy-dau.js có khối '{DAU_KHOI}' … '{CUOI_KHOI}' để cắt ra chạy riêng", khoi is not None,
               "không thấy đủ hai dòng mở / đóng")
        if khoi is not None:
            out, loi = chay_khoi(node, tmp, khoi)
            if out is not None:  # gọi trong dải mà ném lỗi (vd ReferenceError: khối dùng hàm nằm ngoài khối)
                loi = next((r["loi"] for r in out["kq"] if isinstance(r, dict)), None) or next(
                    (c for c in out["canchi"] if c.startswith("LỖI")), None)
            expect("khối LUNAR cắt riêng chạy được bằng node: nạp được, gọi không lỗi (không dùng gì ngoài khối)",
                   out is not None and not loi, loi)
            if out is not None:
                kiem_lich(out, expect)
        ui, bo_qua_ui = chay_giao_dien(node, tmp, shots)
        if ui is not None:
            kiem_giao_dien(ui, expect)

    print("=" * 82)
    print("LỊCH ÂM QUỸ DẦU (vanchuyen) — GIỜ VIỆT NAM UTC+7, đối chiếu phép tính thiên văn độc lập")
    print("=" * 82)
    for x in ok:
        print("  ✅ " + x)
    for x in bad:
        print("  ❌ " + x)
    if bo_qua_ui:
        print(f"  ⚠ BỎ QUA phần giao diện — {bo_qua_ui}")
    print("=" * 82)
    duoi = " (phần giao diện BỎ QUA)" if bo_qua_ui else ""
    if bad:
        print(f"KẾT QUẢ: ĐỎ — {len(ok)} đạt, {len(bad)} trượt{duoi}")
        return 1
    print(f"KẾT QUẢ: ĐẠT — {len(ok)} đạt, 0 trượt{duoi}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
