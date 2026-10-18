# Ngày tháng — điều tra lỗi trong tổ chức

Trạng thái 19/10/2026: người dùng xác nhận lỗi đã được sửa. Đóng điều tra chủ động;
chưa có revision/bản ghi đối chứng để kiểm độc lập production. Đợt điều tra này
không sửa logic hoặc dữ liệu. Phần dưới giữ làm tài liệu nếu lỗi tái diễn.
Người dùng đã làm rõ: đôi khi tạo **contest** mới báo bắt đầu sau khoảng 30 ngày;
lần thử contest bắt đầu ngày mai đang đúng. Chưa xác nhận ngày trong DB bị đổi.
Báo cáo trước muốn 14/10 phải chọn 14/9 vẫn cần bản ghi đối chứng. Không còn coi
“mọi bài tập lưu sai ngày” là kết luận đã xác nhận. Kế hoạch: [REPAIR_PLAN.md](REPAIR_PLAN.md).

## Ưu tiên: contest lỗi không thường xuyên

- Luồng thực: `Contest.time_before_start = start_time - _now` (giờ server) →
  `time-remaining-fragment.html` ghi `data-secs` → `common.js/count_down` trừ thời
  gian đã trôi qua trên máy khách. `_now` được cache trên từng instance Contest;
  chưa thấy bằng chứng nó bị giữ xuyên request trong luồng chi tiết đã đọc.
- Lần ngày mai đúng làm giảm khả năng lỗi cộng tháng cố định trên mọi lần tạo;
  không loại trừ lỗi phụ thuộc cách chọn lịch, thiết bị, dữ liệu hoặc worker.
- Kiểm tra độc lập 19/10: parser/formatter flatpickr trong repo giữ nguyên đủ 12
  tháng. Chưa kiểm giao diện chọn lịch, POST hoặc DB production.
- Mô phỏng hàm countdown thực: máy sai giờ cố định không làm lệch vì hai mốc
  `Date.now()` triệt tiêu; nếu đồng hồ lùi 30 ngày **sau khi mở trang**, bộ đếm
  1 ngày thành 31 ngày. Đây là cơ chế tái hiện được, chưa phải nguyên nhân xác nhận.

Khi lỗi xuất hiện, ghi lại trước khi reload: ngày bắt đầu tuyệt đối, countdown,
`data-secs`, thời điểm quan sát và URL/ID. Mở trang sửa mà không lưu:

| Dấu hiệu | Hướng điều tra/sửa |
|---|---|
| Ngày trong form sửa cũng sang tháng sau | Đối chiếu ngày vừa chọn/POST/cleaned_data/DB; kiểm chuyển tháng, ô ngày tháng liền kề, mobile picker và lần gửi lại sau lỗi form |
| Ngày đúng, raw `data-secs` đã khoảng 30 ngày | Kiểm giờ web worker, giá trị ORM, revision và cache HTML; so response liên tiếp, chưa quy lỗi cho Cloudflare |
| Ngày và `data-secs` đúng, chữ countdown sai | Kiểm JS thực phục vụ, thay đổi đồng hồ khi trang mở; nếu tái hiện thì sửa nguồn đo thời gian trôi qua và đồng bộ lại khi quay về tab |

Không yêu cầu tạo nhiều contest thử trên production; dùng staging với cùng thao
tác/thiết bị. Việc `relative_time` lệch timezone là đường khác với countdown này.

## Bằng chứng đã có

- Problem create/clone gán `timezone.now()`; form bài tập không nhập ngày. Contest và
  blog dùng flatpickr ISO `Y-m-d H:i:S` và Django `%Y-%m-%d %H:%M:%S`.
- Kiểm tra thư viện Moment và flatpickr trong repository không tái hiện lệch tháng.
- `relative_time` có bất nhất múi giờ giữa HTML ban đầu, hồ sơ và trình duyệt:
  có thể lệch ngày gần nửa đêm, chưa giải thích lệch cố định một tháng.
- Source mặc định UTC / USE_TZ=True, default user timezone America/Toronto.
  Effective settings production chưa được đọc.
- GET công khai 18/10/2026 khoảng 01:02 +07: header thời gian và thời gian suy ra từ
  countdown contest gần giờ thực, không lệch một tháng. Không suy ra trạng thái DB
  hoặc mọi worker từ một response.
- Có test `judge/views/tests/test_contest_dates.py` form → DB → template → edit đủ
  12 tháng, en/vi và Asia/Ho_Chi_Minh; chưa chạy trong môi trường Django/MySQL.
- Lỗi riêng cần kiểm tra sau: BlogPostCreate ghi đè publish_on bằng now;
  CreateContest.post bỏ qua user trong get_form_kwargs. Chưa quy là nguyên nhân lỗi tháng.

## Các đường liên quan đã kiểm mã nguồn

