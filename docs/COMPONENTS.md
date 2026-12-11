# Component và quy ước phát triển CSATOJ

Áp dụng cho phần CSAT trên nền VNOJ/DMOJ. Quyết định sản phẩm và trạng thái:
[PUBLIC_WEBSITE.md](PUBLIC_WEBSITE.md). Quy ước gốc: [contributing.md](../contributing.md).

## Component và nơi sửa

- Kết nối Portal (admin): `csat_portal_access/directory.py` và
  `templates/csat_portal_access/directory.html`; menu Thành viên có một include
  `menu-item.html`. Bảng riêng tìm/sắp xếp/phân trang, tạo mã một lần bấm, huỷ có
  xác nhận phía server; trang cấp mã riêng vẫn là dự phòng. Không dùng base.html
  cho trang chứa mã để tránh analytics. Quyền và API: [PORTAL_CONNECTION_API.md](PORTAL_CONNECTION_API.md).
  Không thay model/migration, leaderboard hay mã chấm DMOJ.

| Component | Nguồn sở hữu | Hợp đồng |
|---|---|---|
| Dropdown menu | `templates/base.html`, `resources/navbar.scss`, `resources/common.js` | Thành viên/Giới thiệu dùng chung panel, không mũi tên. Link chính điều hướng; desktop hover mở submenu, ArrowDown/Space mở bằng bàn phím, Escape đóng/trả focus. Mobile hiện sẵn mục con trong drawer. Giữ cây Thành viên từ DB; Giới thiệu → About, submenu Khóa học/Máy chấm. Khoảng cách mục 6–8px; Road map vàng đất |
| Bốn ô cộng đồng Trang chủ | `resources/blog.scss`, class `csat-home-widget` trong sidebar/top-contrib | Ongoing contests, Top contributors, Comment stream, New problems: bo 2px, viền 2px, bóng cứng 3px, header nhẹ. Chỉ đổi giao diện Trang chủ; giữ dữ liệu/liên kết. Cho phép tên dài xuống dòng, bảng không tràn |
| SEO CSAT | `templates/public/seo.html`, `csat_public/`, `resources/csat-brand/` | Bổ sung metadata/icon và sitemap phụ; giữ sitemap, schema và metadata động DMOJ. Phạm vi cấu hình/head và việc còn lại: [SEO.md](SEO.md) |
| Shell/menu | `templates/base.html`, `resources/navbar.scss`, `resources/common.js` | Đăng nhập/Đăng ký hoặc menu tài khoản luôn ở header; drawer gom điều hướng, theme và cờ ngôn ngữ; không có Hệ sinh thái; giữ menu tổ chức và quyền hiện có |
| Tài khoản/thông báo | `templates/base.html`, `resources/notification.{js,scss}` | Tài khoản dùng `details/summary`, Escape trả focus; logout POST/CSRF; thông báo giữ API cũ, panel sáng/tối và mobile |
| Admin panel | `templates/admin/`, Django/WPAdmin | Giao diện quản trị độc lập, chưa áp dụng menu công khai; link Admin trên menu OJ vẫn theo quyền staff/superuser |
| Icon | `templates/public/nav-icon.html` | SVG dùng chung, icon trang trí `aria-hidden`; nút chỉ có icon phải có tên truy cập |
| Background | `resources/base.scss`, `resources/icons/csat-watermark.svg` | Khu vực bài tập và các trang con dùng nền bỏ hai orb, watermark 3% sáng / 5% tối; ẩn trang trí khi in |
| Hero | `templates/public/oj-hero.html`, `templates/public/home-hero-art.html`, `resources/csat-home.scss` | Trang chủ: chỉ ảnh C+SAT WebP 1200×624 (~20 KB) có viền, bỏ tag Accepted; hai mép ảnh thẳng với nút và các ô bên dưới, “think. code. solve.”/“C++” đè lên cạnh dưới ảnh; vùng crop nới 10%. Bỏ các ô phụ, nền và bóng của hero art. H1 ẩn thị giác; nút hành động sạch, chỉ bóng/chuyển động khi hover chuột, giữ focus bàn phím/giảm chuyển động. About giữ hero riêng |
| Hệ sinh thái | `templates/public/ecosystem.html`, `resources/csat-home.scss` | Chỉ trong hero About; logo và đủ 5 link Portal, hiện trực tiếp, dùng được khi không có JS |
| Bảng tin | `templates/blog/{feed,sidebar,blog-list-tabs}.html`, `templates/public/feed-art.html`, `resources/blog.scss` | Feed dài bên phải; các ô contest/đóng góp/bình luận/bài mới xếp dọc bên trái ngay dưới hero text; icon SVG phía sau không nhận tương tác; giữ bài đăng, quyền, lọc, phân trang |
| About | `templates/public/about.html`, `portal-sections/`, `resources/csat-public/oj-public.css` | Phân biệt phần nhập tự động với phần OJ sở hữu; importer không ghi đè hero/team/footer/override |
| Contact | `templates/public/contact.html`, `resources/csat-public/contact.js` | Có ở mọi trang dùng shell OJ; danh sách/đề bài dùng “Nhận gợi ý ngay!”. Tư vấn/Zalo/Facebook/Email chỉ có màu chữ, không ô màu; số điện thoại/tên Facebook/email in đậm. Hai email: contact@csatoj.vn, csattutor@gmail.com. Escape trả focus |
| Road map | `templates/roadmap.html`, `resources/csat-roadmap/` | Giữ snapshot/data/runtime đồng bộ; quy trình riêng trong README cùng thư mục |
| Theme | `resources/csat-theme.js`, `judge/utils/theme.py` | Áp dụng trước khi vẽ trang, tách khách/tài khoản; đồng bộ nút, stylesheet, profile và các tab |
| Khóa học | `templates/public/course-carousel.html`, `resources/csat-courses.{js,scss}` | Thẻ/dữ liệu chung theo Portal. About: carousel không tự chạy, mũi tên 52–64px. `/khoa-hoc/`: lưới 3/2/1 cột, A/B/C rồi E/K/ô tư vấn; không clone/polling. Cả hai giữ poster phóng to, CTA sang Portal |
| Phụ huynh | `templates/public/parents.html`, `resources/csat-parents.scss` | “Đồng hành cùng con”, CTA trung tâm sang Portal `/parents` |
| Chào mừng | `csat_onboarding/`, `templates/public/welcome.html`, `resources/csat-welcome.*` | Popup tối đa 3 phiên đăng nhập/tài khoản mới; không chat/badge/polling. Xem [WELCOME.md](WELCOME.md) |
| API tài khoản Portal | `judge/csat_portal/accounts.py` | Chỉ đọc theo Profile ID, quyền xem của học sinh; Portal quản lý liên kết/roster. Tổng học tập, tổ chức, contest, hai hạng; cờ bật riêng, không migration mới. Xem [PORTAL_ACCOUNT_API.md](PORTAL_ACCOUNT_API.md) |
| Cấp quyền kết nối Portal | `csat_portal_access/`, `templates/csat_portal_access/`, `judge/csat_portal/errors.py` | Local đã kiểm thử, chưa production. Admin cấp/thu hồi, mã một lần, bảng riêng; kiểm revision tài khoản/roster, chặn reader cũ và bí mật trong báo cáo lỗi. Portal làm đợt riêng. [Bàn giao API](PORTAL_CONNECTION_API.md) |

