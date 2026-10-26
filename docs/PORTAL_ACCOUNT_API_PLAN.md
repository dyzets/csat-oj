# API tài khoản OJ cho Portal — kế hoạch

**Cập nhật 25/10/2026:** [cấp quyền từng tài khoản](PORTAL_CONNECTION_API.md) đã có
mã OJ local; Portal làm đợt riêng. OJ quản lý grant/mã kết nối, Portal quản lý quan
hệ hồ sơ/phụ huynh. Phần dưới ghi đợt API đọc đã hoàn thành tại `0a073a16`;
mode grants thay scope cấu hình cho accounts, mặc định scopes giữ tương thích.

25/10/2026. Các endpoint dưới đây đã có mã local, mặc định tắt; xem
[hợp đồng và cấu hình](PORTAL_ACCOUNT_API.md). Liên kết hồ sơ học sinh, lớp và
buổi học do Portal quản lý; OJ cung cấp dữ liệu học tập chỉ đọc.

## Hiện trạng và quyết định

- V1 có tổng luyện tập công khai ngoài contest và kết quả một contest đã kết thúc;
  chưa có danh sách tổ chức, lịch sử contest hoặc tổng lịch sử học tập.
- V2 có tra cứu username, kết quả trực tiếp, hạng lớp/toàn contest nhưng các route
  học sinh/buổi phụ thuộc `PortalLink` và snapshot roster lưu tại OJ.
- Bổ sung route `accounts` vào v2, không đổi hợp đồng v1/v2 đang có. Route mới
  dùng `Profile.id`, không phụ thuộc `PortalLink`, không ghi database khi truy xuất.
- Portal lưu `(instance_id, profile_id)` sau admin đối chiếu username. Đổi username
  vẫn giữ liên kết; xóa/tạo lại tài khoản hoặc thay nguồn OJ phải xác nhận lại.
- Chưa xóa bảng, audit hoặc adapter liên kết cũ. Chuyển caller Portal riêng sau khi
  nghiệm thu; không bắt đồng thời duy trì hai cơ chế liên kết.
- Đã chốt: toàn bộ dữ liệu học tập tài khoản học sinh được phép xem, gồm bài và
  contest riêng tư; không giới hạn nội dung chỉ trong tổ chức CSAT. Kiểm quyền
  xem nội dung/bảng điểm theo tài khoản được hỏi, không theo quyền admin Portal.

## Hợp đồng dự kiến

Prefix `/api/csat/v2/`; xác thực server-to-server bằng read key và instance UUID.
Giữ envelope `api_version`, `instance_id`, `as_of`, `data`.

| Method/path | Dữ liệu |
|---|---|
| GET `accounts/resolve/?username=...` | Đối chiếu chính xác username → profile ID, username, URL hồ sơ; không tìm theo email |
| GET `accounts/<profile_id>/` | Tài khoản, tổng học tập, điểm/rating/hạng hệ thống, số tổ chức và contest trong phạm vi; liên kết tới danh sách |
| GET `accounts/<profile_id>/organizations/` | Phân trang ID, slug, tên, URL tổ chức mà học sinh là thành viên và API được phép xuất |
| GET `accounts/<profile_id>/contests/` | Phân trang participation, contest, tổ chức, loại tham gia, thời gian, điểm, hạng và trạng thái bảng điểm |
| GET `accounts/<profile_id>/contests/<contest_key>/` | Chi tiết từng lượt tham gia, thống kê bài, hạng contest và rating sau contest nếu có |
| POST `accounts/<profile_id>/class-results/` | Tính hạng lớp/tổng bài buổi từ contest và roster do máy chủ Portal cung cấp; không lưu liên kết tại OJ |

Tổng quan không nhét toàn bộ lịch sử vào một response. Danh sách mặc định 20,
tối đa 100 bản ghi/trang; cursor ổn định theo khóa sắp xếp, có `next_cursor`.
Chi tiết phân biệt nhiều lượt virtual của cùng contest. Có lọc khoảng thời gian;
timestamp ISO 8601 có múi giờ, Portal hiển thị theo Asia/Ho_Chi_Minh.

