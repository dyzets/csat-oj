# CSATOJ — quyết định và trạng thái

Cập nhật 19/10/2026. Tài liệu mô tả mã nguồn local; chưa xác nhận production.
Quy ước triển khai: [COMPONENTS.md](COMPONENTS.md).

## Quyết định đã chốt

| Khu vực | Quy định |
|---|---|
| Vai trò | OJ: kho đề/bài tập, chấm bài, kỳ thi, blog. Portal: khóa học, tư vấn, liên lạc, phụ huynh; đang chuẩn bị API số liệu chỉ đọc, chưa đồng bộ tài khoản/đăng nhập |
| Nền | Theo Portal: nền kem, dots, hai hình tròn, watermark SVG C+SAT. Trang đề bài: trắng, không dots/hình tròn, giữ watermark; hỗ trợ dark mode |
| Menu | Logo CSATOJ + “Kho đề thi & bài tập”, icon đầy đủ, Giới thiệu riêng. Nút theme dạng viền; giữ bộ cờ ngôn ngữ. Không có nút/dropdown Hệ sinh thái |
| Hero Trang chủ | Neo-brutalism; “Lập trình thi đấu. Tư duy thuật toán.”; Archivo 900, CTA bài tập và Road map |
| Blog | Giữ nội dung, bộ lọc Newsfeed/Blogs, sự kiện, sidebar, phân trang và cấu hình quản trị. Tiêu đề + bộ chọn chung một header có lề thống nhất; mobile xuống dòng |
| Giới thiệu | Hero OJ và toàn bộ liên kết Hệ sinh thái CSAT hiện trực tiếp trong hero; bốn gia sư chung khu vực; giữ bố cục Portal, bỏ phần “Một buổi học…” |
| CTA Portal | Phụ huynh → `/parents`; liên lạc → `/login`; chia sẻ mục tiêu → `/lo-trinh#tu-van` trên `https://portal.csatoj.vn` |
| Liên hệ | Popup chỉ trên Trang chủ/Giới thiệu OJ. Không hiện ở bài tập hoặc Road map |
| Road map | `/roadmap/`: 43 chủ đề, 57 quan hệ, 5 chế độ; nguồn và checksum trong `resources/csat-roadmap/source.json` |
| Bài tập | Mặc định Category (`group__name`) → điểm tăng dần → ID; giữ lựa chọn sắp xếp của người dùng. Category chưa có thứ hạng độ khó riêng |
| Footer Giới thiệu | Liên hệ, VNOJ/DMOJ, repository, AGPL, HTTPS/Cloudflare; không khẳng định tính năng bảo mật chưa kiểm chứng |

## Nguồn và ranh giới

- Portal: `../CtyGiaDinhCSAT/docs/PUBLIC_WEBSITE_TRANSFER.md`; menu tham chiếu `components/marketing/PublicNavigation.tsx`.
- Nội dung/ảnh nhập: `resources/csat-public/source.json`; cập nhật bằng `node scripts/import-portal-about.cjs ../CtyGiaDinhCSAT`.
- Importer chỉ dùng React/TypeScript của Portal khi phát triển. OJ vẫn Django/Jinja/SCSS; không đưa runtime Next.js vào OJ.
- Logo/watermark dùng SVG Portal nguyên bản. Watermark là đường nét vector; Archivo là font chữ giao diện, không phải font trích từ SVG.
- Không sửa HTML nhập để tạo nguồn giá/khóa học độc lập; cập nhật từ Portal và kiểm lại CTA.

## Tình trạng hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Giao diện | Menu công khai/tài khoản/tổ chức dùng chung shell; bổ sung icon cài đặt/báo lỗi/thông báo, dropdown tài khoản và active tổ chức. `/admin/` vẫn là Django/WPAdmin riêng |
| Kiểm tra frontend | Build sáng/tối và kiểm thử bằng fixture Jinja; phạm vi gồm responsive, theme, bàn phím, liên kết, blog và Road map |
| Django/DB/auth | GitHub Actions của `16949816`: job unit Python 3.12/MySQL 8 đạt; chưa nghiệm thu dữ liệu/quyền production |
| Triển khai | `16949816` đã có trên origin/master; bản sửa tiếp xử lý 16 lỗi lint và đồng bộ menu. Push không tự chứng minh website đã deploy |
| Lỗi tổ chức | Bản sửa nằm trong `e9d402b0`; CI unit đạt; giữ cổng quyền `judge.add_organization`, cần kiểm tài khoản thật sau deploy |
| Lỗi ngày tháng | Người dùng xác nhận đã sửa; đóng điều tra, chưa kiểm độc lập production. Xem [DATE_DEBUG_BACKLOG.md](DATE_DEBUG_BACKLOG.md) |
| API Portal | 11 test HTTP/quyền local đạt, CI unit đạt; mapping/quyền phía Portal và số liệu thật chưa nghiệm thu, chưa bật production. Xem [PORTAL_API.md](PORTAL_API.md) |

Không coi build/ảnh preview là bằng chứng lỗi nghiệp vụ đã được sửa.
Thứ tự sửa, nghiệm thu và phát hành: [REPAIR_PLAN.md](REPAIR_PLAN.md).
Phạm vi UI/nghiệp vụ đã kiểm Git: [GIT_SCOPE_AUDIT.md](GIT_SCOPE_AUDIT.md).
