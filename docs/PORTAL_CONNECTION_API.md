# Kết nối tài khoản: bàn giao OJ → Portal

**Chốt luồng 26/10/2026:** admin Portal dùng mã OJ để nối hồ sơ học sinh với tài
khoản OJ. Phụ huynh dùng mã mời riêng của Portal, không dùng lại mã OJ. Quyền OJ
đã kích hoạt không tự hết hạn; thêm/bớt phụ huynh không cấp lại mã OJ. Mã 10 phút
và receipt 24 giờ không phải thời hạn liên kết.

**26/10 — đã sửa ở OJ local:** chặn bí mật trong báo cáo lỗi, kiểm revision từng
thành viên roster trước/sau tổng hợp, kiểm cấu hình khi flags tắt và chặn migration
ngoài danh sách duyệt. Chưa phát hành/bật production. Xem
[kết quả kiểm chứng và bước phát hành còn lại](PORTAL_CONNECTION_REVIEW.md).

25/10/2026: **phía OJ đã có mã local, chưa phát hành/bật production**. Theo quyết
định mới nhất, đợt này chỉ làm OJ và bàn giao API; Portal, xác minh phụ huynh và
nghiệm thu hai hệ thống thực hiện ở đợt riêng. [Kế hoạch](PORTAL_CONNECTION_PLAN.md).

## 1. Phạm vi và quyền

OJ admin active + staff + permission
`csat_portal_access.manage_portal_connections` được cấp/thu hồi; superuser dùng
quyền Django hiện có. Nút **Kết nối với CSAT Portal** xuất hiện trên hồ sơ khi
feature bật. Menu **Thành viên → Kết nối Portal** mở `/csat/portal-connections/`:
tìm username, sắp xếp, phân trang 50 tài khoản; hiển thị điểm/số bài/tổ chức,
trạng thái và thao tác. Danh sách admin gồm cả tài khoản ẩn/vô hiệu; không sửa
bảng xếp hạng công khai.

**Kết nối** tạo mã ngay bằng POST có CSRF + revision, không hỏi xác nhận.
`pending` cho tạo mã mới (mã cũ mất hiệu lực); `active` chỉ cho huỷ, không cấp
lại mã trực tiếp từ bảng. **Huỷ kết nối** hiển thị cảnh báo, chỉ thu hồi sau POST
xác nhận. Xung đột revision hoặc vừa được Portal đổi mã trả 409, không ghi đè.
Trang `/csat/portal-connections/<profile_id>/` giữ nguyên để dự phòng, vẫn có ô
xác nhận. GET không cấp/thu hồi quyền. Mã chỉ xuất hiện trong response tạo mã;
trang độc lập không tải analytics/script, `private, no-store`, `same-origin`.
Chỉ mã kết nối được hiển thị, không hiển thị API key.

Portal sở hữu mapping học sinh/phụ huynh/lớp/buổi. OJ chỉ lưu grant, mã đã băm,
receipt và audit hành động. Không tự tạo phụ huynh, membership hoặc `PortalLink`.
Không xác thực bằng email, không xuất toàn bộ tài khoản. Grant chọn tài khoản;
phạm vi dữ liệu và các quy tắc điểm/hạng vẫn theo [API accounts](PORTAL_ACCOUNT_API.md).

Trạng thái: chưa có grant → `pending` khi tạo mã → `active` sau đổi mã → `revoked`
khi thu hồi. Tạo mã mới cũng dừng quyền cũ và tăng revision. Mã hết hạn không tự
kích hoạt/thu hồi; admin tạo mã mới. Không gọi trạng thái OJ là “đã liên kết phụ huynh”.

## 2. Backend Portal gọi API

Prefix `https://csatoj.vn/api/csat/v2/`. Header chung:

| Header | Giá trị |
|---|---|
| `X-CSAT-OJ-Instance` | UUID nguồn OJ đã cấu hình; không đổi khi deploy thường lệ |
| `X-CSAT-Portal-Key` | Manage key cho `connections/`; read key cho `accounts/` |
| `Content-Type` | `application/json` khi POST |
| `X-CSAT-Grant-Revision` | Bắt buộc khi đọc `accounts/<id>/...` trong mode grants |