### Ý nghĩa số liệu

- `submission_count`: số lần nộp; `attempted_count`: số bài khác nhau đã nộp;
  `solved_count`: số bài khác nhau có AC đã chấm đầy đủ, loại pretest.
- Tách `public_practice` (công khai ngoài contest), `practice` (mọi bài ngoài contest
  tài khoản được phép xem), `learning_total` (gồm contest) và `class/session` theo
  contest được chọn. Một bài xuất hiện nhiều contest chỉ tính một lần trong tổng
  bài; số lần nộp vẫn tính theo submission. Chỉ tính lượt nộp của tài khoản được hỏi.
- Mỗi nhóm có nhãn phạm vi và trạng thái đầy đủ/giới hạn. Không gọi public practice
  là toàn bộ lịch sử. Bài riêng tư được phép xem có trong tổng; nội dung không còn
  được phép xem bị loại khỏi cả danh sách lẫn trường đếm, không suy ra qua tổng cộng.
- Điểm hồ sơ OJ (`points`, `performance_points`, `problem_count`) giữ nguyên giá trị
  hệ thống và được đặt trong nhóm riêng; không nhập nhằng với thống kê scoped vừa tính.
- Hạng hệ thống theo performance points và hạng rating là hai trường riêng,
  đối chiếu cách hiển thị hiện hành. Tài khoản unlisted/chưa có rating trả null
  phù hợp, kèm lý do; không biến thành hạng 0.
- Contest trả score, rank, ranked participants, loại live/virtual/spectate,
  disqualified và rating lịch sử nếu có. Đăng ký trước nhưng chưa thi là trạng thái
  riêng; không mặc định mọi participation đều là đã thi.
- Không sửa hoặc gọi hàm tính lại điểm/rating. Đối chiếu thứ tự score/cumtime/
  tiebreaker, đồng hạng và tập người xếp hạng với bảng điểm OJ. LIVE mặc định;
  virtual/spectate không trộn vào hạng LIVE. Không cộng điểm hoặc trung bình hạng
  giữa các contest khác thang điểm.
- Scoreboard ẩn: `withheld`, trường bị hạn chế là null; frozen: dùng số liệu frozen,
  không để tổng số bài/lượt nộp làm lộ kết quả sau freeze. Rejudge được phản ánh ở
  lần đọc tiếp theo; `as_of` không phải xác nhận đã chấm lại xong.

### Hạng lớp và buổi học

Portal gửi roster lịch sử bằng profile ID cùng các contest đã gắn vào buổi, chỉ
từ backend sau kiểm quyền. OJ kiểm định dạng, giới hạn kích thước và phạm vi contest;
trả kết quả của tài khoản được hỏi, không trả danh tính hoặc điểm đối thủ.
Đề xuất tối đa 20 contest/200 học sinh mỗi request; đo tải trước khi chốt quota.

Hạng lớp dùng roster Portal cung cấp; hạng toàn contest dùng tập LIVE hợp lệ.
Không dùng thành viên tổ chức hiện tại để suy ra sĩ số lịch sử. Roster thiếu hoặc
tài khoản không hợp lệ phải báo không đầy đủ, không âm thầm loại rồi công bố hạng.
Portal chịu trách nhiệm roster đúng lớp/buổi; OJ không thể xác minh hồ sơ lớp Portal
nếu không lưu liên kết. POST này chỉ đọc, không tạo lớp, membership hoặc snapshot.

## Quyền và vận hành

- Portal kiểm phụ huynh–học sinh mỗi lần gọi; browser không nhận secret và không
  được tự chỉ định profile ID/roster để backend chuyển tiếp thiếu kiểm quyền.
- Tái sử dụng read key, instance, limiter và response lỗi v2. Tách kiểm cấu hình:
  route đọc mới không yêu cầu manage key; route quản lý cũ vẫn yêu cầu khóa riêng.