LEARNING SYSTEM: dùng chung ở About và cuối Trang chủ, giữ nội dung/bố cục Portal trong `portal-sections/home-why.html`. `learning-system.{css,js}` quản lý nâng ô và xung mạch khi hover/focus, căn giữa ô chính, xuống dòng tự nhiên và bỏ lớp nền mờ (giữ orb của trang). Tiêu đề ô dùng Archivo heading 900, viết hoa, co từ 34px xuống 26px; chiều cao ô theo nội dung. Wordmark dùng lại nét vector C+SAT, không tải thêm font. Hai dải nhị phân chỉ chạy transform CSS khi ô hiện trên màn hình/tab đang mở; tắt khi giảm chuyển động, không dùng timer. Importer không ghi đè các phần tùy chỉnh này.

## Quy định khi sửa

1. Giữ Django/Jinja/SCSS và nội dung hiện có; không cài framework mới để sửa layout.
2. Token đi từ `vars-common.scss` (brand/spacing) → `vars-default.scss`, `vars-dark.scss` (theme) → alias component như `--feed-*`, `--ecosystem-*`. Không rải mã màu mới vào component.
3. CSS giới hạn theo component. Không sửa `.tabs`, `button` hoặc `nav` toàn cục để chữa một trang; không dùng vị trí tuyệt đối cho hàng tiêu đề/bộ chọn.
4. Giữ trạng thái default/hover/active/focus rõ ràng, vùng bấm tối thiểu 44px; kiểm sáng/tối và mobile. Liên kết vẫn hoạt động khi không có JS.
5. Giữ hành vi lọc, phân trang, blog, quyền, form ngôn ngữ/theme. Thay đổi dữ liệu/nghiệp vụ phải có test phù hợp; không sửa DB trong tác vụ trình bày.
6. Giữ `--navigation-clearance` và `fix_div` đồng bộ chiều cao header. Không ghi đè `body.className` làm mất class trang.
7. Không commit CSS build, `.review/`, `node_modules` hoặc secrets. Thay quyết định sản phẩm phải cập nhật đúng một dòng trạng thái, tránh lưu nhật ký dài.

