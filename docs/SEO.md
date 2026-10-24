# SEO CSATOJ — kế hoạch và kết quả

24/10/2026. Chỉ sửa local; chưa upload/deploy. Thứ tự: kiểm chứng → bổ sung phần thiếu → nghiệm thu local → xử lý cấu hình VPS khi được phép phát hành → xác nhận Search Console.

| Mục | Quyết định / trạng thái |
|---|---|
| 1. Sitemap | Production `/sitemap.xml` trả 200, 3.639 URL. Giữ `judge/sitemap.py` và lệnh generate DMOJ. Thêm `/sitemap-csat.xml` cho Khóa học/Roadmap; Trang chủ/About đã có trong sitemap gốc |
| 2. Robots | Có file trong repo, production trả 403 với trang lỗi nginx. Giữ rule cũ, chặn endpoint chào mừng và thêm hai sitemap. Route Django dự phòng đã có; còn kiểm location/quyền file nginx khi deploy |
| 3. Noindex | Không thấy meta noindex ở Trang chủ/About/Bài tập được kiểm. Không xoá hàng loạt, không mở index khu vực riêng tư |
| 4. Canonical | DMOJ có sẵn nhưng production trỏ `oj.vnoi.info`. Đổi default `DMOJ_CANONICAL` sang `csatoj.vn`; còn kiểm override VPS. Giữ cơ chế URL/query/phân trang |
| 5. Titles | Bổ sung riêng Trang chủ/About/Khóa học; giữ title Roadmap và title động của DMOJ |
| 6. Descriptions | Bổ sung ba trang trên; giữ mô tả admin đặt cho Trang chủ và metadata bài tập/contest/blog/tổ chức |
| 7. Alt | Không thiếu thuộc tính alt trong 4 trang CSAT local và 3 trang production đã kiểm. Giữ alt rỗng cho trang trí; không tự sửa nội dung người dùng |
| 8. Schema | Giữ WebSite/SearchAction sẵn có; JSON hợp lệ. Không thêm schema trùng hoặc dữ liệu khóa học thủ công dễ lệch nguồn |
| 9. Internal links | Menu/hero/CTA đã nối các trang liên quan. Không thêm khối liên kết chỉ để SEO |
| 10. Broken links | Các link OJ chính và 15 đích Portal được kiểm trả 200 sau redirect; `/parents` về login là đúng với khách. Theo quyết định chủ sở hữu, thay link repo CSAT hỏng bằng “Mã nguồn nền tảng DMOJ” → `https://github.com/DMOJ/online-judge` (200); giấy phép dẫn GNU (200) |
| 11. Core Web Vitals | Đã đo sơ bộ, xem dưới. Chưa có dữ liệu thực tế/INP; không sửa thư viện DMOJ khi chưa có bằng chứng |
| 12. HTTPS | HTTP → HTTPS 301; About có HSTS `max-age=15552000`. Giữ nguyên, không sửa Cloudflare/proxy |
| 13. Slugs | Giữ URL ổn định, không đổi mã bài/contest/tài khoản gây hỏng bookmark/API |
| 14. OG/icon | Logo `D:/CSAT/4.png` nguyên bản làm OG mặc định, URL tuyệt đối; giữ ảnh riêng nếu view cung cấp. SVG bo góc cho tab, ICO dự phòng/Apple icon từ bộ mới. Nguồn/checksum: `resources/csat-brand/source.json` |
| 15. Search Console | Chủ sở hữu xác nhận chưa xác minh. Dùng Domain property và TXT trên Cloudflare theo hướng dẫn bên dưới; chưa thực hiện xác minh |
| 16. llms.txt | Không thêm: không cần cho Google Search, chưa có bên tiêu thụ riêng. Tránh tài liệu trùng cần bảo trì |

## Phạm vi mã

