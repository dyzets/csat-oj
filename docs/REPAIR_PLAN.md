# Kế hoạch sửa lỗi CSATOJ

Cập nhật 19/10/2026. Đây là kế hoạch; chưa xác nhận lỗi production đã được sửa.
Giữ các quyết định giao diện trong [PUBLIC_WEBSITE.md](PUBLIC_WEBSITE.md).

## Thứ tự thực hiện

| Ưu tiên | Vấn đề / hiện trạng | Công việc | Điều kiện hoàn tất |
|---|---|---|---|
| Đóng theo người dùng | Lỗi ngày contest đã được người dùng xác nhận sửa; chưa kiểm độc lập production | Giữ [DATE_DEBUG_BACKLOG.md](DATE_DEBUG_BACKLOG.md), không tiếp tục sửa ngày trong đợt này | Khi phát hành có thể chạy hồi quy; chỉ mở lại nếu tái diễn |
| P1 | Tạo tổ chức ngoài admin: bản sửa có trên Git, CI unit của `16949816` đạt | Kiểm staging/production với tài khoản có `judge.add_organization`, quota và group quản trị | Creator được gán admin/member, tạo và vào được tổ chức; tài khoản thiếu quyền vẫn bị chặn |
| P1 | Contest POST bỏ qua `user` và `org_pk` | Dùng `self.get_form()` thay khởi tạo trực tiếp; kiểm global/tổ chức và POST lỗi | Giữ quyền thời lượng, kiểm prefix tổ chức, báo lỗi không mất dữ liệu; ngày qua form/DB không đổi |
| P2 | Ngày blog toàn site bị ghi đè bằng now; HTML/JS dùng timezone khác nhau | Test lịch đăng trước khi giữ `publish_on` từ form; thống nhất timezone hiển thị; kiểm cả blog tổ chức | Ngày đã chọn không bị ghi đè, lịch đăng đúng; text/title trước và sau JS cùng ngày/giờ |
| P2 | Mặc định sắp Category đã có nhưng chưa chứng minh đúng độ khó | Đọc danh mục thật; nếu tên không mã hóa thứ hạng, đề xuất trường `difficulty_order` trên ProblemGroup và bảng ánh xạ có kiểm duyệt; giữ tùy chọn sort của người dùng | Thứ tự dễ → khó được xác nhận trên dữ liệu thật, cả toàn site/tổ chức, lọc và phân trang ổn định |
| P2 | Menu công khai/user/staff/admin/tổ chức đã kiểm bằng fixture; `/admin/` còn giao diện quản trị riêng | Nghiệm thu trên Django thật, giữ quyền/session; chỉ đổi admin panel khi có phạm vi riêng | Sáng/tối/mobile/bàn phím đạt, không tràn menu; quyền thao tác giữ nguyên |
| P1 | CI `16949816` chỉ lỗi lint; unit/styles đạt | Sửa 16 lỗi định dạng, chạy lint/UI/build rồi push; theo dõi CI mới và xác nhận revision/static trên server | CI mới đạt, deploy có bằng chứng; không coi push là đã deploy |
| P1 mới | API sang Portal phụ huynh | [PORTAL_API.md](PORTAL_API.md): API riêng chỉ đọc, scope tài khoản/contest, mapping và quyền phía Portal; chờ nơi cấu hình production | CI/DB test, số liệu đối chứng và quyền phụ huynh đạt trước bật hiển thị |

## Các bước của đợt sửa

1. **Chụp hiện trạng:** revision/static đang chạy, nơi cấu hình OJ/Portal, tài khoản
   thử tạo tổ chức và scope API đã xác nhận. Không in secrets. Lỗi ngày đã đóng theo người dùng.
2. **Dựng môi trường kiểm:** Python 3.12 + MySQL 8 theo `.github/workflows/build.yml`;
   cấu hình test riêng, không trỏ production. Không ghi đè local_settings đang sử dụng.
3. **Kiểm sửa tổ chức và API:** chạy endpoint tạo tổ chức với quyền/quota; kiểm
   thống kê, đồng hạng, freeze, rejudge và quyền chéo học sinh. Giữ sửa Category.
   Mock tác vụ ngoài, giữ DB thử thật. Luồng ngày chỉ còn là hồi quy, không tự sửa tiếp.
4. **Chạy hồi quy:** test ngày, tổ chức, sắp xếp; sau đó toàn bộ suite/flake8 và build
   theo CI. Với UI dùng các script trong [COMPONENTS.md](COMPONENTS.md), rồi kiểm staging.
5. **Dữ liệu cũ và phát hành:** nếu DB sai mới lập backfill có đối chiếu/backup/rollback;
   nếu chỉ hiển thị sai thì không đổi dữ liệu. Sau deploy kiểm lại cùng ID và tạo mới.

## Ma trận kiểm ngày tối thiểu

- 12 tháng, chuyển 9/10 và 12/1, 29/2 năm nhuận; 00:05 và 23:55 giờ Việt Nam.
- `vi`/`en`; hồ sơ Việt Nam/Toronto; trình duyệt khác timezone hồ sơ; khách chưa đăng nhập.
- Problem trong/ngoài tổ chức, blog, contest: tạo → đọc DB → hiển thị → sửa → đọc lại;
  quyền công khai/riêng tư giữ nguyên. Mở rộng admin/import khi bản ghi đối chứng đi qua đó.
- Kiểm cả raw HTML và JS, timezone/offset cụ thể; không chỉ so chuỗi ngày hoặc ảnh chụp.

## Điểm cần xác nhận trước khi chốt bản sửa

- Người dùng xác nhận lỗi ngày contest đã sửa; chỉ cần URL/ID đối chứng nếu tái diễn.
- Người dùng giữ cả sửa tạo tổ chức và sort Category, tách khỏi UI; API hướng đến
  production nhưng còn chờ nơi cấu hình. Xem [GIT_SCOPE_AUDIT.md](GIT_SCOPE_AUDIT.md).
- Đề xuất tạo tổ chức dành cho người có `judge.add_organization`; không tự mở cho mọi tài khoản.
- Default timezone Việt Nam và thứ hạng category là đề xuất kỹ thuật/sản phẩm, chưa phải quyết định đã chốt.
- Local chưa có MySQL đầy đủ; job unit trên GitHub của `16949816` đã đạt.
  Preview Jinja không có DB/auth; nghiệm thu nghiệp vụ production vẫn còn.
