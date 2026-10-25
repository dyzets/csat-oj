# API Portal v2 và triển khai

Định hướng mới 25/10/2026: Portal sở hữu liên kết, OJ bổ sung API tài khoản chỉ đọc
theo profile ID; xem [kế hoạch API tài khoản](PORTAL_ACCOUNT_API_PLAN.md).
Route accounts đã có mã local, mặc định tắt; xem [API tài khoản](PORTAL_ACCOUNT_API.md).
Hợp đồng dưới đây mô tả các route liên kết v2 cũ.

Mã local, mặc định tắt; chưa chạy migration hoặc kết nối production. Quyết định và giới hạn: [PORTAL_OJ_LINKING_PLAN.md](PORTAL_OJ_LINKING_PLAN.md).

## Cấu hình

| OJ — Django settings/env | Portal — server env | Giá trị |
|---|---|---|
| `CSAT_PORTAL_V2_ENABLED` | `CSAT_OJ_ENABLED` | `true` khi sẵn sàng; mặc định tắt |
| `CSAT_PORTAL_INSTANCE_ID` | `CSAT_OJ_INSTANCE_ID` | Cùng UUID v4 cố định cho nguồn OJ |
| `CSAT_PORTAL_READ_KEY` | `CSAT_OJ_READ_KEY` | Cùng khóa ngẫu nhiên đọc, 32–512 ký tự |
| `CSAT_PORTAL_MANAGE_KEY` | `CSAT_OJ_MANAGE_KEY` | Khóa quản lý riêng, khác khóa đọc |
| — | `CSAT_OJ_ORIGIN` | `https://csatoj.vn`, không path/query/user/password |
| `CSAT_PORTAL_ORGANIZATION_IDS` | — | Env CSV ID tổ chức được phép; Django override là tuple/list ID |
| `CSAT_PORTAL_V2_RATE_LIMIT` | — | Django setting 120/phút/khóa; chỉnh sau đo tải |

Sinh khóa bằng `secrets.token_urlsafe(48)`, instance bằng `uuid.uuid4()` ở môi trường quản trị. Không đặt khóa trong `NEXT_PUBLIC_*`, Git, URL, browser, log hoặc chat. Production/staging dùng khóa và instance riêng. Không đổi instance khi deploy thường lệ. Thêm organization mới cần người vận hành cấp allowlist; liên kết từng học sinh không cần sửa cấu hình.

OJ đọc env qua `dmoj/settings.py`, có thể override trong `dmoj/local_settings.py`. Nếu dùng systemd, khai báo file env riêng bằng drop-in `EnvironmentFile`; chỉ web service cần khóa mới. Không thay toàn bộ service file hay cấu hình database/judge. API tắt trả 404, cấu hình thiếu trả 503.

## Hợp đồng HTTP

Prefix `/api/csat/v2/`; headers `X-CSAT-Portal-Key`, `X-CSAT-OJ-Instance`. JSON thành công:

```json
{"api_version":"csat-portal-v2","instance_id":"<UUID>","as_of":"<ISO timestamp>","data":{}}
```

Lỗi `{"error":"machine_code"}`: 401 sai khóa, 404 không sẵn sàng/ngoài phạm vi, 409 xung đột, 422 dữ liệu sai, 429 quota (`Retry-After: 60`), 503 cấu hình/cache lỗi. Response `private, no-store`, không CORS. Adapter Portal chỉ gọi origin HTTPS cấu hình, không theo redirect.

| Method/path | Khóa | Dữ liệu |
|---|---|---|
| GET `resolve/students/?q=<username>` | Manage | ID profile, username chính xác, tài khoản hoạt động |
| GET `resolve/organizations/?q=<slug>` | Manage | ID/slug/name trong allowlist |
| GET `organizations/<id>/contests/?after=0` | Manage | 50 contest/trang, `next_after` hoặc null |
| GET/PUT `bindings/<kind>/<Portal UUID>/` | Manage | Xem revision; đăng ký/thay/thu hồi |
| GET `students/<UUID>/practice/` | Read | Public practice, rating, revision |
| GET `sessions/<UUID>/students/<UUID>/` | Read | Kết quả contest, hai hạng, revision, roster_complete |
| POST `parent-batch/` | Read | `{student_id, session_ids}` → practice + sessions |

PUT có `request_id`, `actor_id` (UUID), `expected_revision` (0 nếu mới), `active` (boolean), `reason`, `payload`. Các kind:

- `student`: payload `{profile_id}`.
- `class`: `{organization_id}`.
- `session`: `{class_id, class_revision, contest_ids, roster:[{student_id, revision}]}`. RPC Portal tự tạo roster; OJ kiểm lại profile/membership rồi lưu snapshot.
- Thu hồi: `active:false`; giữ payload cũ trong audit, bỏ unique slot hiện hành.

Lặp cùng request UUID/body trả ACK cũ. Cùng UUID khác body hoặc sai revision trả 409. Không dùng global sync key của VNOJ.

## Thứ tự triển khai sau nghiệm thu

1. Xác nhận release/CI hai repo, backup MySQL/Supabase và cách khôi phục. Giữ cờ v2 tắt trong lúc triển khai.
2. Triển khai mã OJ có migration 0247. VPS đã biết: source `/home/csat/site-vnoj`, virtualenv `/home/csat/dmojsite-vnoj`, web `dmoj-site-vnoj.service`. Kiểm kế hoạch:

   ```bash
   runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python /home/csat/site-vnoj/manage.py migrate --plan
   ```

   Chỉ áp migration sau khi kế hoạch đúng release và đã backup. **Script deploy UI cũ không chạy migration**, không tái sử dụng nguyên trạng.
3. Supabase: xác nhận migration 27; áp riêng `20261023_28_oj_links.sql` của Portal, không chạy master schema. Kiểm RLS của `oj_links`, `oj_link_outbox`, `oj_target_claims`. Authenticated chỉ gọi RPC quản lý được phân quyền; `oj_ack`/`oj_reject`/`oj_parent_context` chỉ service_role.
4. Đặt secret/instance/allowlist ở VPS và server env Portal. Cache OJ phải dùng chung, hỗ trợ add/incr. Cloudflare/nginx bypass cache `/api/csat/v2/*`; không redirect POST/PUT.
5. Restart web sau cấu hình OJ; deploy Portal sau migration. Bật cờ ở hai bên cho pilot chỉ định. Không cần restart/chỉnh judge workers.
6. Admin vào **Học sinh → Liên kết CSATOJ** (`/admin/oj`): chọn hồ sơ, đối chiếu username, xác nhận; chọn lớp, đối chiếu slug. Admin/gia sư chọn buổi và contest; toàn bộ roster cần có tài khoản active và tham gia tổ chức OJ.
7. Kiểm phụ huynh đúng con, người ngoài lớp, nhiều contest, bài trùng, freeze/rejudge; kiểm sai khóa/instance/revoke/đổi URL. Đo tải và độ trễ trước mở rộng.

Rollback: tắt v2 ở hai bên, giữ bảng/audit và backup; không xóa dữ liệu hoặc đảo migration đã có dữ liệu. Sync chưa rõ kết quả: retry cùng outbox request; không sửa revision bằng SQL để ép qua xung đột.

## Cần người vận hành xác nhận

Project/deployment Portal hiện dùng, nơi đặt server env, release runner VPS có bước migration và ID tổ chức của lớp pilot. Đặt secret trực tiếp trong môi trường triển khai; nghiệm thu tài khoản thật qua màn hình quản trị, không đưa hồ sơ thật vào fixture/CI.