| Điểm kiểm tra | Mã nguồn hiện tại | Hệ quả khi debug |
|---|---|---|
| Tạo bài tập tổ chức | `ProblemCreateOrganization.form_valid`, `judge/views/organization.py`: `problem.date = timezone.now()` | Không parse ngày người dùng; so đồng hồ worker với giá trị lưu |
| Form và sửa bài | `ProblemEditForm.Meta.fields`, `judge/forms.py` không có `date`; `ProblemEdit.post` không gán lại ngày | Tách tạo mới, sửa và công bố; `Problem.date` là ngày công bố, không phải mọi lần chỉnh sửa |
| Ngày ở mục bài mới | `templates/organization/home.html`: `problem.date\|date(...)`; `judge/jinja2/datetime.py` gọi `localtime` | Đường hiển thị này không dùng Moment/flatpickr; ưu tiên DB → timezone request → HTML |
| Múi giờ request | `judge/timezone.py`: hồ sơ nếu đăng nhập, nếu không dùng `DEFAULT_USER_TIME_ZONE` | Default source là Toronto, không chứng minh production cũng vậy; có thể lệch ngày gần nửa đêm, không giải thích lệch tròn tháng |
| Bài đăng tổ chức | `BlogPostCreateOrganization.form_valid` giữ `publish_on` từ form | Khác blog toàn site đang ghi đè bằng now; xác định loại “bài” trước khi sửa |
| Contest tổ chức | `CreateContest.post` tạo thẳng `ContestForm(request.POST)` | Bỏ cả `user` và `org_pk`; cần sửa riêng bằng luồng `get_form()`, kiểm quyền thời lượng và prefix tổ chức |

`relative_time` còn dùng giờ chưa localize ở HTML/title, trong khi JS định dạng
theo múi giờ trình duyệt. Đây là bất nhất riêng cần test; chưa phải bằng chứng cho
lỗi ở mục bài mới của tổ chức. Runtime Python đã kiểm tra chưa có Django/pytz/MySQLdb;
chưa chạy lại test DB. Không dùng preview giao diện để xác nhận lỗi lưu ngày.

## Lượt debug tiếp theo

1. Chọn một bản ghi có ngày mong đợi được xác nhận; ghi URL/ID, thao tác, tài khoản
   và timezone (không ghi cookie/token). Với Problem: thời điểm request/worker →
   `problem.date` trước save → DB → ORM ISO → trang tổ chức. Với Blog/Contest:
   thêm ô nhập → POST → cleaned_data. Đối chiếu HTML trước/sau JavaScript.
2. Kiểm tra revision triển khai, effective timezone, timezone hồ sơ, đồng hồ web worker
   và DB, static bundle/locale đang phục vụ. Không ghi secret hoặc cookie vào log.
3. Chạy regression trên môi trường CI tương đương (Python 3.12, MySQL 8); mở rộng
   endpoint/admin/browser tests cho Problem, Blog, Contest, ExamTag, create và edit.
4. Bao phủ 12 tháng, 9/10, 12/1, năm nhuận, 00:05/23:55, en/vi và timezone khác nhau.
5. Sửa tầng đầu tiên làm sai giá trị. Nếu DB đúng, không backfill. Nếu DB sai, lập
   đối chiếu theo ID trước/sau và xét cả bản ghi đã nhập lùi tháng để bù lỗi.

Không dịch dữ liệu hàng loạt ±1 tháng. Tiêu chí hoàn tất: ngày nhập, lưu, mở sửa lại
và hiển thị cùng bản ghi nhất quán theo timezone đã chọn.

## Giải pháp theo kết quả đối chiếu

- DB đúng, HTML sai: sửa timezone/định dạng ở tầng hiển thị; thống nhất HTML,
  tooltip và JS theo timezone hồ sơ. Đề xuất mặc định người dùng mới/khách là
  `Asia/Ho_Chi_Minh`, giữ lựa chọn của hồ sơ cũ; không đổi UTC trong DB để bù giờ.
- Trước save đã sai: với Problem kiểm đồng hồ web worker/NTP và revision thực chạy;
  với Blog/Contest kiểm parser, giá trị POST và context form. Không cộng tháng thủ công.
- Trước save đúng nhưng đọc DB sai: kiểm timezone kết nối, schema/trigger và đường
  ghi khác trên staging; lưu chứng cứ trước khi chọn migration.
- DB đúng, chỉ JS sai: kiểm ISO có offset, bundle/locale đang phục vụ và cache static;
  không áp dụng bản sửa JS cho đường template thuần nếu chưa có lỗi tương ứng.
- Chỉ backfill khi xác nhận DB sai: danh sách ID + giá trị cũ/mới + nguồn đối chiếu,
  dry-run, backup, cập nhật có điều kiện và rollback; loại trừ dữ liệu từng nhập bù tháng.

Nguyên tắc lưu UTC và dùng timezone hiện hành ở form/template theo
[Django 4.2 — Time zones](https://docs.djangoproject.com/en/4.2/topics/i18n/timezones/).
