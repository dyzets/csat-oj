# API CSATOJ → Portal phụ huynh

Định hướng hiện tại 25/10/2026: [API tài khoản chỉ đọc](PORTAL_ACCOUNT_API.md),
Portal quản lý liên kết; xuất dữ liệu học tập theo quyền tài khoản. Mã mới mặc định
tắt. Hợp đồng v1 và liên kết v2 bên dưới giữ làm tham chiếu, không bật thay accounts.

Kế hoạch mở rộng học sinh–tài khoản, lớp–tổ chức và buổi–nhiều contest ngày
23/10/2026: [PORTAL_OJ_LINKING_PLAN.md](PORTAL_OJ_LINKING_PLAN.md).
API v2 đã có mã local, chưa bật production; xem [hợp đồng và triển khai v2](PORTAL_API_V2.md).
Hợp đồng v1 bên dưới được giữ nguyên. Phần hiện trạng 19/10 là mốc trước tích hợp v2.

Trạng thái 19/10/2026: đã chuẩn bị mã local, chưa bật production. Người dùng yêu
cầu bật production và sẽ cung cấp nơi cấu hình. Portal hiện chưa gọi API, chưa có
mapping học sinh–tài khoản OJ. API này là phần mở rộng riêng, không đổi API sync VNOJ.

## Luồng và quyền

`Phụ huynh → Portal kiểm phiên + parent_student_links → mapping student_id/Profile.id
→ máy chủ Portal gọi OJ → trả số liệu của đúng học sinh`.

- Mapping phải được admin xác nhận; dùng **Profile.id**, không dùng tên, email hoặc
  username làm khóa ghép. Đổi username không đổi liên kết. Không tái sử dụng mapping
  nếu tài khoản bị xóa/tạo lại hoặc thay database.
- Portal kiểm quyền ở server/RPC mỗi lần truy xuất; không nhận Profile ID tùy ý từ
  trình duyệt rồi chuyển thẳng sang OJ. Scope OJ là lớp bảo vệ thêm, không thay quyền phụ huynh.
- Khóa riêng `X-CSAT-Portal-Key` chỉ từ máy chủ; không Bearer, không key trong URL,
  không `NEXT_PUBLIC`, không CORS cho browser. GET duy nhất; response `private, no-store`.
- Không trả password, email, điện thoại, mã nguồn bài nộp hay danh sách đối thủ.
  Để trống scope thì chặn tất cả; sai key 401, ngoài scope/không tồn tại 404.

## Hợp đồng v1

Prefix `/api/csat/v1/`; envelope: `{api_version: "csat-portal-v1", as_of: ISO8601, data: ...}`.
`as_of` là thời điểm đọc, không phải thời điểm chấm lại xong; số liệu có thể đổi sau rejudge.

| GET | Dữ liệu |
|---|---|
| `students/{profile_id}/` | Account: `profile_id`, `username`; `site_rating` có thể null; `scope=public_practice_non_contest`; metrics: submissions, attempted, solved, total, points, last_submission_at |
| `students/{profile_id}/contests/{contest_key}/` | Account, contest key/name/start/end; `scope=contest_live`; status và metrics: submissions, attempted, solved, total, score, rank, participants |

- **Luyện tập:** chỉ bài công khai, chưa xóa, ngoài tổ chức; chỉ lượt nộp ngoài contest.
  `submissions` là số lần nộp; `attempted` là số bài khác nhau; `solved` là bài có AC
  đã chấm xong, không chỉ pretest; `points` là tổng điểm tốt nhất mỗi bài đã chấm.
  `total` là tổng bài công khai hiện có. Không gắn nhãn đây là toàn bộ bài riêng tư của con.
- **Contest:** chỉ LIVE, không virtual/spectate; score đọc nguyên giá trị đã lưu.
  Rank đồng hạng theo score giảm, cumtime tăng, tiebreaker tăng, bỏ người disqualified;
  không xuất danh tính đối thủ. Solved đếm AC cuối cùng theo bài, không đếm lần nộp trùng/pretest.
