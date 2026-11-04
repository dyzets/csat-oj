# Phát hành kết nối Portal trên VPS

## Bảng quản lý kết nối — bản `7ec5c16c`

- Menu Thành viên → Kết nối Portal, chỉ hiện khi có quyền quản lý và feature bật.
- `/csat/portal-connections/`: tìm/sắp xếp/phân trang 50 tài khoản, trạng thái,
  tạo mã ngay và huỷ có xác nhận. Trang `/<profile_id>/` giữ nguyên làm dự phòng.
- Dùng nguyên bảng/grant/API hiện có; không có migration mới, không sửa Portal,
  contest, leaderboard hay máy chấm. Phần nối vào giao diện chung chỉ ở menu.
- Đã push/giao gói phát hành; chưa xác nhận lại trạng thái VPS ngày 31/10. Dùng cùng cờ/quyền hiện có, restart
  web và kiểm tra lại menu bằng tài khoản admin có quyền.
- Kiểm chứng local: 47/47 test app kết nối trên MySQL 8 đạt, lint đạt; menu
  guest/user/staff/admin và tổ chức ở 3 kích thước × 2 theme đạt. Bảng đã kiểm
  ba trạng thái (danh sách/mã/xác nhận huỷ) tại 375/768/1440px sáng/tối; không
  tràn trang. Query test tối đa 4 truy vấn/trang, không N+1. Browser Origin/CSRF
  regression đạt. [CI bản `7ec5c16c` đạt 5 job](https://github.com/dyzets/csat-oj/actions/runs/40352183447).

## Hotfix form cấp mã — 26/10/2026

Bản `964d700b` đặt `Referrer-Policy: no-referrer` trên trang cấp mã. Browser form
POST gửi `Origin: null`, Django từ chối CSRF; handler gốc chuyển về GET nên người
dùng chỉ thấy tải lại trang. Các yêu cầu bị chặn này chưa tạo mã.

Đã đổi riêng header trong `csat_portal_access/views.py` thành `same-origin`:
form nội bộ giữ Origin hợp lệ; liên kết sang Portal không gửi referrer (link vẫn
có `noreferrer`). Không thêm `null` vào trusted origins, không tắt CSRF, không đổi
handler hoặc cấu hình gốc DMOJ. Sau cập nhật phải restart web rồi tải lại trang
cấp mã bằng GET trước khi thử; không gửi lại POST từ trang còn header cũ.

Kiểm chứng local: Edge tái hiện lỗi cũ và xác nhận header mới, không gửi referrer
khác origin; 4 test template/form Django đạt, gồm mã thật trong POST, không lộ lại
qua GET, nguồn null/ngoài bị từ chối. CI bổ sung kiểm thử browser transport.

## Quy trình

Áp dụng cho bản có app `csat_portal_access`, thay hướng dẫn scopes của bản
`0a073a16`. Contract: [PORTAL_CONNECTION_API.md](PORTAL_CONNECTION_API.md).
Không thay mã Portal hoặc dịch vụ judge/bridge.

## Kiểm tra bản phát hành

- CI chạy lint, MySQL trên Python 3.10 (cùng dòng VPS) và 3.12, đối chiếu migration
  của hai app CSAT, build styles, UI và checksum LF. Chỉ triển khai commit có CI đạt.
- Gói nguồn và runner phải cùng commit; runner kiểm SHA256 cố định, không tải
  nhánh mới nhất. Gói chứa hai submodule đúng revision, không chứa cấu hình riêng.
- Sao chép ba file được bàn giao vào `/root`: archive `.tar.gz`, `.sha256` và
  `deploy-csatoj-<commit>.py`. Không dùng runner cũ với archive mới.

## Chuẩn bị cấu hình

Trên VPS, mở `/home/csat/site-vnoj/dmoj/local_settings.py`. Sửa giá trị đã có,
không thêm các dòng trùng hoặc thay cấu hình database/cache khác:

```python
CSAT_PORTAL_ACCOUNT_ACCESS_MODE = 'grants'
CSAT_PORTAL_ACCOUNTS_ENABLED = False
CSAT_PORTAL_CONNECTIONS_ENABLED = False
CSAT_PORTAL_V2_ENABLED = False
CSAT_PORTAL_API_ENABLED = False
CSAT_PORTAL_CONNECTIONS_RATE_LIMIT = 30
```

Giữ `CSAT_PORTAL_INSTANCE_ID` và hai khóa hợp lệ đang dùng. Nếu chưa có, tạo UUID
v4 ổn định và hai khóa ngẫu nhiên riêng (ít nhất 32 ký tự) cho
`CSAT_PORTAL_READ_KEY`, `CSAT_PORTAL_MANAGE_KEY`. Chỉ lưu ở cấu hình OJ và backend
Portal; không gửi lên Git, frontend hoặc ảnh/log hỗ trợ. Không đổi instance giữa
các lần deploy. Cache mặc định phải là Redis/Memcached dùng chung.

## Deploy

Chạy tại terminal VPS, thay tên file bằng đúng bản bàn giao:

```bash
cd /root
sha256sum -c csatoj-<commit>-source.tar.gz.sha256
/home/csat/dmojsite-vnoj/bin/python -B /root/deploy-csatoj-<commit>.py --apply --migrate-csat
```

Chỉ chạy dòng deploy khi checksum báo `OK`. Runner chuẩn bị/build ở thư mục riêng,
kiểm cấu hình, sao lưu code/static/MySQL, kiểm migration lần nữa rồi cập nhật và
khởi động lại **web**. Guard chỉ nhận `judge.0247_portal_links`,
`csat_onboarding.0001_initial`, `csat_portal_access.0001_initial` còn thiếu.
Migration khác làm dừng; không bỏ qua guard hoặc chạy migrate thủ công để ép qua.
Trong lúc chuyển bản, web ngừng ngắn. Cấu hình, media và dữ liệu đề được giữ lại.

Sau `DEPLOY_OK`, kiểm cấu hình API mà chưa mở xuất dữ liệu:

```bash
cd /home/csat/site-vnoj
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B manage.py check_portal_accounts --allow-disabled --probe-cache
systemctl is-active dmoj-site-vnoj.service
```

Thông báo không có grant active là bình thường. Nếu thiếu khóa/instance/cache,
hoàn thiện cấu hình rồi chạy lại preflight; không bật để vượt lỗi.

## Bật và thu hồi

Deploy mã không đồng nghĩa Portal đã hoàn thiện. Khi backend Portal sẵn sàng,
bật `CSAT_PORTAL_ACCOUNTS_ENABLED` và `CSAT_PORTAL_CONNECTIONS_ENABLED`, giữ mode
`grants` và hai API cũ tắt; restart web và chạy preflight không `--allow-disabled`.
Chỉ admin OJ có quyền cấp kết nối mới được cấp mã. Pilot tài khoản được duyệt,
kiểm exchange/retry, dữ liệu, hạng lớp, thu hồi và quyền phụ huynh phía Portal.
Kiểm nginx/Cloudflare không cache `/api/csat/*`, `/csat/portal-connections/*`;
không ghi khóa/body nhạy cảm vào log/APM.

Khi lỗi: tắt hai cờ mới, restart web, giữ mode grants; không fallback scopes.
Runner tự phục hồi code/static khi lỗi trong bước chuyển bản, giữ các bảng bổ sung
đã tạo; không tự phục hồi DB hoặc xóa dữ liệu. Đường dẫn backup được in khi chạy.
Nếu báo `ROLLBACK_NEEDS_ATTENTION`, giữ backup và kiểm lỗi trước khi thử lại.
