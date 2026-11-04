# API tài khoản CSATOJ → Portal

**04/11/2026 — bổ sung local:** summary có `data.activity` theo
[hợp đồng lịch lượt nộp](PORTAL_ACTIVITY.md). Giữ toàn bộ trường cũ, quyền và
phiên bản API; chưa deploy phần bổ sung này.

**Cập nhật 31/10/2026:** luồng admin OJ cấp quyền bằng mã dùng một lần đã có trong
commit `7ec5c16c`, push và CI đạt. Chưa xác nhận lại deploy/cờ API trên VPS.
Đọc [hướng dẫn bàn giao](PORTAL_HANDOFF.md) trước khi tích hợp. Xem [hợp đồng bàn giao Portal](PORTAL_CONNECTION_API.md).
Trong mode `grants`, accounts dùng active grant thay toàn bộ scope cấu hình và
yêu cầu `X-CSAT-Grant-Revision` ở các route có profile ID. Thiếu/sai revision trả
409; quyền bị thu hồi trả 404. Scope cấu hình bên dưới chỉ áp dụng mode `scopes`
(mặc định tương thích bản `0a073a16`); số liệu và cấu trúc JSON giữ nguyên.

Mã mặc định tắt; trạng thái bật thực tế cần người vận hành xác nhận, chưa nghiệm thu hai hệ thống.
Portal sở hữu liên kết học sinh, lớp, buổi và quyền phụ huynh. API mới không cần
`PortalLink` hoặc khóa quản lý để đọc. Mode grants cần migration app CSAT riêng;
đổi mã cần manage key. API v1/liên kết v2 cũ chỉ hoạt động trong mode scopes.

[Ranh giới với DMOJ và review](CSAT_EXTENSION_BOUNDARY.md) ·
[Triển khai/bật API grants trên VPS](PORTAL_CONNECTION_DEPLOY.md).

## Kết nối

Backend Portal gọi `https://csatoj.vn/api/csat/v2/` với header dịch vụ:
`X-CSAT-Portal-Key` (read key), `X-CSAT-OJ-Instance` (UUID nguồn).
Trong mode grants, mọi route có profile ID còn phải có `X-CSAT-Grant-Revision`
lấy từ mapping đã xác nhận. Không gửi khóa xuống browser, đặt trong URL/Git hoặc biến `NEXT_PUBLIC_*`.

| Method/path | Kết quả |
|---|---|
| GET `accounts/resolve/?username=<username chính xác>` | `profile_id`, `username`, `url` |
| GET `accounts/<id>/` | `account`, `learning`, `activity`, `site`, `counts`, `links` |
| GET `accounts/<id>/organizations/` | `account`, `items`, `next_cursor`; mỗi tổ chức có ID, slug, tên, URL |
| GET `accounts/<id>/contests/` | `account`, `items`, `next_cursor`; mỗi item là một lượt tham gia |
| GET `accounts/<id>/contests/<key>/` | Cùng cấu trúc danh sách, giới hạn trong một contest |
| POST `accounts/<id>/class-results/` | `account`, `roster_complete`, `class_rank_basis`, `contests`, `totals` |

Thành công: `{api_version: "csat-portal-v2", instance_id: UUID, as_of: ISO8601, data: ...}`.
URL trả về là đường dẫn tương đối trên OJ. Portal lưu `(instance_id, profile_id)`;
username chỉ để đối chiếu/hiển thị. Xóa/tạo lại tài khoản cần xác nhận liên kết mới.

JSON mẫu dùng dữ liệu giả: [tổng quan](examples/portal-account-summary.json),
[kết quả lớp](examples/portal-account-class-results.json). `null` khác 0; Portal
phải đọc status/state trước khi trình bày điểm, số bài và hạng.

Danh sách: `limit` mặc định 20, tối đa 100; `cursor` lấy nguyên từ `next_cursor`.
Sắp xếp ID giảm dần; cursor hết hạn sau 24 giờ và gắn với tài khoản/loại danh sách/
bộ lọc. `next_cursor: null` là hết trang. Không cộng lại các trang đã nhận.

Contest có `mode=all|live|virtual|spectate` (mặc định all). Summary/contest nhận
`from`, `until` dạng ISO8601 có múi giờ, khoảng `[from, until)`; URL-encode dấu `+`.
Thống kê bài lọc theo giờ nộp; lịch sử/số contest lọc theo giờ bắt đầu contest.
Điểm/rating hồ sơ và danh sách tổ chức luôn là trạng thái hiện tại.

## Dữ liệu và cách hiển thị

- `account`: ID OJ, username, URL hồ sơ. `learning.public_practice`: bài công khai
  ngoài contest; `learning.practice`: mọi bài ngoài contest học sinh được phép xem;
  `learning.learning_total`: gồm cả contest được phép công bố kết quả.
