# CSATOJ — quyết định và trạng thái

Cập nhật 25/10/2026. Đợt UI/chào mừng được yêu cầu chốt commit/push và chuẩn bị gói deploy; chưa chạy trên production.
Quy ước triển khai: [COMPONENTS.md](COMPONENTS.md).
SEO: [kiểm tra 16 mục và phạm vi sửa](SEO.md). Canonical production sai host, robots trả 403; bản sửa local chưa phát hành.

## Quyết định đã chốt

| Khu vực | Quy định |
|---|---|
| Vai trò | OJ: kho đề/bài tập, chấm bài, kỳ thi, blog. Portal: khóa học, tư vấn, liên lạc, phụ huynh; đang chuẩn bị API số liệu chỉ đọc, chưa đồng bộ tài khoản/đăng nhập |
| Nền | Theo Portal: nền kem, dots, hai hình tròn, watermark SVG C+SAT. Riêng khu vực bài tập và các trang con: bỏ cả hai orb, watermark 3% sáng / 5% tối, giữ dots nhẹ; hỗ trợ dark mode |
| Menu | Logo CSATOJ + “Kho đề thi & bài tập”, icon đầy đủ. Thành viên/Tổ chức và Giới thiệu dùng chung dropdown, bỏ mũi tên; bấm Giới thiệu → About, hover → Khóa học/Máy chấm. Mobile hiện mục con; bàn phím dùng ArrowDown/Space/Escape. Giãn mục 6–8px. Road map vàng đất; bỏ mục Hỗ trợ; giữ cờ ngôn ngữ; không có dropdown Hệ sinh thái |
| Hero Trang chủ | Chỉ giữ ảnh C+SAT từ `D:/CSAT/2.PNG` (WebP cắt sát chữ, 1200×624, ~20 KB) có viền, bỏ tag ACCEPTED. Hai mép ảnh thẳng với nút/các ô bên dưới, “think. code. solve.”/“C++” đè lên cạnh dưới ảnh; vùng crop nới 10%. Bỏ ô code/logic/math, nền và bóng hero art. Giữ H1/các nút hành động, bỏ dòng mời tạo tài khoản. Khung đầu tối đa 1549px (+10%), co theo màn hình |
| Blog | Bảng tin kéo dài bên phải; icon SVG nền dời xuống dưới, sát hai mép trống, dưới các ô trái và góc dưới trái bảng tin; không phủ hero. Các ô Ongoing contests, Top contributors, Comment stream, New problems xếp dọc bên trái; giữ Newsfeed/Blogs, phân trang và sự kiện/ticket theo quyền; mobile xếp hero → feed → sidebar |
| Giới thiệu | Tiêu đề OJ 2 dòng, mô tả ngắn, khoảng cách section gọn hơn; đủ link Hệ sinh thái trong hero và bốn gia sư chung khu vực; bỏ “Một buổi học…”. CTA cuối giữ “Mỗi người có một điểm khởi đầu”, bỏ hai câu mô tả theo yêu cầu |
| CTA Portal | Phụ huynh → `/parents`; liên lạc → `/login`; chia sẻ mục tiêu → `/lo-trinh#tu-van` trên `https://portal.csatoj.vn` |
| Liên hệ | Nút ở mọi trang dùng shell OJ, danh sách/đề bài ghi “Nhận gợi ý ngay!”. Tư vấn/Zalo/Facebook/Email chỉ đổi màu chữ, không tạo ô màu; in đậm thông tin liên lạc, có contact@csatoj.vn và csattutor@gmail.com. Bỏ tiêu đề lặp, TikTok, Trang liên lạc và Học liệu miễn phí |
| Road map | `/roadmap/`: 43 chủ đề, 57 quan hệ, 5 chế độ; nguồn và checksum trong `resources/csat-roadmap/source.json` |
| Bài tập | Mặc định Category (`group__name`) → điểm tăng dần → ID; giữ lựa chọn sắp xếp của người dùng. Category chưa có thứ hạng độ khó riêng |
| Footer Giới thiệu | Liên hệ, VNOJ/DMOJ, AGPL, HTTPS/Cloudflare. Theo quyết định chủ sở hữu, nút mã nguồn dẫn tới `https://github.com/DMOJ/online-judge`, ghi rõ là nền tảng DMOJ. Không khẳng định tính năng bảo mật chưa kiểm chứng |
| Khóa học | Dùng chung thẻ A/B/C/E/K theo Portal. `/khoa-hoc/`: lưới 3 cột A/B/C, hàng sau E/K/ô tìm điểm bắt đầu; 2 cột ≤1100px, 1 cột ≤700px. About giữ carousel, nút mũi tên lớn 52–64px. Mọi link đăng ký/chi tiết dẫn Portal |
| Phụ huynh | “Đồng hành cùng con”, “Một lộ trình · Cùng đồng hành”; sơ đồ buổi học/nhận xét/lộ trình/học phí; CTA trong ô trung tâm; orb gradient nhẹ, tĩnh phía sau |
| LEARNING SYSTEM | Animation mẫu 1 trên bố cục cũ, dùng chung About/Trang chủ. Ô chính căn giữa, wordmark cùng nét C+SAT; bỏ nền mờ, giữ orb. Hai dải nhị phân chạy ngược chiều, dừng ngoài màn hình/tab ẩn/giảm chuyển động. Mỗi ô cao theo nội dung, không kéo bằng nhau; hai ô trên căn về đầu nối mạch. Hover/focus nâng nhẹ và sáng mạch một lần |
| Chào mừng | Gỡ chat Hỗ trợ và phần liên quan. Tài khoản mới thấy popup liên hệ Admin tối đa 3 phiên đăng nhập, không lặp khi chuyển trang. Không gửi thêm vào chuông. Chi tiết [WELCOME.md](WELCOME.md) |

