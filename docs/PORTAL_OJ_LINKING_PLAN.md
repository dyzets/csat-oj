# Liên kết Portal ↔ CSATOJ

Quyết định mới 25/10/2026: Portal sở hữu liên kết hồ sơ và quyền phụ huynh; OJ sẽ
cấp quyền xuất từng tài khoản qua mã dùng một lần. Xem [kế hoạch hiện hành và bàn
giao Portal](PORTAL_CONNECTION_PLAN.md) và [API đọc đã có](PORTAL_ACCOUNT_API.md).
Phần dưới là thiết kế liên kết v2 trước đó, giữ làm tham chiếu lịch sử cho mã đang có;
các mốc kiểm thử/phát hành bên dưới không mô tả trạng thái production hiện tại.

## Quyết định đã chốt

- Admin đối chiếu và xác nhận tài khoản học sinh; không cần học sinh đăng nhập xác nhận thêm.
- Một lớp dùng một organization riêng. Không tự tạo tài khoản/tổ chức hoặc thay membership OJ.
- Một buổi có nhiều contest; admin hoặc gia sư phụ trách chọn.
- Phụ huynh xem hạng trong lớp, hạng toàn contest, điểm, bài đã thử/đã giải.
- Tách bài của từng buổi, tổng bài lớp trong tháng và luyện tập công khai ngoài contest.
- Cập nhật trực tiếp khi bảng điểm OJ cho phép; không chờ công bố nhận xét của gia sư.

## Mã đã triển khai local

| Phần | Hiện trạng |
|---|---|
| OJ | API `/api/csat/v2/`, migration `0247_portal_links`, metadata liên kết/audit riêng |
| Portal | Migration `20261023_28_oj_links.sql`, RPC phân quyền, outbox, giữ chỗ tài khoản/tổ chức khi đồng bộ |
| Quản lý | `/admin/oj`, `/tutor/oj`; đối chiếu username/slug chính xác, chọn contest, xác nhận/thu hồi/thử đồng bộ lại |
| Phụ huynh | `/api/parents/oj`, `ParentOJPanel`; kiểm quan hệ phụ huynh–học sinh trước và sau gọi OJ |
| Trạng thái phát hành | Chưa commit/push/deploy gói tính năng; chưa chạy migration hoặc bật cấu hình production |

Giữ nguyên API v1, thuật toán chấm/xếp điểm VNOJ, học phí, điểm danh, nhận xét và cơ chế tra cứu phụ huynh hiện hành. Tra cứu bằng số điện thoại vẫn có hạn chế xác minh sở hữu số đã ghi nhận ở Portal (SEC-02); tính năng này không thay đổi cơ chế đó.

## Liên kết và lỗi đồng bộ

Khóa thực là UUID hồ sơ Portal và ID số của OJ. Username/slug chỉ dùng đối chiếu/hiển thị. Hai bên kiểm cùng instance UUID; không đổi UUID khi deploy thường lệ, không dùng chung cấu hình production/staging.

Portal lưu `oj_links`, `oj_link_outbox`, `oj_target_claims`; OJ lưu `PortalLink`, `PortalLinkEvent`. Mỗi lần sửa có revision, request UUID, actor và lý do. RPC lấy roster từ database; browser không được quyết định đối thủ để tính hạng. OJ kiểm lại contest thuộc tổ chức và học sinh là thành viên lúc xác nhận roster.

Lưu pending trước khi gọi HTTP; chỉ active sau khi OJ xác nhận đúng revision. Timeout hoặc lỗi không rõ kết quả giữ pending, thử lại bằng cùng request đã lưu. Mỗi liên kết chỉ có một yêu cầu chưa xử lý; hoàn tất/đối soát yêu cầu đó trước khi sửa tiếp. Chưa có cron đồng bộ; người quản lý dùng nút **Thử đồng bộ lại**.

Lỗi xác thực dữ liệu chắc chắn có thể hoàn nguyên liên kết trước đó, vẫn giữ audit. Giữ cả tài khoản cũ và mới trong lúc thay liên kết để không bị hồ sơ khác chiếm tài khoản cũ trước khi hoàn nguyên. 409 sai revision/source cần đối soát, không ép ghi đè. Thu hồi chặn đọc tại Portal ngay; lỗi mạng hoặc API tắt không được tự khôi phục quyền cũ.

