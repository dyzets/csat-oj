# Trạng thái từ commit cuối

25/10/2026. Mốc đối chiếu: `6ac93692` (22/10/2026, 10:55 +07), “Refine CSATOJ home layout and add browser checks to CI”. Các nhóm dưới đang ở working tree, chưa commit/phát hành.

| Nhóm | Đã làm | Còn lại |
|---|---|---|
| Giao diện | Trang chủ rộng tối đa 1549px (+10%), hero art ảnh `2.PNG` thay tiêu đề lớn, bỏ dòng tạo tài khoản; Learning System cao riêng theo nội dung/wordmark/mạch; About/phụ huynh/orb; bỏ mô tả dưới “Mỗi người có một điểm khởi đầu”; Khóa học dạng lưới theo ảnh, About giữ carousel/nút lớn | Người dùng duyệt local |
| Chào mừng/liên hệ | Gỡ toàn bộ chat Hỗ trợ; module popup riêng, tối đa 3 phiên đăng nhập/tài khoản mới. Liên hệ toàn site, tên gợi ý ở bài tập; 4 kênh có màu riêng | 4 test SQLite đạt, 1 test đồng thời cần MySQL; đăng ký thường/admin/social và cấu hình thực tế chưa nghiệm thu. Xem [WELCOME.md](WELCOME.md) |
| Portal V2 | Mapping học sinh/lớp/buổi, API, migration `judge/0247_portal_links.py`, tests/docs | Nghiệm thu liên kết và số liệu thật; cấu hình production chưa bật |
| Theme | Lưu lựa chọn trước chuyển trang, thứ tự ghi, đồng bộ nhiều tab | Nghiệm thu cấu hình/cache thực tế |
| SEO | Canonical CSAT, metadata, logo/icon, robots và sitemap phụ, link nguồn DMOJ | Nginx robots 403, override canonical VPS, Search Console chưa xác minh. Xem [SEO.md](SEO.md) |
| CI/phát hành | Bổ sung kiểm chào mừng/SEO/theme/carousel; checksum LF | CI/MySQL toàn bộ, đóng gói đầy đủ; không dùng overlay Portal cũ |

Toàn đợt không chỉ UI: có backend chào mừng/Portal và sửa đồng bộ theme. Đối chiếu mốc trên không có diff tại `judge/models/problem.py`, `judge/views/problem.py`, `judge/views/contests.py`, `judge/views/ticket.py`, `judge/sitemap.py`. Không thay máy chấm/chấm điểm. Đã yêu cầu commit/push và chuẩn bị gói; chưa chạy production.

Kiểm tra local: build sáng/tối, lint Python, migration check và diff check đạt. Public UI/menu tài khoản đạt; liên hệ toàn site và popup kiểm 375/768/1440px × 2 theme, thêm Road map dọc/ngang tránh thanh công cụ. Bộ Road map, SEO và các kiểm theme/carousel trước đó đạt. Chào mừng: 4 đạt, 1 bỏ qua như nêu trên. Đây không phải nghiệm thu dữ liệu production.
