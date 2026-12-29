# vanchuyen — Quản lý Chuyến Xe & Giao Hàng Tự Vận Chuyển

Frappe/ERPNext **v16** custom app. Xử lý nhánh **"Tự vận chuyển"** của Sales Invoice:
xếp đơn lên chuyến xe nội bộ, theo dõi giao hàng, stamp ngược kết quả về hóa đơn.

Build theo **kiểu NPP** (phương pháp nextcode + skills `frappe-*`). Brief đầy đủ:
[`docs/build-brief-vanchuyen.md`](docs/build-brief-vanchuyen.md).

## Kiến trúc

- **Backend** = file Python whitelisted method (`vanchuyen/api/*.py`), không Server/Client Script.
- **Data model**: DocType mới `Chuyen Xe` (+ child `Chuyen Xe Don Hang`) + 8 Custom Field ship qua fixtures
  (3 field app tự đặt: xếp chuyến / thể tích khả dụng / tài khoản portal; 5 field STAMP vận chuyển:
  chuyến xe, lái xe, tên + SĐT lái xe, xe — vanchuyen tạo & sở hữu khi cài).
- **Portal SPA** `/vc` (vanilla JS no-build, hash router, phiên bản nằm trong đường dẫn tệp) — cho Điều Phối & Lái Xe.
  Menu ngang trên máy tính gom Xếp chuyến · Tài khoản · Chuyến của tôi · Quản lý xe · Trả cước vào
  nhóm **Đội xe**: bấm để mở thành hàng thứ hai dưới header, bấm lại để thu; nhớ theo từng máy,
  mặc định thu lại. Thanh dưới trên điện thoại giữ nguyên.
- **Ô "Vận chuyển" trên trang chủ Desk** (Frappe v16): `add_to_apps_screen` trong `hooks.py` + logo
  `public/images/vanchuyen-logo.svg`; bấm vào mở portal `/vc`. Ô chỉ hiện với người vào được `/vc`
  (`guards.has_app_permission` — cùng hàm `guards.vai_tro_vc` mà `www/vc.py` dùng). Site để trang chủ
  dạng lưới "Desktop Icons" thì ô lấy từ `vanchuyen/desktop_icon/` (Frappe nạp khi migrate). Cập nhật
  cần `bench --site <site> migrate` (xoá cache hooks) rồi `bench restart`.
- **Reconcile**: `frappe.db.set_value(update_modified=False)` stamp về Sales Invoice (không đụng timestamp kế toán).
- **Quản lý xe** (`/vc#/quan-ly-xe`): xe tải / xe con, lịch đăng kiểm (6 tháng / 1 năm / 2 năm / ngày cụ thể),
  lịch thay dầu (km và/hoặc tháng), nhật ký bảo dưỡng & sửa chữa (DocType `Nhat Ky Xe`), xe ngừng sử dụng
  (bán / nằm gara). Chỉ **xe tải còn sử dụng** hiện ở Xếp chuyến. Thiết kế + nghiệm thu:
  [`docs/quan-ly-xe.md`](docs/quan-ly-xe.md).
- **SX theo đơn** (`/vc#/sx-theo-don`, vai trò Điều hành): cộng mặt hàng của các hóa đơn **NHÁP** đã tick
  ô `custom_cộng_đơn` (trường Check trên Sales Invoice do site tự tạo — app không ship; thiếu thì màn báo
  cách tạo) — theo ngày đơn, theo khách hàng hoặc theo các đơn tick chọn — rồi xuất Excel / in phiếu
  tổng "PHIẾU SẢN XUẤT THEO ĐƠN" cho tổ sản xuất, và **in chi tiết từng đơn** của đúng phiếu tổng đó
  (mỗi đơn một khối: khách, PO, nơi giao, SL đặt theo ĐVT gốc → thùng / lẻ hộp; tuỳ chọn mỗi đơn
  một trang, nhớ theo máy). Chỉ đọc, không ghi gì vào hóa đơn. Quy đổi thùng / hộp lẻ
  cùng luật "Đơn tổng" của màn Điều hành, trừ 2 chỗ cố ý: ĐVT lạ (Cái, Gói…) để riêng cột "ĐVT khác"
  (Đơn tổng tính thành thùng), thùng lẻ khi mặt hàng chưa có quy cách giữ nguyên (Đơn tổng bỏ phần lẻ).

