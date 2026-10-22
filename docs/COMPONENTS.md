# Component và quy ước phát triển CSATOJ

Áp dụng cho phần CSAT trên nền VNOJ/DMOJ. Quyết định sản phẩm và trạng thái:
[PUBLIC_WEBSITE.md](PUBLIC_WEBSITE.md). Quy ước gốc: [contributing.md](../contributing.md).

## Component và nơi sửa

| Component | Nguồn sở hữu | Hợp đồng |
|---|---|---|
| Shell/menu | `templates/base.html`, `resources/navbar.scss`, `resources/common.js` | Menu OJ, tài khoản, theme, cờ ngôn ngữ; không có Hệ sinh thái; giữ menu tổ chức và quyền hiện có |
| Tài khoản/thông báo | `templates/base.html`, `resources/notification.{js,scss}` | Tài khoản dùng `details/summary`, Escape trả focus; logout POST/CSRF; thông báo giữ API cũ, panel sáng/tối và mobile |
| Admin panel | `templates/admin/`, Django/WPAdmin | Giao diện quản trị độc lập, chưa áp dụng menu công khai; link Admin trên menu OJ vẫn theo quyền staff/superuser |
| Icon | `templates/public/nav-icon.html` | SVG dùng chung, icon trang trí `aria-hidden`; nút chỉ có icon phải có tên truy cập |
| Background | `resources/base.scss`, `resources/icons/csat-watermark.svg` | Danh sách/đề bài: nền trắng không dots, giữ watermark và orb bên phải; ẩn trang trí khi in |
| Hero | `templates/public/oj-hero.html`, `resources/csat-home.scss` | Trang chủ: 4 dòng × 2 chữ trên laptop, nút Tìm hiểu về CSATOJ thay mô tả; icon nền lớn co giãn theo màn hình phủ cả hai cột; About: tiêu đề 2 dòng, nhịp section gọn |
| Hệ sinh thái | `templates/public/ecosystem.html`, `resources/csat-home.scss` | Chỉ trong hero About; logo và đủ 5 link Portal, hiện trực tiếp, dùng được khi không có JS |
| Bảng tin | `templates/blog/{feed,sidebar,blog-list-tabs}.html`, `templates/public/feed-art.html`, `resources/blog.scss` | Feed dài bên phải; các ô contest/đóng góp/bình luận/bài mới xếp dọc bên trái ngay dưới hero text; icon SVG phía sau không nhận tương tác; giữ bài đăng, quyền, lọc, phân trang |
| About | `templates/public/about.html`, `portal-sections/`, `resources/csat-public/oj-public.css` | Phân biệt phần nhập tự động với phần OJ sở hữu; importer không ghi đè hero/team/footer/override |
| Contact | `templates/public/contact.html`, `resources/csat-public/contact.js` | Opt-in qua block `contact_dock` ở home/About; Escape trả focus, không che nội dung trên mobile |
| Road map | `templates/roadmap.html`, `resources/csat-roadmap/` | Giữ snapshot/data/runtime đồng bộ; quy trình riêng trong README cùng thư mục |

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
- Road map: chạy `node scripts/test-roadmap.mjs` khi đụng shell/map. Xem ảnh trong `.review/ui` và thư mục ảnh Road map.
- Workflow chuẩn: `.github/workflows/build.yml` — Python 3.12, flake8, MySQL 8 + Django tests; Node 20 build styles; job `public-ui` chạy hai bộ kiểm thử trên Chromium bằng fixture Jinja, lưu ảnh/log 7 ngày. Local mặc định Edge; đặt `BROWSER_CHANNEL=chromium` để dùng Chromium của Playwright.
- Production BNIX triển khai thủ công bằng gói nguồn đã chốt commit, sao lưu và kiểm origin; không tự deploy khi push. Xem [DEPLOY_VPS.md](DEPLOY_VPS.md).
- Trước phát hành: CI đạt, kiểm dữ liệu/quyền trên staging, build/collectstatic và làm mới static cache theo môi trường. Báo rõ phần chưa kiểm; không đồng nhất preview với production.