- `dmoj/settings.py`: một giá trị `DMOJ_CANONICAL`. `dmoj/urls.py`: một include `csat_public.urls`, không thay sitemap gốc.
- `templates/base.html`: nối metadata CSAT, đổi icon/OG mặc định; giữ canonical, metadata động và block mở rộng. Bộ icon do repo quản lý thay cấu hình favicon cũ, theo yêu cầu đổi icon.
- `templates/home.html`: bỏ mô tả trùng, giữ schema. Footer CSAT: sửa link giấy phép, dùng link mã nguồn nền tảng DMOJ theo quyết định chủ sở hữu.
- Phần bổ sung ở `csat_public/`, `templates/public/seo.html`, `resources/csat-brand/`, sitemap phụ. Không sửa model, migration, quyền, máy chấm, scoring, contest, ticket hoặc API Portal.

## Kiểm chứng

- `scripts/test-public-seo.py`: 5 test đạt, kiểm thẻ không trùng, phạm vi metadata, schema, crawler endpoints/HTTP methods và checksum. Đã thêm vào CI unit.
- Trình duyệt: 4 trang local có title riêng, alt đầy đủ và canonical đúng host. Preview HTTP nên scheme là HTTP; production phải là HTTPS.
- Bộ `test-public-ui.mjs` đạt (5 kích thước × 2 theme, menu, carousel, bài tập, animation); flake8 các file Python liên quan và `git diff --check` đạt.
- Mẫu production Trang chủ/About/Bài tập, 375/1440px, không giả lập mạng chậm: LCP 520–624 ms, CLS 0,0009–0,0338, không thấy long task trong cửa sổ đầu trang. **Chưa nghiệm thu Core Web Vitals**: thiếu INP và phân vị 75% người dùng.
- Bằng chứng phiên làm việc: `.review/seo-audit.json` (không đóng gói). Không crawl toàn bộ bài tập/tài khoản.

## Còn lại khi phát hành

1. Kiểm runtime `settings.DMOJ_CANONICAL` và HTML phải dùng `csatoj.vn`; sửa override cũ trong `local_settings.py` nếu có.
2. Kiểm location `/robots.txt` và quyền đọc/traverse nginx. Nếu nginx chặn trước Django, route dự phòng không giải quyết được. Phục vụ robots từ thư mục web có quyền đọc (ví dụ `/var/www/dmoj-vnoj/robots.txt`), sửa **location hiện có**, kiểm `nginx -t` trước reload. Không mở quyền cả thư mục home hoặc thêm location trùng. Chưa làm trên VPS.
3. Xác nhận robots trả 200 `text/plain`, hai sitemap XML 200, ảnh/icon mở được với khách, metadata đề bài vẫn riêng.
4. Search Console (có thể xác minh trước deploy): vào Google Search Console → Add property → Domain → `csatoj.vn` (không có https/path). Sao chép toàn bộ TXT Google cấp. Trong Cloudflare chọn tên miền → DNS → Records → Add record: Type `TXT`, Name `@`, Content là chuỗi `google-site-verification=...` vừa sao chép, TTL `Auto`. Save, quay lại Google bấm Verify; nếu DNS chưa cập nhật thì thử lại sau. Giữ TXT sau khi xác minh. Sau phát hành bản sửa canonical/robots mới gửi hai sitemap và kiểm URL Trang chủ/About/Khóa học.
5. Đọc báo cáo Core Web Vitals/Search Console hoặc CrUX khi đủ dữ liệu; chỉ tối ưu điểm nghẽn xác định được. Chưa có quyền Google/Cloudflare trong phiên này.

## Nguồn đối chiếu

- [Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap), [robots 4xx](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec): 403 robots không đồng nghĩa website bị noindex; Google coi như không có hạn chế crawl.
- [Google không cần llms.txt](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide).
- [Xác minh Search Console](https://support.google.com/webmasters/answer/9008080), [Core Web Vitals](https://web.dev/articles/defining-core-web-vitals-thresholds).