Quy tắc vàng của tách đơn: *phần còn lại KHÔNG phải là một record — nó là phép trừ.*
Không bao giờ clone/tách Sales Invoice.

## Cài đặt

```bash
bench get-app vanchuyen <repo-url>
bench --site <site> install-app vanchuyen
bench --site <site> migrate
bench build --app vanchuyen
bench restart
```

## Vai trò

| Role | Làm gì |
|---|---|
| `Điều Phối Vận Chuyển` | Tạo/submit/hoàn thành/hủy chuyến, xếp đơn — Desk + portal `/vc#/xep-chuyen` |
| `Lái Xe` | Xem chuyến của mình, cập nhật trạng thái điểm giao, chụp chứng từ — portal `/vc#/chuyen` |

Màn **Quản lý xe** mở cho tổ trưởng (Điều Phối), điều hành (có quyền ghi Sales Invoice) và quản trị viên;
lái xe thường không vào được.

## Thu hồi hàng — siêu thị xuất trả (`/vc#/thu-hoi`)

Một **lô thu hồi** (`Lo Thu Hoi`, `TH-.YYYY.-.####`) = một lần siêu thị gọi trả hàng:
khách + **điểm lấy hàng** (`shipping_address_name`, phải là Address của chính khách),
ngày yêu cầu, số phiếu xuất trả của siêu thị, **chi tiết hàng dán nguyên văn từ mail**
siêu thị gửi, **điều phối thu hồi** (đơn vị vận chuyển Viettel Post / Nhất Tín vào lấy:
đơn vị, mã vận đơn nếu có, ngày thu, số kiện) và **file đính kèm** — ảnh, PDF, Excel, Word,
mail (.eml/.msg), file nén; private, xem qua `thu_hoi.xem_dinh_kem` có guard (ảnh / PDF mở
trong tab, loại khác tải về). Mã hàng + số lượng chính xác do kế toán ghi lúc kiểm hàng.

| Chặng | Ai bấm | Ở đâu |
|---|---|---|
| Tạo yêu cầu → Đã lấy hàng → Đã nhận hàng | điều hành / tổ trưởng (theo tin của đơn vị thu hồi) | `#/thu-hoi` |
| Đang kiểm → Đã kiểm hàng → Đã nhập chứng từ → Xong | kế toán (app `ketoan`, phiếu `Kiem Hang Thu Hoi`) | portal `/ketoan#/thu-hoi` |

App này **chỉ đọc mềm** phiếu kiểm bên ketoan để hiện chặng tổng; khi kế toán đã mở
phiếu kiểm thì khách / điểm bị khóa, không lùi chặng, xóa hay hủy lô được nữa.

**Hủy yêu cầu** (siêu thị rút yêu cầu, lập trùng, không lấy được hàng…): lô GIỮ LẠI ở
**Đã hủy** kèm lý do (bắt buộc) · ai · lúc nào · chặng lúc hủy — không xóa. Lô hủy chỉ xem
(vẫn đính kèm thêm được), không tính vào "Đang mở"; **Khôi phục** đưa về đúng chặng cũ.

**Hủy tại chỗ** (lô hàng date báo về quá ít, siêu thị hủy luôn — không thu về): bấm **Hủy
tại chỗ (không thu)** khi lô còn *Tạo yêu cầu* → lô đi tắt sang chặng **Đã kiểm hàng**
(nhận đủ theo phiếu), không qua lấy / nhận hàng; kế toán nhập chứng từ theo phiếu / biên
bản hủy rồi lập hóa đơn trả về như thường. Bấm nhầm thì lùi về *Tạo yêu cầu* khi kế toán
chưa mở phiếu.
Thiết kế đầy đủ: [`docs/thu-hoi/blueprint-thu-hoi.md`](docs/thu-hoi/blueprint-thu-hoi.md).
Cài / cập nhật bản này cần `bench --site <site> migrate`.

