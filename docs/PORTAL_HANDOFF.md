# Bàn giao API CSATOJ cho đội Portal

Cập nhật 31/10/2026, đối chiếu mã OJ `7ec5c16cbb2ce6501a374ed78ff60966c898581d`.
Commit đã push; [CI đạt 5 job](https://github.com/dyzets/csat-oj/actions/runs/40352183447).
Chưa xác nhận lại bản đang chạy/cờ API trên VPS hoặc nghiệm thu Portal–OJ.
**Bổ sung 04/11/2026:** OJ local đã thêm `data.activity` trên summary theo
[PORTAL_ACTIVITY.md](PORTAL_ACTIVITY.md). Không sửa Portal; phần bổ sung chưa deploy.

## Đọc theo thứ tự

1. Tài liệu này: luồng tích hợp và các quyết định đã chốt.
2. [PORTAL_CONNECTION_API.md](PORTAL_CONNECTION_API.md): đổi mã, receipt, revision, thu hồi, lỗi.
3. [PORTAL_ACCOUNT_API.md](PORTAL_ACCOUNT_API.md): endpoint, ý nghĩa số liệu, hạng và phân trang.
   [PORTAL_ACTIVITY.md](PORTAL_ACTIVITY.md): lịch lượt nộp theo ngày, phạm vi và chuyển năm.
4. JSON mẫu trong [examples](examples/portal-account-summary.json): dữ liệu giả, không phải dữ liệu production.
5. [PORTAL_CONNECTION_DEPLOY.md](PORTAL_CONNECTION_DEPLOY.md): chỉ dành cho người vận hành OJ.

Các tài liệu `PORTAL_API.md`, `PORTAL_API_V2.md` và các file `*_PLAN.md` là
API cũ/lịch sử thiết kế, không dùng làm hợp đồng triển khai luồng mới.

## Luồng đã thống nhất

1. Admin OJ mở **Thành viên → Kết nối Portal**, chọn đúng username và bấm Kết nối.
   Mã chỉ hiện một lần, dùng một lần trong 10 phút.
2. Admin Portal chọn hồ sơ học sinh đã có rồi nhập mã. Backend Portal đổi mã với OJ.
3. Portal lưu liên kết hồ sơ học sinh ↔ `(instance_id, profile_id)` và grant revision.
   Liên kết không tự hết hạn; chỉ hoạt động khi grant còn active, đúng revision và tài khoản còn hoạt động.
4. Phụ huynh tạo tài khoản Portal rồi nhập **mã mời riêng do Portal cấp**, được xem
   hồ sơ con và dữ liệu OJ tương ứng. Không dùng mã OJ làm mã mời phụ huynh.

Portal sở hữu học sinh, lớp, buổi, roster, invitation và quyền phụ huynh.
Mỗi lớp gắn một organization; mỗi buổi có thể nhiều contest do admin/gia sư chọn.
Mapping lớp/organization, buổi/contest lưu ở Portal, không có thao tác ghi mapping
này ở API grants OJ. Không dùng email/số điện thoại đơn thuần để tự mở dữ liệu.

## Cấu hình server-to-server

Base URL: `https://csatoj.vn/api/csat/v2/` — giữ dấu `/` cuối endpoint.
Tên env bên Portal dưới đây là quy ước bàn giao, Portal tự triển khai adapter:

| Env backend Portal | Lấy từ OJ |
|---|---|
| `CSAT_OJ_ORIGIN=https://csatoj.vn` | Origin cố định |
| `CSAT_OJ_INSTANCE_ID` | `CSAT_PORTAL_INSTANCE_ID` — UUID nguồn |
| `CSAT_OJ_READ_KEY` | `CSAT_PORTAL_READ_KEY` — đọc `accounts/` |
| `CSAT_OJ_MANAGE_KEY` | `CSAT_PORTAL_MANAGE_KEY` — `connections/` |

Bàn giao khóa qua kênh bí mật, không có khóa thật trong bộ docs. Chỉ backend gọi
OJ; không dùng cookie/session trình duyệt, không đưa khóa vào `NEXT_PUBLIC_*`, URL,
log hoặc frontend. Fetch HTTPS, `redirect: 'error'`, `cache: 'no-store'`, timeout 5–8 giây.
Response riêng tư từ Portal tới phụ huynh cũng không được cache công khai.

OJ chạy `grants`, bật `CSAT_PORTAL_CONNECTIONS_ENABLED` và
`CSAT_PORTAL_ACCOUNTS_ENABLED`; hai cờ `CSAT_PORTAL_V2_ENABLED` và
`CSAT_PORTAL_API_ENABLED` cũ giữ False. URL có `v2` không có nghĩa cần bật cờ V2 cũ.
Allowlist tổ chức/profile kiểu scopes không áp dụng trong grants.

## Đổi mã và lưu mapping

```http
POST /api/csat/v2/connections/exchange/
Content-Type: application/json
X-CSAT-OJ-Instance: <instance UUID>
X-CSAT-Portal-Key: <manage key>

{"code":"<mã OJ 43 ký tự>","request_id":"<UUID v4 tạo cho thao tác này>"}
```

Portal tạo pending operation và lưu `request_id` trước khi gửi; retry dùng cùng
UUID và cùng mã. Body tối đa 2 KiB. Không lưu mã bản rõ trong DB/log.
Thành công: `data.account = {profile_id, username, url}` và
`data.grant = {id, revision, status: 'active'}`; envelope có `instance_id`, `as_of`, `api_version`.

Mapping Portal cần lưu: student ID nội bộ, instance ID, profile ID, grant ID,
grant revision, trạng thái mapping và request ID dùng đối soát. Username chỉ là
nhãn hiển thị, có thể đổi; không dùng username làm khóa định danh.
Đảm bảo unique hai chiều: một hồ sơ học sinh không trỏ nhiều tài khoản OJ cùng nguồn,
một tài khoản OJ không bị gắn vào hai hồ sơ học sinh. Nhiều phụ huynh cùng con dùng
chung mapping học sinh; quyền từng phụ huynh là lớp riêng ở Portal.

Nếu timeout/500 hoặc OJ thành công nhưng Portal ghi DB thất bại, dùng manage key:
`GET connections/exchanges/<request_id>/` để hoàn tất cùng thao tác (receipt 24 giờ).
404 receipt không chứng minh thao tác chưa thành công. Không tạo UUID mới để thử
mù, không tự đoán profile ID. `GET connections/accounts/<profile_id>/` dùng đối soát
grant; không tự lấy revision mới để mở lại mapping cũ.

## Đọc và trình bày dữ liệu

Mọi request đọc một tài khoản gửi read key, instance ID và
`X-CSAT-Grant-Revision: <revision đã lưu khi liên kết>`.

| Nhu cầu Portal | Endpoint / dữ liệu |
|---|---|
| Tên tài khoản, tổng quan | GET `accounts/<id>/`: `account`, `learning`, `site`, `counts`, `links` |
| Tổ chức của học sinh | GET `accounts/<id>/organizations/` |
| Lịch sử contest | GET `accounts/<id>/contests/?mode=all&limit=20` |
| Kết quả contest cụ thể | GET `accounts/<id>/contests/<key>/` — vẫn là danh sách lượt tham gia |
| Hạng lớp + toàn contest, số bài buổi | POST `accounts/<id>/class-results/` — chỉ đọc dữ liệu |
| Tra cứu username đã được cấp quyền | GET `accounts/resolve/?username=...` — không thay thế exchange |

Với `class-results`, gửi [body mẫu](examples/portal-account-class-request.json):
contest IDs của buổi, roster OJ của lớp, `roster_complete` và `roster_grants` chứa
revision đã xác nhận của từng học sinh. Tối đa 20 contest/200 học sinh, body 16 KiB.
Phải có học sinh được hỏi trong roster; backend Portal xây roster từ DB sau kiểm quyền.
Organization membership không tự thay thế roster lịch sử của buổi học.
Chỉ có lịch sử các contest tài khoản đã đăng ký/tham gia trong API accounts;
không có endpoint grants liệt kê toàn bộ contest của organization để chọn trước.
Portal có thể lưu ID/key contest do admin cung cấp; không gọi resolver/list cũ để bù.

- `attempted_count`: số bài đã thử; `solved_count`: số bài AC; `submission_count`: số lượt nộp.
- `learning.practice`: luyện ngoài contest; `learning.learning_total`: tổng gồm contest được công bố.
- `class-results.totals`: bài buổi, khử trùng giữa các contest; không cộng tổng điểm/hạng khác thang điểm.
- `metrics.class_rank/class_participants`: hạng trong lớp; `contest_rank/contest_participants`: toàn contest.
  Mẫu số hạng lớp đếm lượt LIVE trong roster không bị loại, không phải sĩ số toàn lớp.
- `site.rating` là rating, không phải hạng. `site.problem_count` theo hồ sơ OJ, không cộng thêm vào learning.
- `null` không phải 0. `withheld`, `frozen`, `limited`, `not_participated` phải có nhãn thích hợp.
  Không suy ra học sinh không học khi dữ liệu bị ẩn/freeze/không còn quyền.
- Dữ liệu riêng tư được xuất theo quyền học sinh, có thể ngoài tổ chức CSAT;
  API không vượt quy tắc ẩn/freeze của bảng điểm DMOJ.
- Thi ảo có số liệu riêng, không gán hạng LIVE. Rejudge có thể đổi kết quả.

Phân trang `limit` 1–100, mặc định 20; truyền nguyên `next_cursor` tới khi null.
Giữ bộ lọc cũ khi sang trang; cursor hết hạn sau 24 giờ. `from/until` là ISO8601
có múi giờ, khoảng `[from, until)`; thời gian nộp cho bài, thời gian bắt đầu cho contest.

## Quyền, lỗi và cập nhật

Kiểm quyền phụ huynh đúng con ở backend trước/sau fetch. Phụ huynh không được tự
chọn profile ID/roster/revision để chuyển thẳng tới OJ.

- 401: sai khóa dịch vụ. 409 source mismatch: sai nguồn OJ; dừng và sửa cấu hình.
- 404 account unavailable / 409 revision conflict: chặn mapping, xoá số liệu đang hiển thị;
  admin phải xác nhận lại, không tự nâng revision hoặc fallback API cũ.
- 404 contest unavailable: contest không khả dụng cho request; không tự kết luận grant đã bị thu hồi.
- 429: chờ `Retry-After`; 5xx/mất mạng: hiển thị lỗi cập nhật, không đổi số liệu thành 0.
- Roster thiếu/quyền peer không còn hợp lệ: `roster_complete=false`, hạng lớp null;
  giữ hạng toàn contest nếu response cho phép. Xem bảng lỗi chi tiết trong contract.

Read key mặc định chung 120 request/phút cho cả Portal; manage key 30/phút cho
connections. Không có webhook/WebSocket ở API này. Portal cập nhật bằng polling
có kiểm soát: dừng tab ẩn, backoff, gộp request cùng học sinh/revision sau kiểm quyền.
Chọn nhịp sau pilot; không mặc định mỗi phụ huynh gọi toàn bộ lịch sử mỗi 5 giây.
Thu hồi một phụ huynh chỉ sửa quyền Portal, không huỷ grant OJ của cả học sinh.
Thu hồi OJ qua UI admin; hiện không có endpoint API revoke dành cho Portal.

## Nghiệm thu hai phía

1. Người vận hành OJ xác nhận commit đang chạy, hai cờ mới bật, preflight đạt,
   Cloudflare/nginx không cache `/api/csat/*` và `/csat/portal-connections/*`.
2. Kết nối một học sinh, đọc summary/tổ chức/contest; đổi username vẫn giữ mapping ID.
3. Giả lập timeout sau exchange: cùng UUID/receipt phục hồi, không tạo liên kết trùng.
4. Một lớp, hai contest, có người ngoài lớp: đối chiếu hạng lớp/toàn contest và bài khử trùng.
5. Kiểm phụ huynh A không đọc con của B; thử peer bị thu hồi, freeze, thi ảo, rejudge.
6. Thu hồi/cấp lại OJ: revision cũ bị chặn; kiểm 429, lỗi mạng, cache và tải nhiều phụ huynh.

Docs mô tả khả năng OJ đã triển khai; quyền phụ huynh và nghiệm thu Portal chưa được
thực hiện bởi đợt này. Không coi CI OJ hoặc một response 200 là hoàn tất tích hợp.
