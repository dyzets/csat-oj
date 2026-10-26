# Cấp quyền kết nối tài khoản OJ với Portal

**26/10/2026:** đã chốt hai bước độc lập: admin nối hồ sơ ↔ OJ bằng mã OJ;
phụ huynh nhận quyền xem hồ sơ bằng mã mời riêng của Portal. Không sửa Portal.
[Rà soát và kế hoạch hoàn thiện hiện hành](PORTAL_CONNECTION_REVIEW.md) thay thế
thứ tự công việc cũ bên dưới. Các lỗi bảo mật/roster đã sửa local ngày 26/10;
trạng thái kiểm thử/phát hành theo tài liệu rà soát, chưa bật production.
Các mục “dự kiến” bên dưới là thiết kế ban đầu, không xác nhận đã nghiệm thu.

25/10/2026 — kế hoạch đã duyệt. **Phía OJ đã triển khai local** app riêng, migration,
nút admin, cấp/thu hồi, exchange/receipt và kiểm revision. Hợp đồng thực tế và
hướng dẫn bàn giao: [PORTAL_CONNECTION_API.md](PORTAL_CONNECTION_API.md).
Theo quyết định tiếp theo, **chỉ hoàn thiện OJ; Portal và xác minh phụ huynh làm
đợt riêng**. Các mục dự kiến bên dưới giữ làm thiết kế/đầu việc, không phải trạng
thái production. Không dùng gói `0a073a16` để bật luồng mới.

## Quyết định và trách nhiệm

- Admin OJ xác nhận tài khoản và cấp quyền xuất dữ liệu cho CSAT Portal. Không mở
  toàn bộ học sinh, không dùng email để xác thực phụ huynh hoặc làm khóa liên kết.
- Portal sở hữu hồ sơ học sinh, quan hệ phụ huynh, lớp, buổi và roster lịch sử.
  OJ không lưu danh sách phụ huynh hoặc tự cấp quyền xem con tại Portal.
- Khóa liên kết là `(instance_id, profile_id)`. Username dùng đối chiếu; đổi tên
  không mất liên kết. Tài khoản bị xóa/tạo lại phải kết nối mới.
- Giữ phạm vi học tập đã chốt: mọi dữ liệu tài khoản được phép xem, gồm riêng tư;
  vẫn tuân thủ bảng điểm ẩn/frozen. Không xuất email, mật khẩu hoặc mã nguồn bài nộp.
- Một tài khoản OJ chỉ gắn một hồ sơ học sinh đang hiệu lực tại Portal và ngược lại
  trong cùng nguồn OJ; nhiều phụ huynh có thể được Portal cấp quyền cho cùng học sinh.
- Liên kết lớp–organization và buổi–contest vẫn do Portal quản lý, không tự thêm
  membership OJ. Hạng lớp cần roster đầy đủ các tài khoản đã được cấp quyền.

## Luồng admin

1. Trên hồ sơ OJ, admin chọn **Kết nối với CSAT Portal**, kiểm username và phạm vi
   dữ liệu, xác nhận. Quyền backend: tài khoản active, staff và permission CSAT
   riêng `manage_portal_connections` (superuser có quyền theo Django).
2. OJ tạo mã ngẫu nhiên dùng một lần, hiệu lực 10 phút, gắn với tài khoản và
   phiên cấp quyền. Hiển thị một lần để sao chép; nút mở trang quản lý cố định
   `https://portal.csatoj.vn/admin/oj`. Không chuyển mã qua URL/query.
3. Admin đăng nhập Portal, chọn hồ sơ học sinh, nhập mã và xác nhận. Portal lưu
   thao tác pending cùng request UUID; backend đổi mã lấy danh tính OJ.
4. OJ tiêu thụ mã và kích hoạt quyền trong cùng transaction. Portal lưu liên kết
   sau kiểm danh tính, instance và ràng buộc duy nhất; chỉ khi lưu thành công mới
   đánh dấu liên kết active và cho phụ huynh đã có quyền xem báo cáo.
5. OJ chỉ hiển thị **Chưa cấp quyền / Chờ kết nối / Đã cấp quyền cho Portal /
   Đã thu hồi**. Không ghi “đã liên kết phụ huynh”: việc đó thuộc Portal.

Mã không phải API key. Chỉ backend Portal giữ khóa dịch vụ. Không đặt mã/khóa
vào log, analytics, URL hoặc localStorage. Nếu cần lưu mã chờ xử lý trên Portal,
chỉ lưu mã hóa ở server và xóa sau xử lý/hết hạn; receipt retry không cần mã gốc.

## Thiết kế OJ dự kiến

App riêng `csat_portal_access/` chứa model, migration, service, admin UI, endpoint
và tests. Không thêm field vào Profile hoặc sửa model học tập DMOJ.

| Thành phần | Dữ liệu/chức năng |
|---|---|
| AccountGrant | Profile duy nhất, trạng thái, revision, thời điểm/người cấp và thu hồi |
| ConnectionCode | Digest của mã (không lưu bản rõ), grant/revision, hạn dùng, thời điểm tiêu thụ |
| ExchangeReceipt | Request UUID duy nhất theo client, fingerprint yêu cầu, danh tính/grant/revision đã đổi; retry trong 24 giờ |
| GrantEvent | Audit tối thiểu hành động, actor, profile, revision, thời gian; không chứa mã hoặc dữ liệu phụ huynh |

