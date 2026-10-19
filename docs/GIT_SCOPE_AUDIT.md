# Phạm vi thay đổi Git

Kiểm tra 19/10/2026, mốc đối chiếu trước khi tách commit là `c4138ee3`.
Đã tách commit theo nhóm; `16949816` đã có trên origin/master. Chưa xác nhận deploy.
Người dùng xác nhận giữ sửa tạo tổ chức và sắp Category, tách khỏi phần UI.

| Nhóm | File/phạm vi | Kết luận |
|---|---|---|
| UI/UX | `templates/`, `resources/`, asset Portal, scripts build/preview/UI tests | Menu, nền, hero, About, blog, contact, Road map; không đổi cách chấm bài |
| Hỗ trợ UI phía Django | route About/Road map trong `dmoj/urls.py`, `judge/template_context.py`, `judge/utils/public_navigation.py` | Có sửa Python để phục vụ giao diện; không thể gọi là chỉ CSS |
| Tạo tổ chức | `judge/views/organization.py`, `judge/utils/organization.py`, `test_organization.py` | Gán creator admin/member, tạo group nếu thiếu, sửa tên quyền; CI unit đạt, chưa nghiệm thu production |
| Sắp bài | `judge/views/problem.py`, `test_problem.py` | Category → points → ID; có đổi truy vấn, không đổi điểm bài |
| Ngày tháng | docs, `test_contest_dates.py` | Không có patch logic ngày trong working tree; người dùng báo đã sửa, chưa kiểm độc lập production |
| API Portal mới | `judge/csat_portal/`, settings/route, command kiểm cấu hình và tests | Phần tích hợp backend mới theo yêu cầu 19/10; chỉ đọc, bật bằng cấu hình riêng; không gộp vào UI |

**Không thể xác nhận toàn bộ lịch sử chỉ sửa UI.** Các commit có trước đợt này gồm
`300ec3a7` (models/migrations hồ sơ, mentors, awards), `f6107fa5` (thư viện đề thi,
models/tasks/signals), `7aac373c` và `c4138ee3` (import Polygon). Đây là bằng chứng
trong lịch sử Git, không suy đoán ai đã thực hiện hoặc tự hoàn tác.

Đợt sửa CI tiếp theo chỉ sắp import, sửa dấu nháy và dấu phẩy trong models/migrations/
view exams; giữ nguyên giá trị chuỗi, operations migration và truy vấn. Menu chỉ sửa
template/CSS/JS và fixture. API dùng điểm VNOJ đã lưu; không sửa schema, hàm chấm,
công thức rating hoặc kết quả thi.

Khi tạo commit: tách UI, tổ chức, sắp xếp và API. `dmoj/urls.py` có cả route UI/API,
cần stage theo hunk. Không reset file/nhánh để tách thay đổi. Kiểm diff không thay
cho test nghiệp vụ; CI unit của `16949816` đã đạt, vẫn cần nghiệm thu trên môi trường triển khai.