Hai khóa khác nhau, chỉ lưu trên server. Không đặt trong URL, browser, log hoặc
`NEXT_PUBLIC_*`. Fetch HTTPS, không redirect, timeout 5–8 giây, `cache: no-store`.
Không CORS. Mã kết nối nhập vào form admin Portal, gửi backend bằng POST; không
đưa vào query, localStorage, analytics hoặc log request body.

### Đổi mã

`POST connections/exchange/`

```json
{"code":"<mã 43 ký tự từ OJ>","request_id":"30000000-0000-4000-8000-000000000001"}
```

Mã ngẫu nhiên 256 bit, dùng một lần, hết hạn sau 10 phút. Body chỉ hai field này,
tối đa 2 KiB. Portal tạo/lưu request UUID **trước** khi gọi; không đổi UUID khi retry.
Response ví dụ (dữ liệu giả):

```json
{
  "api_version": "csat-portal-v2",
  "instance_id": "20000000-0000-4000-8000-000000000001",
  "as_of": "2026-10-25T09:00:00+00:00",
  "data": {
    "account": {"profile_id": 123, "username": "student_demo", "url": "/user/student_demo"},
    "grant": {"id": 7, "revision": 1, "status": "active"}
  }
}
```

Cùng UUID/cùng mã trả cùng kết quả trong 24 giờ nếu grant còn hiệu lực. Cùng UUID
khác mã trả 409; hai yêu cầu khác nhau tranh cùng mã chỉ một thành công. Mã gốc
không lưu DB OJ; snapshot receipt giữ danh tính lúc đổi mã, có thể khác username
hiện tại sau đổi tên. Profile ID vẫn giữ nguyên.

### Đối soát khi timeout

- `GET connections/exchanges/<request_id>/`: cùng dữ liệu receipt, kiểm grant
  hiện tại. 404 nghĩa chưa có receipt hoặc đã quá 24 giờ, **không đủ kết luận**
  yêu cầu trước thất bại. Nếu mã còn hiệu lực, retry cùng mã/UUID; không có mã thì
  giữ pending và yêu cầu admin tạo mã mới. Không lưu bản rõ mã ở DB Portal.
- `GET connections/accounts/<profile_id>/`: `data.grant = {id, revision, status}`;
  không trả thông tin phụ huynh. Dùng cho quản lý/đối soát, không tự cập nhật revision
  mapping phụ huynh khi thấy có quyền mới.

### Đọc dữ liệu học tập

Giữ sáu route `accounts/` hiện có. Với mọi route có profile ID, gửi revision đã
được admin Portal xác nhận. Thiếu/sai revision trả 409; inactive/revoked trả 404.
OJ kiểm trước và sau tổng hợp dữ liệu. Không tự lấy revision mới để gọi lại.
`accounts/resolve/?username=...` chỉ trả identity tài khoản active grant; không có
revision và không đủ để kích hoạt mapping. Portal chỉ dùng resolver cho quản lý.

Hạng lớp dùng roster Portal gửi. Trong mode grants, body `class-results/` bổ sung
`roster_grants`: danh sách `{profile_id, revision}` của **mọi** ID trong
`roster_profile_ids`, lấy từ mapping đã xác nhận; không tự lấy revision mới từ OJ.
[Request mẫu](examples/portal-account-class-request.json).

Thiếu field/thiếu thành viên, sai revision, tài khoản inactive hoặc grant bị thu hồi
làm `roster_complete=false`, `class_rank` và `class_participants` null. OJ kiểm gộp
trước/sau tính hạng; không trả danh tính/điểm của bạn cùng lớp. Hạng toàn contest
giữ theo quyền bảng điểm. Entry trùng/ngoài roster, revision không phải số nguyên
dương hoặc sai cấu trúc trả 422 `invalid_roster_grants`. Mode scopes giữ body cũ.

## 3. Các lỗi cần xử lý

Body lỗi `{ "error": "machine_code" }`, không kèm mã kết nối hay bí mật.