## Portal chạy đúng trên iPhone cũ

- **Trước đây hỏng gì**: `/vc` dựa vào import map để lấy bản mới của các tệp dùng chung (`lib/`, `components/`).
  iPhone dưới iOS 16.4 không hiểu import map: cập nhật xong, máy đó chạy lẫn tệp mới với tệp cũ còn trong bộ nhớ đệm.
  Dưới iOS 15.4, màn Nhập đơn không đọc được pdf.js 3.11: file Lotte nhiều đơn không tách được đơn. Dưới iOS 14.5,
  hộp thoại không phủ màn hình (`inset`), các ô trong hàng dính liền nhau (`gap` của khung flex).
- **Giờ thế nào**:
  - Phiên bản nằm trong **đường dẫn**: trang nạp mọi tệp từ `/vc-assets/<phiên bản>/…` (`vanchuyen/asset_renderer.py`),
    phiên bản là băm nội dung của chính các tệp đó. Import tương đối trong JS tự mang theo, nên cập nhật xong thì **lần
    mở đầu đã là bản mới** trên mọi máy; giữa hai lần cập nhật không phải tải lại tệp nào.
  - Hộp thoại viết bằng `top / right / bottom / left`. Khung flex có `gap` có thêm lề thay thế trong
    `@supports not (margin-inline: 0)`: chỉ máy cũ mới đọc, máy mới không đổi gì.
  - Nhập đơn: máy không đọc được pdf.js 3.11 thì dùng bản 2.16, ra cùng chữ và cùng số trang.
  - Máy dưới iOS 13.4 không đọc được mã của portal: trang nói đúng lý do thay vì để trắng.
- **Khi viết thêm mã**:
  - import luôn **tương đối** (`"../lib/dom.js"`), không gắn `?v=`: gắn là một module chạy thành hai bản. Thêm tệp mới thì
    không phải khai ở đâu nữa.
  - Đừng dời tệp khỏi `vanchuyen/public/vanchuyen`: tab mở từ trước lần cập nhật còn xin tệp ở `/assets/vanchuyen/vanchuyen/…`.
  - Khung flex mới có `gap` thì thêm lề thay thế ở cuối `shell.css`, hoặc trong khối cùng tên của màn có CSS riêng (Điều hành,
    Nhập đơn, Quỹ dầu, SX theo đơn, Tổng quan, Trả cước); `may_cu_check.py` nêu tên khung nào còn thiếu.
- **Bộ kiểm** (hai dòng cuối của danh sách verify bên dưới): đã thử phá 72 kiểu, kiểu nào cũng làm bộ kiểm đỏ.
- **Giới hạn**: cần iOS 13.4 trở lên. Đã chạy trên bench thật (Frappe 16.68 + ERPNext 16.64, 29/12/2026): trang và mọi tệp
  `/vc-assets/…` lên đúng, kể cả đổi từ bản cũ sang mà chỉ khởi động lại. Chưa thử trên iPhone thật.
- Cập nhật bản này: `bench build --app vanchuyen` → `bench restart` (không cần migrate). Trang tự bỏ danh sách hook cũ trong
  Redis nên không cần `clear-cache`.

## Gọi máy chủ: lỗi gì cũng nói ra, nút Lưu không khoá chết

- **Trước đây hỏng gì** ("không xếp chuyến xe được"): `/vc` là trang www, `frappe.call` ở đó không báo lỗi về cho app. Frappe
  tới 16.49 không báo kiểu nào, kể cả lời từ chối bình thường ("Quá tải 124%…", "đã xếp ở chuyến khác…"); từ 16.50 chỉ báo
  riêng loại đó. Hết phiên đăng nhập, app chặn quyền, máy chủ lỗi 500 (vd. cập nhật quên `migrate`), đang khởi động lại, mất
  mạng: app không hay biết, nút **Lưu & Xuất chuyến** khoá luôn không một chữ báo, còn lúc mở màn thì xoay mãi.
