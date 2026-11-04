# Ranh giới phần mở rộng CSAT

## Lịch lượt nộp — 04/11/2026, local chưa deploy

`judge/csat_portal/activity.py` bổ sung aggregation theo ngày, `accounts.py`
dùng chung scope quyền với learning và thêm `data.activity`. Không sửa model,
migration, heatmap hồ sơ hoặc logic chấm DMOJ. Tối đa hai query bổ sung, không
N+1 theo ngày/lượt nộp. [Hợp đồng và kiểm chứng](PORTAL_ACTIVITY.md).

## Cấp quyền kết nối — mã local, chưa phát hành

26/10: đã hoàn thiện chặn bí mật trong lỗi tại `judge/csat_portal/errors.py`,
roster revisions theo batch, defer JSON contest không dùng, preflight cả khi tắt
flags và command `csat_portal_access/management/commands/check_csat_migrations.py`.
Không sửa logger hoặc model học tập DMOJ. [Kết quả mới nhất](PORTAL_CONNECTION_REVIEW.md).

[Bàn giao API](PORTAL_CONNECTION_API.md): app `csat_portal_access/` sở hữu model,
migration `0001_initial`, service, views, routes và tests. Các bảng mới chỉ lưu
grant/code digest/receipt/audit; không đổi trường model học tập DMOJ.

Ba điểm nối vào khung chung: một dòng đăng ký app `dmoj/settings.py`, một dòng
mount trang quản lý `dmoj/urls.py`, một include nút trong `templates/user/user-base.html`.
App tự đăng ký hàm Jinja kiểm cờ. Không thay CSS hoặc logic hồ sơ gốc.

Mã CSAT hiện có: `accounts.py` đổi scope theo mode, kiểm revision trước/sau đọc;
`urls_v2.py` mount connections; `v2.py` thêm cấu hình limiter cho subclass và chặn
reader cũ trong mode grants; `api.py` chặn reader v1 tương tự. Preflight hỗ trợ
grants. Mode scopes giữ hợp đồng trước đó; mode sai không mở quyền fallback.

Không đổi máy chấm, submission/contest/scoreboard hoặc API sync DMOJ. Grant thêm
hai truy vấn kiểm quyền cho mỗi request tài khoản, không thêm truy vấn theo từng
đối thủ. Roster grants thêm tối đa hai truy vấn gộp trước/sau tính hạng lớp.
Không có background polling/worker mới. CI thêm suite app CSAT.
Các nhận định “không migration/không sửa settings” dưới đây chỉ áp dụng đợt
API `0a073a16`. Portal không được sửa trong đợt này theo quyết định người dùng.

Kiểm chứng local 25/10: 135 test MySQL đạt (22 cấp quyền/template/tranh chấp,
113 API và quyền bài/contest hiện có); lint và kiểm migration model đạt. Edge:
8 trường hợp 375/768/1280/1440px, sáng/tối, không tràn, focus bàn phím và nút đủ
44px. Dữ liệu test giả; chưa chạy CI commit mới, đo tải hoặc nghiệm thu production.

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