- Mỗi thống kê có `submission_count`, `attempted_count`, `solved_count`,
  `last_submission_at`. Lượt nộp khác số bài; bài khử trùng theo ID. AC phải chấm
  hoàn tất, không chỉ pretest. Chỉ lấy lượt nộp của học sinh đó; bài đã xóa bị loại.
- Bài/contest riêng tư được tính theo quyền tài khoản, kể cả thuộc tổ chức ngoài
  CSAT. Thu hồi quyền xem loại nội dung khỏi cả danh sách và tổng.
- `learning_total.status=limited` nghĩa là đã bỏ phần contest ẩn/frozen, không
  trình bày số đó thành tổng đầy đủ. `available` nghĩa là không bị giới hạn bảng điểm
  trong phạm vi hiện đang truy cập; không đồng nghĩa với lịch sử đã bị xóa/thu hồi.
- `site`: points, performance_points, problem_count nguyên giá trị hồ sơ OJ;
  rating, performance_rank, rating_rank, rank_status. Không cộng với learning.
  Rank null khi unlisted hoặc chưa có rating phù hợp. Rating là chỉ số, không phải hạng.
- `counts`: organizations, live_contests, virtual_participations, registered_contests.
  Đăng ký trước nhưng chưa thi không được tính là đã thi; thi ảo và spectate tách riêng.
- Item contest: `contest` (ID/key/name/url/start_time/end_time/format/organization),
  `participation` (ID/mode/virtual_index/state/start_time/end_time), `status`, `metrics`, `rating`.
- `metrics`: score, cumtime, contest_rank, contest_participants, rank_scope,
  class_rank, class_participants, submission_count, attempted_count, solved_count,
  assigned_count. Rank LIVE theo score giảm, cumtime/tiebreaker tăng; đồng hạng 1–1–3.
  Denominator là toàn bộ participation LIVE không disqualified trong bảng điểm OJ.
- Thi ảo có điểm riêng, `rank_scope=unranked_virtual`, không gán hạng LIVE.
  `participation.state` phân biệt registered/not_started/in_progress/completed/disqualified.
  Registered, not_started, disqualified và spectate có metrics null.
- `status=withheld`: metrics/rating null. `frozen`: dùng điểm và hạng frozen,
  các số bài/lượt nộp và rating null. Không vượt freeze bằng khóa Portal/quyền admin.
  `available`: trả số liệu đã lưu; `rating` nếu có gồm value và rated_at.
  Rejudge có thể đổi số liệu ở lần đọc sau; `as_of` chỉ là thời điểm tạo response.

## Hạng lớp và tổng bài buổi

POST chỉ đọc; ví dụ body (ID minh họa):

```json
{
  "contest_ids": [101, 102],
  "roster_profile_ids": [12, 13, 14],
  "roster_complete": true,
  "roster_grants": [
    {"profile_id": 12, "revision": 1},
    {"profile_id": 13, "revision": 3},
    {"profile_id": 14, "revision": 1}
  ]
}
```

Tối đa 20 contest/200 học sinh, không ID trùng, phải có học sinh đang hỏi trong
roster. Portal lấy roster lịch sử từ database sau kiểm quyền, không chuyển nguyên
danh sách do browser tự khai. OJ kiểm quyền xem contest của tài khoản được hỏi;
contest không được xem làm request trả 404. Không bắt contest thuộc allowlist tổ chức.

`roster_grants` áp dụng mode grants: revision của từng mapping đã xác nhận tại
Portal. Thiếu/sai phiên liên kết hoặc mất quyền ở bất kỳ thành viên nào khiến
roster không đầy đủ; kiểm theo batch trước/sau tổng hợp. Entry sai cấu trúc,
trùng/ngoài roster trả 422 `invalid_roster_grants`. Mode scopes không yêu cầu field này.

`class_rank_basis=portal_roster`. Nếu Portal đánh dấu roster thiếu hoặc có tài khoản
roster ngoài scope/không hoạt động, trả `roster_complete=false`, hạng lớp null; giữ
hạng toàn contest nếu được phép. Không trả danh tính/điểm các học sinh khác.
OJ không xác minh được sĩ số lớp Portal; Portal chịu trách nhiệm roster đúng buổi.

`totals` khử trùng bài giữa các contest LIVE của buổi; gồm bốn trường thống kê,
assigned_count và status. Phần withheld/frozen bị loại và đánh dấu limited.
Không tham gia trả trạng thái not_participated khi bảng điểm cho phép công bố.
Không cộng điểm hoặc trung bình hạng của các contest khác thang điểm.

## Cấu hình VPS và Portal

Đặt tại `/home/csat/site-vnoj/dmoj/local_settings.py`, sửa từng biến hiện có:

| OJ | Portal server env | Giá trị |
|---|---|---|
| `CSAT_PORTAL_ACCOUNTS_ENABLED` | Cờ của adapter Portal mới | Ban đầu False; True sau nghiệm thu |
| `CSAT_PORTAL_INSTANCE_ID` | `CSAT_OJ_INSTANCE_ID` | Cùng UUID v4 cố định; giữ nguyên nếu đã tạo |
| `CSAT_PORTAL_READ_KEY` | `CSAT_OJ_READ_KEY` | Cùng khóa riêng ngẫu nhiên 32–512 ký tự |
| `CSAT_PORTAL_STUDENT_IDS` | — | Tuple/list profile ID được phép; mặc định rỗng |
| `CSAT_PORTAL_ORGANIZATION_IDS` | — | Tuple/list tổ chức mà thành viên được xuất |
| `CSAT_PORTAL_V2_RATE_LIMIT` | — | Mặc định 120 request/phút/read key |
| — | `CSAT_OJ_ORIGIN` | `https://csatoj.vn` |

**Chỉ mode scopes cũ:** hai scope tài khoản cộng lại theo OR; rỗng cả hai thì chặn. Scope này chọn tài khoản,
không giới hạn tổ chức chứa bài/contest của tài khoản. Không cần scope contest v1,
khóa manage hoặc bật `CSAT_PORTAL_V2_ENABLED` cho route accounts.
**Mode grants đang bàn giao:** bỏ qua cả hai scope trên; bật connections/accounts,
giữ hai cờ API v1/v2 cũ False. Cần manage key riêng cho exchange, read key cho accounts.
Không dùng cấu hình scopes để triển khai luồng mới; xem PORTAL_CONNECTION_DEPLOY.md.

Sau triển khai mã và đặt cấu hình, kiểm trước khi bật:

```bash
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B /home/csat/site-vnoj/manage.py check_portal_accounts --allow-disabled --probe-cache
```

Lệnh kiểm cấu hình/phạm vi và khóa cache tạm, không in khóa hoặc hồ sơ. Dùng Redis/Memcached chung.
Sau nghiệm thu mới bật cờ và restart `dmoj-site-vnoj.service`; không restart judge.
Rollback grants: tắt accounts/connections, giữ mode grants và bảng/audit đã tạo;
không chuyển về scopes hoặc bật API cũ để vượt thu hồi. Bản API scopes `0a073a16`
không có migration mới; bản grant có migration app riêng.

Portal kiểm quyền phụ huynh–học sinh ở backend mỗi lần; fetch timeout 5–8 giây,
`cache: no-store`, không theo redirect. Giới hạn 120/phút dùng chung cả read key:
20 màn hình gọi mỗi 10 giây đã hết hạn mức, chưa kể summary/phân trang. Chọn nhịp
contest sau pilot, dừng khi tab ẩn, gộp request cùng học sinh/revision sau kiểm
quyền từng phụ huynh. Mất quyền thì xóa dữ liệu đang hiển thị; lỗi mạng
giữ dữ liệu cũ có nhãn thời gian, không ghi đè thành 0.

HTTP lỗi: 401 sai khóa; 404 tắt API/ngoài scope/không tồn tại/không được xem;
409 sai instance; 413 body quá lớn; 422 bộ lọc/cursor/body sai; 429 theo Retry-After;
503 cấu hình hoặc cache lỗi; 500 lỗi bất ngờ đã được chặn báo cáo bí mật.
Body `{error: machine_code}`. Mọi response của endpoint
có `private, no-store`; Cloudflare/nginx phải bypass `/api/csat/*`.

## Kiểm chứng

Tests trong `judge/tests/test_portal_accounts*.py` được CI MySQL hiện có tự thu thập.
Local 25/10: migration repository trên MySQL 8.0.46, 69 ca API mới/cũ và 44 ca
hồi quy quyền contest/bài tập đều đạt. Có kiểm phân trang/thu hồi quyền và số truy
vấn tính hạng không tăng theo số đối thủ. Môi trường test local dùng model thật, tắt startup signals
và dịch vụ ngoài; chưa thay thế lượt CI đầy đủ hoặc nghiệm thu hai server thật.

Cần xác nhận khi nghiệm thu production:

1. Portal chuyển adapter sang `accounts/`, lưu liên kết/roster tại Portal và kiểm
   phụ huynh đúng con. Repo Portal chưa được sửa trong đợt API này.
2. Dùng mode grants đã chốt; đặt read/manage key và instance trực tiếp ở hai server, kiểm cấu hình
   và Cloudflare/nginx không cache API. Không gửi khóa vào chat.
3. Pilot một lớp với hai contest, có người ngoài lớp; đối chiếu số bài/hạng/điểm,
   freeze/rejudge và thu hồi quyền. Đo tải khi nhiều phụ huynh cùng xem.

Tổng quan và các bảng được đọc qua nhiều truy vấn, không cam kết snapshot nguyên tử
toàn bộ lịch sử trong lúc chấm/rejudge. Phân trang ổn định theo ID nhưng số liệu có
thể thay đổi giữa hai lần gọi. Không coi command kiểm cấu hình hoặc response 200
là đã nghiệm thu quyền phụ huynh.