- Chỉ trả metrics contest khi đã kết thúc, visible, scoreboard không luôn ẩn và
  không còn frozen. ICPC/VNOJ có thể giữ frozen sau kết thúc; không tự mở băng.
  Trạng thái `withheld`, `not_participated`, `disqualified` trả `metrics: null`;
  Portal không biến null thành 0 bài/hạng 0. Đây là chính sách v1 thận trọng, chưa có live ranking.
- Request không ghi dữ liệu/chạy tính lại điểm; không có đồng bộ nền hoặc lịch gửi email.

## Cấu hình production

Đặt ở môi trường tiến trình Django hoặc `dmoj/local_settings.py` đang triển khai:

| Biến | Giá trị cần cung cấp |
|---|---|
| `CSAT_PORTAL_API_ENABLED` | env `true`; khi dùng local_settings đặt boolean `True` |
| `CSAT_PORTAL_API_KEY` | Khóa ngẫu nhiên riêng, 32–512 ký tự; lưu cùng khóa ở server Portal |
| `CSAT_PORTAL_STUDENT_IDS` | env danh sách Profile ID đã xác nhận, ngăn bằng dấu phẩy; local_settings dùng tuple/list |
| `CSAT_PORTAL_CONTEST_KEYS` | env danh sách mã contest được duyệt, ngăn bằng dấu phẩy; local_settings dùng tuple/list |
| `CSAT_PORTAL_RATE_LIMIT` | Mặc định 60 request/phút/khóa; override số nguyên qua local_settings nếu cần |

Không cần bật `VNOJ_ENABLE_SYNC_API` hoặc dùng `GLOBAL_API_KEY` để sử dụng các route
này. API sync cũ chưa có scope Portal và có khóa mẫu trong source; không bật nó để
thay cho hợp đồng phụ huynh. Giữ tương thích caller cũ, không đổi khóa cũ trong đợt này.

Portal dùng env server `CSAT_OJ_BASE_URL` (origin HTTPS thật) và `CSAT_OJ_API_KEY`;
fetch header `X-CSAT-Portal-Key`, `cache: 'no-store'`, timeout 5 giây. 429 theo Retry-After;
lỗi/timeout hiển thị chưa cập nhật, không xóa dữ liệu đã có hoặc báo 0. Đây là hợp đồng
bàn giao, chưa thêm các biến hay adapter vào repo/deployment Portal.

## Trình tự bật và nghiệm thu

1. Nhận nơi cấu hình OJ/Portal và revision đang chạy; xác nhận scope ID/mã contest.
   Không gửi khóa vào chat/log. Dùng kho secret của môi trường.
2. Chạy CI Python 3.12/MySQL 8, nhất là `test_portal_metrics`, `test_organization`,
   `test_problem`, API sync cũ; build/styles và lint theo workflow. Dùng DB thử riêng.
3. Portal thêm mapping có audit và kiểm parent_student_links ở API/RPC; kiểm nhiều
   con, truy cập chéo, hủy liên kết, đổi username, không có dữ liệu. Chưa có bước này
   thì bật API OJ cũng chưa làm phụ huynh thấy số liệu.
4. Đặt cấu hình; dùng Redis/Memcached chung cho limiter. Chạy
   `python manage.py check_portal_api` (chỉ đọc DB, không in key/hồ sơ); restart web workers.
5. Reverse proxy/Cloudflare không cache `/api/csat/v1/*`, bảo toàn header API và HTTPS.
   Smoke từ server Portal: đúng/sai key, ngoài scope, contest frozen, một số liệu đối chứng.
   Không diễn giải HTTP 200 là đã kiểm đủ số liệu hoặc quyền phụ huynh.
6. Tắt nhanh: `CSAT_PORTAL_API_ENABLED=false`, restart; route trả 404. Thu hồi scope
   hoặc xoay key ở hai server khi cần; không migration/rollback dữ liệu.

Đã chạy local: 11 test lớp HTTP/quyền với Django 4.2.30 (`scripts/test-portal-access.py`),
flake8 và diff check. GitHub Actions của `16949816` đã chạy thành công job unit
Python 3.12/MySQL 8 (`manage.py test judge urlshortener`), gồm tests API trong `judge/tests/`.
Local vẫn chưa có MySQL đầy đủ. Mapping/quyền phía Portal, cấu hình production
và số liệu đối chứng vẫn chưa nghiệm thu; API chưa được bật.