| HTTP / code | Xử lý ở Portal |
|---|---|
| 401 `unauthorized` | Kiểm khóa dịch vụ; không hỏi phụ huynh nhập khóa |
| 404 `not_found` | Feature chưa bật/route không khả dụng; không fallback API cũ |
| 404 `account_unavailable` | Dừng xuất tài khoản, xóa số liệu đang hiển thị |
| 404 `receipt_unavailable` | Đối soát như trên; không coi là xác nhận exchange thất bại |
| 409 `source_mismatch` | Dừng do sai nguồn OJ |
| 409 `grant_revision_conflict` | Dừng mapping cũ, admin phải xác nhận lại |
| 409 `idempotency_conflict` | Không tái dùng UUID cho thao tác/mã khác |
| 422 `invalid_connection_code` | Mã sai/hết hạn/đã dùng; cùng thông báo, không lộ tài khoản |
| 422 `invalid_uuid`, `invalid_json`, `invalid_payload` | Sửa request |
| 422 `invalid_roster_grants` | Sửa cấu trúc các phiên liên kết trong roster |
| 413 `payload_too_large` / 405 `method_not_allowed` | Sửa body/method |
| 429 `rate_limited` | Chờ `Retry-After: 60`, không lặp gọi tức thì |
| 503 `not_configured`, `temporarily_unavailable` | Hiển thị chưa kết nối, giữ thao tác pending |
| 500 `temporarily_unavailable` | Có thể DB đã ghi thành công: đối soát receipt hoặc retry cùng mã/UUID |

Limit connections mặc định 30 request/phút/manage key, bucket riêng với các route
cũ; accounts giữ 120/phút/read key. Redis/Memcached chung. Mọi JSON response có
`private, no-store`; kiểm Cloudflare/nginx bypass `/api/csat/*` và trang admin
`/csat/portal-connections/*`. Trang chứa mã không nạp analytics/script và có CSP.

120/phút là tổng của cả Portal, không phải từng phụ huynh. Không poll summary hoặc
toàn bộ lịch sử cùng nhịp contest. Portal gộp các lượt đọc cùng học sinh/revision,
dừng khi tab ẩn, backoff 429/lỗi; vẫn kiểm quyền từng phụ huynh. Chọn nhịp gọi sau
khi đo tải pilot, không mặc định mọi màn hình gọi 5–10 giây.

Lỗi bất ngờ trong handler CSAT được chặn trước reporter email/Discord: log chỉ
vị trí mã, không exception message, request, locals hoặc template context. Không
thay logger DMOJ. Hạ tầng/APM riêng phải tự tắt thu thập body/header chứa bí mật.

## 4. Việc bắt buộc phía Portal — chưa thực hiện

1. Thêm nhập mã tại `/admin/oj`; chỉ admin đã đăng nhập/kiểm quyền được gọi backend
   exchange. Lưu pending + UUID, unique mapping hai chiều học sinh ↔ instance/profile.
2. Lưu grant ID/revision, chỉ active sau ghi DB thành công. Nếu OJ thành công nhưng
   Portal lỗi DB, lấy receipt hoàn tất lại; không tự tạo liên kết thứ hai.
3. Kiểm quyền phụ huynh đúng con ở backend trước/sau fetch. Hoàn thiện xác minh
   phụ huynh ở đợt riêng; biết số điện thoại không đủ mở dữ liệu học tập riêng tư.
4. Khi mất quyền/409, xóa dữ liệu hiển thị và không tự dùng revision mới. Khi lỗi
   mạng/429 chỉ giữ dữ liệu cũ có nhãn thời gian nếu quyền phụ huynh còn hợp lệ.
5. Tắt caller liên kết/parent-batch v2 cũ khi chuyển sang grants. Mode grants OJ
   chặn các reader v1/v2 cũ ngay cả khi quên tắt cờ; không có đường đọc fallback.
   Không xóa bảng/outbox cũ; chuyển lớp/buổi/roster phía Portal bằng đợt riêng.
   Resolver tổ chức/list contest cũ cũng bị chặn: dùng accounts đã cấp quyền hoặc
   cấu hình admin để chọn tổ chức/contest. OJ không tự tạo membership.
