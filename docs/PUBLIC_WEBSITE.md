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
| Giao diện | Đã triển khai local: menu, hero, About, nền, contact, Road map; lượt này chuyển Hệ sinh thái vào About và sửa header bảng tin |
| Kiểm tra frontend | Build sáng/tối và kiểm thử bằng fixture Jinja; phạm vi gồm responsive, theme, bàn phím, liên kết, blog và Road map |
| Django/DB/auth | Chưa chạy đầy đủ với MySQL và dữ liệu thật; fixture không xác nhận quyền truy cập, lưu session hoặc truy vấn production |
| Triển khai | Chưa push/deploy trong đợt giao diện này; cần CI và kiểm staging trước phát hành |
| Lỗi tổ chức | Có thay đổi/test local từ lượt trước; chưa xác nhận bằng DB; giữ cổng quyền `judge.add_organization` |
| Lỗi ngày tháng | Người dùng xác nhận đã sửa; đóng điều tra, chưa kiểm độc lập production. Xem [DATE_DEBUG_BACKLOG.md](DATE_DEBUG_BACKLOG.md) |
| API Portal | Đã chuẩn bị local, 11 test HTTP/quyền đạt; test DB và mapping/quyền phía Portal chưa nghiệm thu, chưa bật production. Xem [PORTAL_API.md](PORTAL_API.md) |

Không coi build/ảnh preview là bằng chứng lỗi nghiệp vụ đã được sửa.
Thứ tự sửa, nghiệm thu và phát hành: [REPAIR_PLAN.md](REPAIR_PLAN.md).
Phạm vi UI/nghiệp vụ đã kiểm Git: [GIT_SCOPE_AUDIT.md](GIT_SCOPE_AUDIT.md).
