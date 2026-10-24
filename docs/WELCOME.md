# Thông báo tài khoản mới

Quyết định 25/10/2026: gỡ chat Hỗ trợ, menu/badge, API chat, polling và thông báo chào mừng trong chuông. Không sửa ticket DMOJ. Chưa có bằng chứng migration Hỗ trợ từng chạy trên production; đợt này không thao tác database VPS.

- `csat_onboarding` chỉ lưu một bản ghi `Welcome` cho tài khoản tạo khi `CSAT_WELCOME_ENABLED=True`. Không gửi cho tài khoản cũ, không đổi quyền tài khoản/tổ chức.
- Popup hiện tối đa **3 lần/tài khoản**, mỗi phiên đăng nhập một lần, qua các thiết bị. Chuyển trang/tải lại không hiện lại. Một lần được ghi nhận khi server cấp quyền hiển thị; đóng popup không làm giảm bộ đếm.
- POST `/csat/welcome/claim/`: session + CSRF, khoá hàng trong giao dịch để cấp lượt; `private, no-store`. Lưu tối đa ba mã HMAC của session, không lưu session key hoặc nội dung trò chuyện. Không polling, không sao chép vào notification.
- Nội dung mời liên hệ Admin qua Facebook/Zalo để nhận hướng dẫn, duyệt tổ chức và tài liệu miễn phí. Không tự khoá tài khoản.
- Khi được phép phát hành: backup → xem migration plan → migrate `csat_onboarding` → bật `CSAT_WELCOME_ENABLED=True`. Mặc định tắt trước khi có bảng. **Chưa migrate/upload/restart production.**

Kiểm local: `python scripts/test-welcome.py`, thêm `--check-migrations` để kiểm model; `node scripts/test-contact-welcome.mjs` kiểm giao diện. SQLite đạt 4 test, bỏ qua test khoá đồng thời; MySQL CI của `ce6a13d9` đã đạt toàn bộ 265 test, gồm test đồng thời này. Luồng đăng ký thực qua admin/social và cấu hình Cloudflare vẫn cần nghiệm thu trên môi trường chạy.

Preview không có database: `/?role=user&welcome_preview=1` chỉ mở giao diện mẫu; tham số này không bật popup trên production.