## Nguồn và ranh giới

- Portal: `../CtyGiaDinhCSAT/docs/PUBLIC_WEBSITE_TRANSFER.md`; menu tham chiếu `components/marketing/PublicNavigation.tsx`.
- Nội dung/ảnh nhập: `resources/csat-public/source.json`; cập nhật bằng `node scripts/import-portal-about.cjs ../CtyGiaDinhCSAT`.
- Khóa học: `node scripts/import-portal-courses.cjs ../CtyGiaDinhCSAT`; nguồn/checksum tại `resources/csat-public/courses/source.json`. Chỉ ghi snapshot và ảnh, không ghi đè template/SCSS OJ.
- Importer chỉ dùng React/TypeScript của Portal khi phát triển. OJ vẫn Django/Jinja/SCSS; không đưa runtime Next.js vào OJ.
- Logo/watermark dùng SVG Portal nguyên bản. Watermark là đường nét vector; Archivo là font chữ giao diện, không phải font trích từ SVG.
- Không sửa HTML nhập để tạo nguồn giá/khóa học độc lập; cập nhật từ Portal và kiểm lại CTA.

## Tình trạng hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Giao diện | Menu công khai/tài khoản/tổ chức dùng chung shell; bổ sung icon cài đặt/báo lỗi/thông báo, dropdown tài khoản và active tổ chức. `/admin/` vẫn là Django/WPAdmin riêng |
| Kiểm tra frontend | Build sáng/tối và lint đạt; fixture Jinja kiểm 5 kích thước, menu, blog, theme, khóa học và phụ huynh. Carousel đạt vòng lướt bàn phím hai chiều, cuộn ngang, không JS; nhập lại dữ liệu không đổi phần OJ tùy chỉnh |
| Django/DB/auth | MySQL CI của `ce6a13d9`: 265 test đạt, gồm chào mừng đồng thời và Portal V2. Local có 6 test thứ tự lưu theme; chưa nghiệm thu đầy đủ đăng ký/admin/social hoặc dữ liệu production |
| Triển khai | Log người dùng: `DEPLOY_OK 86e7e948`; đợt UI/chào mừng này chưa upload/migrate/restart. HEAD công khai `/about/` ngày 24/10 trả `cf-cache-status: DYNAMIC`, `Vary: Cookie, Accept-Language`; chưa kiểm origin hoặc endpoint chào mừng production, không kết luận Cloudflare gây lỗi theme |
| Lỗi tổ chức | Bản sửa nằm trong `e9d402b0`; CI unit đạt; giữ cổng quyền `judge.add_organization`, cần kiểm tài khoản thật sau deploy |
| Lỗi ngày tháng | Người dùng xác nhận đã sửa; đóng điều tra, chưa kiểm độc lập production. Xem [DATE_DEBUG_BACKLOG.md](DATE_DEBUG_BACKLOG.md) |
| API Portal | API tài khoản chỉ đọc đã review, Portal sở hữu liên kết; MySQL 8.0.46 local: 69 ca API và 44 ca hồi quy quyền bài/contest đạt. Không đổi model/chấm điểm DMOJ. Chưa chuyển adapter Portal hoặc bật production. Xem [PORTAL_ACCOUNT_API.md](PORTAL_ACCOUNT_API.md) |

Không coi build/ảnh preview là bằng chứng lỗi nghiệp vụ đã được sửa.
Thứ tự sửa, nghiệm thu và phát hành: [REPAIR_PLAN.md](REPAIR_PLAN.md).
Phạm vi UI/nghiệp vụ đã kiểm Git: [GIT_SCOPE_AUDIT.md](GIT_SCOPE_AUDIT.md).