- **Giờ thế nào** (`public/vanchuyen/lib/api.js`): mọi lời gọi đều kết thúc với câu tiếng Việt nói đúng chuyện gì; lỗi 500 kèm
  loại lỗi trong ngoặc để quản trị biết sửa. Mã bảo mật của trang đã cũ thì tự lấy mã mới rồi gọi lại một lần, không mất đơn đã
  chọn. Hết phiên thì hiện thanh đỏ **bấm vào đây để đăng nhập lại**, đơn đã chọn còn trên màn. Quá 2 phút rưỡi máy chủ không
  trả lời thì thôi đợi.
- **Khi viết thêm mã**: gọi máy chủ qua `call` / `upload` của `lib/api.js`, hiện lỗi bằng `errText`; đừng gọi thẳng
  `window.frappe.call`.
- Cập nhật bản này: `bench build --app vanchuyen` → `bench restart` (không cần migrate).

## Verify trước khi ship

```bash
python3 -m py_compile vanchuyen/**/*.py
for f in vanchuyen/public/vanchuyen/**/*.js; do node --check "$f"; done
python3 .claude/skills/nextcode-build/references/validate_shipped_docs.py apps/vanchuyen/vanchuyen
python3 docs/verified/lo_nguyen_check.py     # lô nguyên (0 kiện + hộp lẻ) — chạy KHÔNG cần bench
python3 docs/verified/sdt_lai_xe_check.py    # đơn tách 2 chuyến: SĐT gộp 2 lái xe không làm chết Lưu Sales Invoice
python3 docs/verified/thu_hoi_check.py       # lô thu hồi: đúng điểm của khách, khóa khi kế toán đã kiểm
python3 docs/verified/thu_hoi_ui_check.py    # màn thu hồi trong Chromium (cần pip install playwright)
python3 docs/verified/quan_ly_xe_check.py    # lịch đăng kiểm/thay dầu + lọc xe tải còn dùng ở Xếp chuyến
python3 docs/verified/nav_nhom_check.py      # menu ngang: nhóm Đội xe thu/mở, nhớ trạng thái (Chromium)
python3 docs/verified/am_lich_check.py       # lịch âm Quỹ dầu (#/tra-cuoc) theo giờ VN, khớp thiên văn (cần node)
python3 docs/verified/sx_theo_don_check.py   # SX theo đơn: đúng đơn nháp đã tick, quy đổi khớp Đơn tổng, Excel/phiếu
python3 docs/verified/sx_theo_don_ui_check.py        # màn SX theo đơn trong Chromium
python3 docs/verified/sx_theo_don_mutation_check.py  # thử phá từng chốt — mỗi chỗ phải làm bộ kiểm ĐỎ
python3 docs/verified/desk_icon_check.py     # ô "Vận chuyển" trên trang chủ Desk (FRAPPE_SRC=… chạy cả apps.py thật)
python3 docs/verified/desk_icon_mutation_check.py
python3 docs/verified/may_cu_check.py        # iPhone cũ: CSS, JS, import, phiên bản trong đường dẫn (renderer thật)
node docs/verified/may_cu_ui_check.mjs       # iPhone cũ trong Chromium: cập nhật rồi mở lại, hộp thoại, khe giữa các ô, Nhập đơn
python3 docs/verified/bao_loi_api_check.py   # mọi kiểu hỏng khi gọi máy chủ đều kết thúc và nói ra (Chromium)
python3 docs/verified/bao_loi_api_mutation_check.py  # thử phá 17 kiểu, chạy trên bản chép riêng
```

`docs/verified/` là bộ kiểm chạy độc lập bằng bộ giả `frappe`: mỗi script mở đầu
bằng docstring kể **đúng con bug nó canh**, exit 0/1. Sửa vùng xếp chuyến/tách
đơn thì chạy lại, và khi thêm mục kiểm mới thì **thử phá**: bẻ mã sản xuất cho
hỏng đúng chốt đó, mục kiểm phải ĐỎ. Mục nào phá mà vẫn xanh là mục canh dối.