- Phạm vi tài khoản phải được cấp rõ ở OJ: allowlist profile hoặc thành viên tổ chức
  được cấp quyền; mặc định rỗng thì chặn. Đây là giới hạn tài khoản được truy xuất,
  không phải giới hạn tổ chức chứa dữ liệu học tập của tài khoản đó. Không mở toàn
  bộ tài khoản chỉ vì biết ID. Portal quản lý liên kết và quyền phụ huynh; không
  yêu cầu tạo `PortalLink` tại OJ cho từng hồ sơ.
- Đọc toàn bộ dữ liệu học tập được phép xem không cấp quyền sửa dữ liệu, mở bảng
  điểm ẩn, vượt freeze hoặc xuất bài giải chỉ vì tài khoản có quyền quản trị OJ.
- Không trả email, điện thoại, IP, thông tin đăng nhập, token, mã nguồn bài nộp,
  access code tổ chức hoặc dữ liệu cá nhân của đối thủ.
- `private, no-store`, HTTPS, Cloudflare/nginx bypass cache `/api/csat/*`.
  Portal gọi backend, không CORS/browser API hoặc dùng global sync key VNOJ.
- Portal gộp request khi nhiều phụ huynh cùng xem một học sinh; cập nhật 10–15 giây
  khi đang xem contest và tab hiện, giảm nhịp khi không thi. Timeout/429 hiển thị
  chưa cập nhật và thời điểm dữ liệu cũ, không ghi đè thành 0.

## Thực hiện và nghiệm thu

1. Phạm vi riêng tư đã chốt như trên; viết schema JSON và fixture mẫu để Portal
   tích hợp trước.
2. Thêm module đọc tài khoản trong `judge/csat_portal/`, routes và cấu hình scope.
   Tái sử dụng xác thực/thống kê phù hợp, không chép nguyên logic thiếu phạm vi.
   Dự kiến không cần migration mới, không đổi model/hàm chấm VNOJ/DMOJ.
3. Làm summary, tổ chức, lịch sử/chi tiết contest; sau đó endpoint roster chỉ đọc.
   Đo SQL trên tài khoản nhiều bài/contest; tránh mỗi dòng lại tải toàn bảng điểm.
4. Portal chuyển adapter sang profile ID; giữ liên kết, lớp, roster và quyền phụ
   huynh tại Portal. Không tự xóa dữ liệu hoặc bật API cũ để thay thế.
5. MySQL tests: sai khóa/instance/scope, private được phép/không được phép xem,
   thu hồi quyền xem nội dung, frozen/hidden, tie, virtual,
   đăng ký trước, disqualified, AC/pretest/rejudge, bài trùng, rename/delete,
   cursor, roster thiếu và truy cập chéo. Chạy lại test API cũ, contest và bài tập.
6. Pilot một lớp, ít nhất ba học sinh, hai contest có người ngoài lớp; so trực tiếp
   số bài, điểm, hai hạng và rating với OJ. Kiểm Portal đúng con và thu hồi quyền.
7. Sau nghiệm thu mới cấu hình read key/scope, kiểm cache và bật route mới ở VPS;
   không cần restart judge workers. Chưa upload/deploy trong bước lập kế hoạch.

Trạng thái hiện tại chỉ xác nhận từ mã repository; chưa kiểm cấu hình/API thực tế
trên production. Tài liệu này thay định hướng bắt buộc lưu mapping mới tại OJ trong
các tài liệu v2 cũ; các endpoint hiện có vẫn được giữ tương thích.

Tiến độ 25/10: endpoint, cấu hình, lệnh preflight và JSON mẫu đã có; 69 ca API
và 44 ca quyền bài/contest đạt trên MySQL 8.0.46 local. Review và sửa truy vấn
lịch sử/cache; xem [ranh giới mở rộng](CSAT_EXTENSION_BOUNDARY.md). Phát hành theo
[hướng dẫn VPS](PORTAL_ACCOUNT_DEPLOY.md); trạng thái commit/CI đi kèm gói phát hành.
Chưa chuyển adapter Portal, chưa nghiệm thu hai server hoặc bật production.