6. Cấp mã mời phụ huynh riêng, gắn đúng hồ sơ/người nhận, có hạn dùng và dùng một
   lần. Thu hồi một phụ huynh không thu hồi grant OJ dùng chung của học sinh.

## 5. Chuẩn bị OJ — chưa chạy production

Quy trình phát hành hiện hành: [PORTAL_CONNECTION_DEPLOY.md](PORTAL_CONNECTION_DEPLOY.md).

Sau phát hành gói mới và backup, kiểm `migrate csat_portal_access --plan`, chỉ áp
migration `csat_portal_access.0001_initial` và phụ thuộc đã kiểm. Không dùng nguyên
runner `0a073a16`: allowlist của runner đó chưa có app mới. Không chạy migrate tổng
để bỏ qua migration lạ. Không restart judge/bridge.

Mã mới có `manage.py check_csat_migrations`: chỉ đọc kế hoạch, chấp nhận đúng
`judge.0247_portal_links`, `csat_onboarding.0001_initial` và
`csat_portal_access.0001_initial` còn thiếu; migration khác hoặc chiều ngược đều
dừng. Chạy trên staging của gói mới, kiểm lại ngay trước migrate sau backup.
Lệnh này không tự migrate, đóng gói hoặc xác nhận CI của bản phát hành.

Cấu hình trong `dmoj/local_settings.py`, giữ instance/keys hiện có nếu hợp lệ:

```python
CSAT_PORTAL_ACCOUNT_ACCESS_MODE = 'grants'
CSAT_PORTAL_ACCOUNTS_ENABLED = False
CSAT_PORTAL_CONNECTIONS_ENABLED = False
CSAT_PORTAL_V2_ENABLED = False
CSAT_PORTAL_API_ENABLED = False
CSAT_PORTAL_CONNECTIONS_RATE_LIMIT = 30
```

Mode mặc định vẫn `scopes` để không đổi caller đang chạy. Chế độ grants bỏ qua
allowlist profile/tổ chức; không tự nhập scope cũ thành grant. Sau migrate dùng
`manage.py check_portal_accounts --allow-disabled --probe-cache`. Khi bật
connections cần manage key 32–512 ký tự khác read key; preflight kiểm cả khóa này
và limiter connections ngay khi hai cờ đang tắt. Không có grant được báo
rõ, không tự mở tài khoản. Chỉ bật hai cờ sau khi Portal sẵn sàng và pilot đạt.

Rollback: tắt hai cờ, giữ mode grants và bảng/audit; không chuyển về scopes để
vượt thu hồi. Receipt hết hạn không dùng lại được nhưng hiện chưa có lịch tự dọn
metadata; không chứa mã bản rõ. Không có cron, webhook hoặc cam kết đồng bộ tức thì
giữa hai server. Thu hồi không xóa dữ liệu đã được tải về trước đó.

## 6. Kiểm chứng

26/10: lượt tổng hợp cuối đạt **151/151 tests MySQL 8.0.46**, gồm các ca mới
về báo cáo lỗi, roster revisions, retry sau lỗi serialize, batch 200 học sinh/
20 contest và guard migration. Lint toàn bộ Python, model/migration, checksum LF
và generator runner đạt. [Số đo và giới hạn](PORTAL_CONNECTION_REVIEW.md).
Chưa commit/push hoặc chạy CI cho bản này; chưa triển khai production.

Lượt trước 25/10: MySQL 8.0.46 local có 135 ca đạt, gồm 22 ca app mới và 113 ca hồi quy API/quyền
bài/contest. Có hai kết nối DB thật kiểm tranh mã, trùng UUID giữa hai tài khoản,
thu hồi đồng thời exchange; kiểm CSRF, XSS template, stale revision và request đang
đọc gặp thu hồi. Lint, migration không lệch model đạt; Edge kiểm 8 trường hợp
mobile/desktop sáng/tối. CI đã thêm app mới nhưng chưa chạy trên commit phát hành
mới. Không coi những kiểm thử này là xác nhận quyền phụ huynh tại Portal.
