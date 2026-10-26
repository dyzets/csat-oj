# OJ → Portal: kết quả hoàn thiện

26/10/2026. Chỉ sửa OJ, không can thiệp Portal. Mã local đã kiểm thử; chưa phát
hành/bật production. Dùng một agent rà soát độc lập quyền truy cập và bản sửa.

## Luồng và phạm vi đã chốt

Admin Portal nối hồ sơ học sinh ↔ tài khoản OJ bằng mã OJ một lần/10 phút.
Grant đã kích hoạt không tự hết hạn; receipt 24 giờ chỉ để retry/đối soát.
Cấp lại mã OJ dừng quyền cũ và tăng revision.

Phụ huynh tạo tài khoản Portal và nhập **mã mời riêng do Portal cấp**. Portal
xác minh người nhận, kiểm quyền đúng con rồi gọi OJ từ backend. Thêm/bớt phụ
huynh không cấp lại/thu hồi grant OJ của học sinh. Biết số điện thoại không tự
cấp quyền. OJ không lưu hoặc xác minh quan hệ phụ huynh.

## Đã hoàn thiện ở OJ

| Phần | Kết quả |
|---|---|
| Cấp quyền | App riêng `csat_portal_access`, bốn bảng, migration, admin UI/permission/CSRF, exchange, receipt, thu hồi và revision |
| Bảo vệ mã | Ngẫu nhiên 256 bit, DB chỉ lưu digest, read/manage key riêng, khóa hàng/transaction, no-store |
| P1 — báo cáo lỗi | `judge/csat_portal/errors.py` chặn lỗi handler trước reporter email/Discord; chỉ log vị trí mã, không exception message/request/locals/context. Không sửa logger DMOJ |
| P2 — roster cũ | Body thêm `roster_grants`; kiểm theo batch trước/sau tính hạng. Thiếu/sai phiên/mất quyền → hạng lớp null; giữ hạng toàn contest theo quyền |
| Hiệu năng | Không tải `format_data` lớn khi đọc contest/class; hạng aggregate SQL, không truy vấn từng đối thủ |
| Preflight | Mode grants kiểm cả manage key/limiter khi hai flags tắt; không tự mở scope khi chưa có grant |
| Migration | `check_csat_migrations` chỉ chấp nhận ba migration CSAT đã duyệt; kế hoạch khác/chiều ngược bị chặn, command không ghi DB |
| Tương thích | Grants chặn reader v1/v2 cũ, kể cả resolver tổ chức/list contest; scopes giữ contract cũ |

Lỗi 500 không có nghĩa thao tác chưa ghi DB. Exchange retry cùng mã/UUID hoặc
lấy receipt; test xác nhận phục hồi sau lỗi serialize mà không kích hoạt lần hai.
Log CSAT giữ đường dẫn/hàm/dòng để chẩn đoán, không có payload. APM/proxy tùy
chỉnh nằm ngoài request boundary này: phải kiểm riêng cấu hình thu thập bí mật.

## Kiểm chứng

- MySQL 8.0.46 local: 151/151 ca API/quyền/template/tranh chấp/release guard đạt
  trong lượt chạy tổng hợp cuối. Có kiểm đồng thời cấp mã/đổi mã/thu hồi, UUID trùng, stale
  revision, peer đổi quyền trong lúc đọc, hidden/frozen và retry sau ghi DB.
- Ép lỗi thật khi thiếu template và lỗi JSON/service/serialize: response/log và
  báo cáo text/HTML dựng từ log không chứa mã hoặc khóa. Lỗi đường truyền log
  không làm exception chứa bí mật thoát ra ngoài.
- Batch tối đa: 200 học sinh, 20 contest, 4.000 participation; 71 truy vấn/request.
  Phép đo local: median tuần tự 152,5 ms; 20 request qua 4 worker, p50 489,7 ms,
  p95 526,8 ms. Dữ liệu giả, cache bộ đếm local, không đo lịch sử nộp bài lớn hoặc
  năng lực VPS/Cloudflare; không dùng số này làm cam kết production.
- Lint toàn bộ Python source, model/migration và checksum LF đạt. Generator
  runner kiểm cú pháp và hai vị trí gọi guard đạt; chưa tạo archive mới.
  CI đã thu thập app mới; phải chạy lại đúng
  commit phát hành. UI admin trước đó đạt 8 trường hợp mobile/desktop sáng/tối;
  đợt này không đổi bố cục.

120 request/phút là giới hạn chung cho read key, không phải từng phụ huynh.
Không tự tăng limit/cache học tập. Portal gộp request cùng học sinh/revision sau
kiểm quyền từng phụ huynh, không poll toàn bộ lịch sử cùng nhịp contest; chọn nhịp
và hạn mức sau pilot. Không thêm worker/polling hoặc sửa máy chấm/điểm/contest.

## Còn lại khi phát hành

1. Commit/push, CI đúng commit, tạo gói mới kèm checksum LF và runner đã cập nhật
   guard. Không dùng runner `0a073a16` để migrate app mới. Generator local đã đổi
   sang command `check_csat_migrations`; chưa tạo/đưa gói mới lên VPS.
2. Backup, kiểm migration trên staging; giữ flags tắt, mode grants, không bật API
   cũ. Áp migration duyệt, preflight cache chung. Không restart judge/bridge.
3. Portal hoàn thiện adapter và quyền phụ huynh; pilot ba học sinh/một lớp/hai
   contest, nhiều phụ huynh cùng con; kiểm HTTPS/no-store/Cloudflare và thu hồi.
   Chỉ mở dữ liệu thật sau nghiệm thu. Rollback tắt accounts/connections, giữ
   mode grants và bảng/audit; không dùng scopes vượt thu hồi.

Không thêm dọn metadata tự động: mã/receipt hết hạn không dùng lại được, không
chứa mã bản rõ; audit và cửa sổ retry 24 giờ được giữ nguyên.

## Bàn giao Portal

[PORTAL_CONNECTION_API.md](PORTAL_CONNECTION_API.md) là contract hiện hành;
[PORTAL_ACCOUNT_API.md](PORTAL_ACCOUNT_API.md) giải thích số liệu và hạng.
Request roster mới có [fixture](examples/portal-account-class-request.json).

Portal lưu mapping unique hai chiều trong cùng nguồn OJ, instance/profile/grant/
revision và pending UUID trước exchange. OJ active chỉ nghĩa được đọc; Portal chỉ
cho xem sau ghi mapping thành công. 404/409 dừng dữ liệu/mapping phù hợp, không
tự lấy revision mới. Portal sở hữu mã mời phụ huynh, lớp/roster/buổi/contest và
kiểm quyền đúng con; OJ không tự thêm membership hoặc liên kết bằng email/điện thoại.