- Mã dùng ít nhất 256 bit ngẫu nhiên; phát lại mã làm mã chưa dùng trước đó hết hiệu
  lực. Không gia hạn quyền chỉ vì tải trang hoặc GET. Các thao tác admin dùng POST,
  session và CSRF; kiểm quyền ở server, không chỉ ẩn nút.
- Kích hoạt/thu hồi/phát lại dùng khóa hàng và transaction trên MySQL. Thu hồi tăng
  revision, vô hiệu mã chưa dùng và chặn receipt cũ kích hoạt lại. Retry không cấp
  quyền mới; yêu cầu cấp lại phải được admin xác nhận rõ.
- API accounts kiểm active grant + user active ở mỗi request; dùng EXISTS/JOIN có
  index, không truy vấn thêm theo từng đối thủ. Kiểm lại revision trước trả dữ liệu
  khi request đang chạy gặp thu hồi. Không thể thu hồi response đã gửi trước đó.
- Trong mode grants, các route `accounts/<profile_id>/...` yêu cầu header
  `X-CSAT-Grant-Revision` khớp mapping Portal đã xác nhận; sai revision trả 409,
  Portal dừng hiển thị và yêu cầu đối soát, không tự lấy revision mới để thử lại.
  Nhờ đó mapping cũ không đọc lại được sau khi OJ thu hồi rồi cấp lại. Resolver
  username chỉ phục vụ quản lý, không đủ để tự kích hoạt mapping tại Portal.
- Chế độ mới dự kiến `CSAT_PORTAL_ACCOUNT_ACCESS_MODE='grants'`: **không OR với
  allowlist tài khoản/tổ chức**. Chế độ `scopes` giữ tương thích bản cũ; không tự
  chuyển scope cũ thành grant. Cấu hình mode sai phải chặn, không fallback.
- Preflight hỗ trợ mode grants, kiểm migration, khóa, cache và cấu hình kết nối.
  Chưa có grant được báo rõ là chưa có tài khoản xuất được, không tự mở phạm vi.

Điểm nối cần sửa và phải review riêng: đăng ký app trong `dmoj/settings.py`, mount
URL CSAT, include nút trong template hồ sơ. Thay scope tại
`judge/csat_portal/accounts.py` và lệnh `check_portal_accounts`. Đây là thay đổi
cần thiết đã dự kiến; không đụng thuật toán chấm, contest, scoreboard hoặc API sync.

## Hợp đồng mới để Portal triển khai

**Chưa có trong bản đang chạy.** Prefix `/api/csat/v2/connections/`; giữ envelope
v2 và `X-CSAT-OJ-Instance`. Cờ dự kiến `CSAT_PORTAL_CONNECTIONS_ENABLED=False`.
Các route trao đổi mã dùng `X-CSAT-Portal-Key` với **manage key** khác read key;
không cần bật các route mutation v2 cũ. Các route accounts vẫn chỉ dùng read key.

| Endpoint dự kiến | Body / kết quả |
|---|---|
| POST `exchange/` | `{code, request_id}` → `{account: {profile_id, username, url}, grant: {id, revision, status}}` |
| GET `exchanges/<request_id>/` | Tra cứu receipt bằng manage key khi timeout; cùng kết quả, kiểm grant còn hiệu lực |
| GET `accounts/<profile_id>/` | Trạng thái grant hiện tại và revision để Portal đối soát; không trả dữ liệu phụ huynh |

Exchange không nhận parent ID/email hoặc tự tạo mapping hồ sơ. `request_id` là UUID
do Portal lưu trước khi gọi. Cùng UUID/cùng mã trả cùng kết quả trong hạn receipt;
cùng UUID/khác mã trả 409. Một mã chỉ được đổi bởi một thao tác; hai request khác
nhau cạnh tranh thì chỉ một thành công. Receipt hết hạn không cho phép tái sử dụng mã.

Lỗi dự kiến: 401 sai khóa; 404 receipt/tài khoản không có; 409 sai instance,
request conflict hoặc grant đã bị thu hồi; 422 mã không hợp lệ/hết hạn/đã dùng
(thông báo chung, không suy ra tài khoản); 429 kèm Retry-After; 503 chưa cấu hình.
Body `{error: machine_code}`; chốt enum và fixture cùng implementation trước khi
Portal tích hợp. Limit riêng cho exchange, giới hạn body; mọi response private,
no-store. Không CORS, không redirect; Cloudflare/nginx bypass `/api/csat/*`.

## Công việc bên Portal

1. Mở rộng màn quản lý `/admin/oj` và adapter `lib/csat-oj-server.ts`, tái sử dụng
   cơ chế xác thực admin hiện có. Gia sư có thể chọn contest theo quyền lớp; không
   mặc nhiên được cấp/đổi liên kết tài khoản.
