# Ranh giới phần mở rộng CSAT

## API tài khoản — 25/10/2026

| Phần | Nơi sở hữu |
|---|---|
| Truy vấn, lọc quyền, thống kê và hạng cho Portal | `judge/csat_portal/accounts.py` |
| Cờ bật mặc định tắt; loại cache được hỗ trợ | `judge/csat_portal/config.py` |
| Xác thực, giới hạn request, JSON và lỗi dùng chung API CSAT | `judge/csat_portal/v2.py` |
| Sáu route accounts | `judge/csat_portal/urls_v2.py` |
| Kiểm cấu hình và kết nối cache | `judge/management/commands/check_portal_accounts.py` |
| Kiểm thử phần mở rộng | `judge/tests/test_portal_accounts*.py` |
| Cấu hình riêng production, không đưa vào Git/gói phát hành | `dmoj/local_settings.py` |

Đặt namespace CSAT trong app `judge` để tận dụng đăng ký URL/command hiện có;
không thêm app/model hoặc đổi tên bảng. Thư mục này là mã của CSAT, không phải
module upstream DMOJ. API đọc model/quyền DMOJ như một adapter; không chép hoặc
thay hàm chấm điểm. Không thể tách khỏi các model dữ liệu mà API phải đọc.

Đợt API tài khoản này **không sửa** `dmoj/settings.py`, model/migration, submission,
contest, scoreboard, judge server, bridge hoặc worker DMOJ. Các điểm nối URL và
cấu hình CSAT đã có từ các đợt trước vẫn giữ nguyên. Không tuyên bố toàn bộ fork
CSATOJ giống nguyên upstream; các sửa đổi giao diện/tổ chức/category trước đó
không nằm trong đợt API này và không bị hoàn tác.

`PortalLink` và route liên kết v2 cũ vẫn tồn tại để tương thích; accounts không
đọc/ghi chúng. Portal sở hữu liên kết và quyền phụ huynh. Chỉ bật
`CSAT_PORTAL_ACCOUNTS_ENABLED`; không cần bật API mutation cũ hoặc sync API VNOJ.

## Review và hiệu năng

Review toàn bộ diff API cùng các call site DMOJ, sau đó sửa hai vấn đề:

- **P2 — Tránh tải mọi participation để tính tổng:** trước sửa, mỗi summary đọc
  cả JSON `format_data` của mọi lượt thi ảo và lặp cùng contest. Hiện đọc mỗi
  contest một lần, chỉ lấy trường cần thiết; timing LIVE chỉ đọc khi bảng điểm
  yêu cầu đã hoàn thành lượt thi. Test 30 lượt ảo có payload lớn xác nhận không
  truy vấn `format_data`, chỉ kiểm scoreboard một lần.
- **P2 — Không chấp nhận cache thiếu bộ đếm phù hợp:** preflight trước sửa còn
  chấp nhận FileBased/Database cache. Hiện chỉ chấp nhận Redis/Memcached được
  liệt kê trong config; `--probe-cache` kiểm add/incr/delete bằng khóa tạm, không
  lưu dữ liệu học sinh. Test kiểm loại backend sai và lỗi kết nối cache.

Hạng được tính bằng SQL aggregate, không tải danh sách đối thủ; số truy vấn
không tăng theo sĩ số contest. Mỗi trang tối đa 100 lượt thi; batch tối đa 20
contest/200 profile; mặc định 120 request/phút/read key dùng chung. API không ghi
database học tập; rate limiter có ghi cache. Không cache dữ liệu riêng tư.

Giới hạn còn lại: summary phải tổng hợp lịch sử nộp bài được phép xem; chi phí
vẫn tăng theo dữ liệu. Trang lịch sử tính metrics theo từng item, không có lời
hứa chi phí cố định cho 100 contest. Portal nên dùng 20 item/trang, gộp request,
không poll tổng lịch sử mỗi 5 giây; poll contest 10–15 giây khi tab hiện. Chưa có
benchmark tải production hoặc snapshot nguyên tử giữa các truy vấn khi rejudge.

Local MySQL 8.0.46: 69 test API + 44 test quyền bài/contest đạt; lint đạt. CI phải
kiểm đúng commit phát hành. Không coi test local là xác nhận Portal đã kiểm đúng
phụ huynh hoặc production đã bật. SSH từ môi trường làm việc chưa xác thực được;
quy trình bật production nằm trong [hướng dẫn triển khai](PORTAL_ACCOUNT_DEPLOY.md).