Đổi/thu hồi tài khoản hoặc tổ chức khiến các buổi tham chiếu revision cũ không còn được xuất cho phụ huynh. Phải đối chiếu và xác nhận lại các buổi phù hợp; không tự gán lịch sử tài khoản cũ cho tài khoản mới. Audit lưu phiên bản cũ, chưa có màn hình xem lịch sử đính chính hoặc snapshot báo cáo điểm cố định.

## Ý nghĩa số liệu

- Hạng dựa trên participation LIVE, loại disqualified; score giảm, cumtime và tiebreaker tăng; đồng hạng 1–1–3. Hạng lớp dựa vào roster đã lưu, không dùng membership hiện tại để tái tạo lịch sử.
- Thiếu/revoke/relink một tài khoản trong roster: ẩn hạng lớp, giữ hạng toàn contest nếu còn được phép. Không tham gia và bị loại khỏi bảng xếp hạng là trạng thái riêng, không thay bằng hạng cuối/0 điểm.
- Frozen: dùng frozen score/cumtime/tiebreaker; số lượt nộp, attempted/solved và tập bài tạm ẩn để tránh lộ kết quả sau freeze. Scoreboard ẩn trả withheld.
- Số bài buổi/lớp khử trùng problem ID giữa contest; ID bài chỉ dùng ở server Portal, không trả browser. Phần dữ liệu còn thiếu có nhãn chưa đầy đủ.
- Luyện tập hiện là bài công khai ngoài tổ chức, lượt nộp ngoài contest. Không gọi là toàn bộ lịch sử tài khoản. Không cộng điểm hay trung bình hạng giữa contest khác thang điểm.
- AC phải được chấm đầy đủ, không pretest. Số liệu thay đổi khi rejudge; không tự sửa nhận xét, mức thành thạo hoặc báo cáo học phí đã chốt.

## Cập nhật trực tiếp và giới hạn bản đầu

Một batch cho học sinh/tháng (tối đa 100 buổi), mỗi buổi tối đa 20 contest/200 học sinh. Browser hỏi lại sau 10 giây khi tab hiện, dừng khi ẩn, xóa dữ liệu cũ khi đổi con hoặc mất quyền. Timeout backend 8 giây, browser 15 giây; 429 chờ 60 giây. Hiện timestamp và cảnh báo khi mạng gián đoạn.

Chưa có cache metrics dùng chung, webhook, SSE hoặc cam kết độ trễ 10–15 giây trên production. Hạng/điểm mỗi contest lấy từ cùng một lần đọc participation; chưa cam kết snapshot transaction đồng thời giữa toàn bộ contest và các số bài. Quota OJ mặc định 120 request/phút/khóa, dùng cache chung. Cần đo tải lớp pilot trước mở rộng; nhiều phụ huynh mở cùng lúc có thể đạt quota.

## Kiểm chứng và bước còn lại

Local: 20 ca độc lập OJ đạt (17 HTTP v1/v2, 3 mô phỏng tranh chấp ORM/ACK). Database Portal 274/274, gồm kiểm quyền/migration, giữ chỗ và PostgreSQL 17 hai kết nối thật; repository/API 34/34. TypeScript, lint strict, repo guard và build Webpack đạt. Browser Edge với transport giả kiểm laptop/tablet/mobile, xác nhận liên kết, polling và thu hồi; không thay cho nghiệm thu hai server thật.

Build mặc định Turbopack gặp lỗi resolver font Archivo của Next 16.3.8; Webpack build thành công. Không đổi font hoặc cấu hình build repo để che lỗi. Django/MySQL integration tests mới trong `judge/tests/test_portal_v2.py` chưa chạy local do chưa có runtime/database OJ đầy đủ; CI hiện sẽ discover các test này. Chưa xác nhận CI remote của gói mới.

Trước phát hành: chạy MySQL suite, nghiệm thu staging với một lớp/ít nhất ba học sinh và hai contest; so hạng có người ngoài lớp, tie, virtual, frozen/unfreeze, rejudge, chuyển lớp/relink/revoke, mất mạng và tải đồng thời. Sau đó chọn lớp pilot và xác nhận cấu hình Vercel/Supabase + VPS hiện hành.

Hợp đồng, biến môi trường và thứ tự triển khai: [PORTAL_API_V2.md](PORTAL_API_V2.md). Không dùng script deploy giao diện cũ vốn không áp migration để phát hành gói này.