2. Lưu mapping học sinh với instance/profile và grant ID/revision đã nhận. Tạo
   constraint duy nhất; giữ pending/request UUID và audit. Không âm thầm ghi đè
   mapping của hồ sơ khác. Nếu đổi tài khoản, dừng xuất mapping cũ và đối soát các
   buổi liên quan, không tự gán lịch sử của tài khoản cũ cho tài khoản mới.
3. Timeout: tra receipt trước, không tạo UUID mới để thử lại. OJ đổi mã thành công
   nhưng Portal ghi DB lỗi: giữ pending, dùng receipt để hoàn tất idempotent.
   Nếu phát hiện mapping xung đột thì hiển thị cần đối soát; không bật cho phụ huynh.
   Receipt đã hết hạn mà chưa lưu được kết quả: admin tạo mã mới.
4. Chuyển đọc dữ liệu sang `accounts/` hiện có. Parent backend kiểm quyền đúng con
   trước và sau fetch; browser chỉ chọn hồ sơ Portal được phép, không truyền tùy ý
   profile ID/roster. Giữ hạng lớp và toàn contest, tách bài buổi và tổng luyện tập.
5. Grant bị thu hồi/user inactive hoặc mất quyền phụ huynh: ngừng gọi, xóa số liệu
   đang hiển thị; 404 không coi là lỗi mạng để tiếp tục đưa dữ liệu cũ. Lỗi mạng/429
   chỉ giữ dữ liệu có nhãn cũ nếu quan hệ phụ huynh còn hợp lệ. Không phục vụ cache
   lâu dài mà bỏ qua kiểm quyền. Thu hồi có hiệu lực từ lần kiểm tiếp theo; không
   hứa xóa dữ liệu đã được người xem tải về.
6. Khi cấp lại grant, không tự khôi phục mapping đã thu hồi: admin Portal xác nhận
   revision mới. Xóa một quan hệ phụ huynh tại Portal không thu hồi grant của học
   sinh vì có thể còn phụ huynh khác. OJ thu hồi grant thì chặn toàn bộ Portal.

Luồng cũ `PortalLink`/outbox vẫn giữ cho caller chưa chuyển; không gọi cả hai cơ chế
để liên kết cùng hồ sơ. Chuyển caller theo cờ và danh sách pilot; kiểm riêng các
endpoint cũ đang bật để tránh đường đọc còn sót sau thu hồi. Không tự xóa bảng cũ.

**Điều kiện mở dữ liệu riêng tư:** kiểm cơ chế chứng minh quyền phụ huynh thực tế
của Portal. Tài liệu Portal hiện ghi tra cứu bằng số điện thoại không OTP/Auth;
biết số điện thoại không đủ chứng minh quyền nhận dữ liệu riêng tư. Phải thống nhất
cơ chế truy cập đã được admin cấp và không thể đoán trước khi pilot dữ liệu thật;
không tự đổi toàn bộ đăng nhập Portal trong đợt này.

## Thứ tự triển khai và nghiệm thu

1. **OJ — migration và service:** app CSAT riêng, grant/code/receipt/audit; kiểm
   constraint, hết hạn, tranh chấp hai kết nối DB, thu hồi đồng thời exchange/read.
2. **OJ — API và UI:** nút admin, mã dùng một lần, thu hồi; mode grants, preflight;
   tests quyền user/staff/admin, CSRF, retry, rate limit và không lộ mã.
3. **Portal — adapter và mapping:** pending/receipt/uniqueness, parent authorization,
   status/thu hồi; tests liên kết nhầm học sinh, rename/delete, đổi tài khoản,
   rollback lỗi DB và không khôi phục mapping cũ sau cấp lại.
4. **Hồi quy/hiệu năng:** toàn bộ API hiện có, quyền bài/contest, frozen/hidden,
   hạng lớp thiếu grant, no-store; đo SQL với lịch sử lớn và nhiều phụ huynh cùng
   xem. Không poll tổng lịch sử mỗi 5 giây; giữ nhịp contest 10–15 giây khi tab hiện.
5. **Phát hành pilot:** CI hai repo, backup, migrate riêng app CSAT, triển khai với
   cờ tắt; cấp thử ba học sinh/một lớp/hai contest. So số bài/điểm/hai hạng; kiểm
   Cloudflare, quan hệ đúng con và thu hồi trước mở rộng. Cập nhật runner vì gói
   `0a073a16` chưa có migration mới. Chỉ restart dịch vụ web cần thiết.

Rollback: tắt connections và accounts, giữ bảng/audit để điều tra. Không quay về
mode scopes hoặc bật API cũ để vượt grant đã thu hồi; không tự đảo migration có dữ
liệu. Docs API/deploy/ranh giới phải cập nhật trạng thái thực tế khi code hoàn tất.

Đợt hiện tại có mã và migration OJ, đã áp trên database thử nghiệm local; chưa sửa
repo Portal, chưa migrate/bật production. Bước 3 và pilot bước 5 chờ đợt Portal.
Phát hành/runner gắn commit mới thực hiện sau nghiệm thu, không dùng gói cũ.