## Kiểm chứng và phát hành

- Build: `npm ci`, `npm run build:styles` (tương đương `node scripts/build-styles.mjs`). Kiểm `git diff --check`.
- Preview: Jinja2 + MarkupSafe; `python -B scripts/preview-public.py --port 8767`. Nếu cài vào `.review/python`, đặt `PYTHONPATH` đến thư mục đó.
- UI: đặt `BASE_URL=http://127.0.0.1:8767`, `PLAYWRIGHT_MODULE` tới Playwright có sẵn; chạy `node scripts/test-public-ui.mjs`. Test dùng Edge và dữ liệu mẫu, gồm route `/problem/preview` chỉ có trong fixture.
- Menu: `node scripts/test-account-menu.mjs` dùng fixture khách/user/staff/admin, trang chung/tổ chức, 375/812/1440px và sáng/tối; kiểm nhánh hiển thị, không thay cho kiểm quyền Django.
- Theme/carousel: `node scripts/test-theme-courses.mjs`; API theme: `python scripts/test-theme-ordering.py`. Liên hệ/popup: `node scripts/test-contact-welcome.mjs`, `python scripts/test-welcome.py`; kiểm migration bằng `python scripts/test-welcome.py --check-migrations`.
- Road map: chạy `node scripts/test-roadmap.mjs` khi đụng shell/map. Xem ảnh trong `.review/ui` và thư mục ảnh Road map.
- Workflow chuẩn: `.github/workflows/build.yml` — Python 3.12, flake8, MySQL 8 + Django tests (gồm `csat_onboarding`), checksum LF; Node 20 build styles; job `public-ui` chạy bốn bộ kiểm thử trên Chromium, lưu ảnh/log 7 ngày. Local mặc định Edge; đặt `BROWSER_CHANNEL=chromium` để dùng Chromium của Playwright.
- Production BNIX triển khai thủ công bằng gói nguồn đã chốt commit, sao lưu và kiểm origin; không tự deploy khi push. Xem [DEPLOY_VPS.md](DEPLOY_VPS.md).
- Trước phát hành: CI đạt, kiểm dữ liệu/quyền trên staging, build/collectstatic và làm mới static cache theo môi trường. Báo rõ phần chưa kiểm; không đồng nhất preview với production.
