# Lịch lượt nộp OJ → Portal

04/11/2026: bổ sung `data.activity` trong `GET /api/csat/v2/accounts/<profile_id>/`.
Không thêm endpoint, cờ, migration hoặc phiên bản API. Chưa deploy/nghiệm thu production.
Headers read key, instance, grant revision và kiểm quyền trước/sau đọc giữ nguyên.

Đối chiếu nguồn Portal `docs/CSATOJ_PARENT_DATA_CONTRACT.md` và `lib/oj-grants.ts`:

- Contract SHA256: `184e4486489c6df99437d3bcd617d45e9bf08c09e850f7543697c738a4ef559c`.
- Validator SHA256: `3ad79c92558ae6dbe6c273ea52c115a794278b582ed656ddd7df265db3581293`.

## Payload và ý nghĩa

[JSON mẫu phần bổ sung](examples/portal-account-activity.json) dùng dữ liệu giả.

| Trường | Quy tắc |
|---|---|
| `metric`, `timezone` | `submission_count`, `Asia/Ho_Chi_Minh` |
| `start_date`, `end_date` | Ngày Việt Nam, bao gồm hai đầu; tối đa 366 ngày |
| `days` | Tăng dần, đủ ngày; mỗi phần tử `{date, submission_count}` |
| `available_years` | Năm hiện tại và năm có lượt nộp được phép xuất, từ 2000 đến hiện tại; tăng dần, không trùng |
| `total_submissions` | Tổng count các ngày; null nếu lịch bị giới hạn/không cung cấp |
| `active_days` | Số ngày có count > 0; null nếu lịch bị giới hạn/không cung cấp |

Mỗi submission ID tính một lần; sai/đúng đều tính, rejudge không tăng lượt.
Không phải số bài AC. Ba chỉ số tổng quan cũ vẫn nằm ở `learning.learning_total`.
Phạm vi lịch dùng chính queryset quyền của learning_total: bài hiện được phép
xem và contest được phép công bố; không xuất bài đã xóa hoặc bị thu hồi quyền.

- `available`: đủ count; ngày không nộp là 0. Tài khoản mới không nộp có lịch 0.
- `limited`: có contest trong phạm vi bị withheld/frozen. **Toàn bộ ngày trong
  khoảng trả null, hai tổng null**, kể cả không có submission bí mật trong khoảng.
  Không đánh dấu từng ngày bí mật; years chỉ lấy hoạt động được phép công bố.
  Đây là lựa chọn bảo thủ: learning_total vẫn có tổng phần được phép như trước,
  nhưng lịch không thể hiện phần đó thành lịch đầy đủ.
- `unavailable`: `days=[]`, hai tổng null. Dùng khi bộ lọc không thể biểu diễn
  bằng lịch ngày trọn vẹn hoặc vượt giới hạn. Không đổi null thành 0.

## Khoảng ngày

- Không bộ lọc: riêng activity là 12 tháng đến hôm nay theo giờ Việt Nam;
  learning vẫn tích lũy. Ngày đầu là ngày sau cùng ngày năm trước (29/2 lùi về
  28/2 khi năm trước không nhuận), vì vậy 365/366 ngày.
- Chọn năm: dùng `from=2024-01-01T00:00:00+07:00` và
  `until=2025-01-01T00:00:00+07:00`. URL-encode dấu `+`. Năm hiện tại kết thúc
  hôm nay, không tạo ô tương lai. Portal chỉ nhận năm 2000 đến hiện tại.
- Bộ lọc cũ vẫn là timestamp `[from, until)` cho learning/contests. Nếu khoảng
  >366 ngày, bắt đầu trước 2000, hoàn toàn tương lai hoặc biên không phải 00:00
  Việt Nam: activity unavailable, metadata dùng cửa sổ 12 tháng mặc định hợp lệ;
  **không** thay đổi bộ lọc/thống kê cũ. Khoảng from >= until vẫn lỗi 422 như cũ.
- Chuyển năm chỉ cập nhật lịch phía Portal, không thay chỉ số tổng quan bằng
  summary đã lọc năm. Metadata OJ quyết định nhãn ngày; không cắt ngày UTC.

## Triển khai và kiểm chứng

Mã riêng `judge/csat_portal/activity.py`, gọi từ `accounts.py`. Không sửa heatmap
hồ sơ, model/submission/contest/chấm điểm DMOJ hoặc code Portal. SQL gom nhóm
ngày, không tải danh sách submission; thêm tối đa hai query (years + ngày),
dùng chung kết quả kiểm quyền contest với learning. Việt Nam UTC+07 từ 2000;
phép cộng offset SQL không phụ thuộc MySQL timezone tables.

Giữ `private, no-store`, quota read key và Retry-After hiện có. Portal tải khi
mở/làm mới/chọn năm; không cần polling hoặc bật API legacy.

Kiểm thử: nửa đêm Việt Nam, 29/2, nhiều lần nộp cùng bài/rejudge, lịch rỗng,
giới hạn khoảng ngày, private/frozen/withheld, metadata không lộ năm bí mật,
grant/revision/no-store và số query cố định. Payload Django được đối chiếu trực
tiếp bằng `ojSummary`/`ojActivity` của Portal (available, leap year, limited,
unavailable); không chỉnh file Portal.

Kết quả local 04/11: MySQL 8.0.46 **86/86 test đạt** (accounts, access,
connections); SQLite 81 đạt/5 concurrency test dành riêng MySQL bỏ qua. Flake8
đạt. Bốn payload Django qua validator thật của Portal đạt. CI hiện có tự thu
thập suite `judge`.

CI lần đầu (`b6f41946`) lỗi 5 test Markdown/tổ chức vì dependency Git Markdown
HEAD đổi sang `f9bd2e8c`, thiếu `latex2mathml`; không phải lỗi activity.
`requirements.txt` cố định fork VNOI tại `60ef5410777363d52ee8034e9481bd8cfd2e79bd`,
đúng commit dependency ở CI xanh `7ec5c16c`. Không sửa renderer DMOJ; runner
deploy giữ nguyên môi trường Python VPS, không chạy pip upgrade.

Sau deploy cần pilot cùng một học sinh và khoảng ngày: đối chiếu từng ngày,
tổng lượt, bài thử/AC và hạng; kiểm quyền phụ huynh trước/sau fetch ở Portal.
Kiểm thử local không thay nghiệm thu hai hệ thống production.
