# Deploy CSATOJ trên VPS BNIX

## Môi trường đã xác nhận

- SSH: `root@163.61.73.77`, cổng `22`; Ubuntu 22.04.
- Nguồn: `/home/csat/site-vnoj`, chủ sở hữu `csat:csat`, **không phải Git checkout**.
- Python: `/home/csat/dmojsite-vnoj/bin/python` (3.10, Django 4.2).
- Web: `dmoj-site-vnoj.service`; cấu hình: `dmoj/local_settings.py` trong thư mục nguồn.
- MySQL: `dmoj_vnoj`; static: `/var/www/dmoj-vnoj/static`.
- Media: `/var/www/dmoj/media`; dữ liệu bài: `/home/csat/dmoj-problems`.

## Quy trình phát hành

1. Chốt commit và push; chờ workflow `build` đạt cả lint, unit, styles, public-ui.
2. Đóng gói nguồn từ đúng commit bằng Git archive, gồm hai submodule đúng revision. Không đóng gói cấu hình production hay secrets. Gói và trình deploy cùng mã phiên bản nằm trong `.review/releases/` ở máy phát triển.
3. Trình deploy phải gắn đúng SHA256 của gói và commit; kiểm bằng `--inspect-archive` trước khi chuyển lên VPS. Không dùng script/gói của phiên bản cũ cho mã mới.
4. Trong **PowerShell Windows**, chuyển hai file bản mới lên VPS; thay `VERSION` bằng mã phiên bản đã bàn giao:

```powershell
Set-Location 'D:\Cty_gia_đình_CSAT\csat-oj'
scp -P 22 '.review/releases/csatoj-VERSION-source.tar.gz' '.review/releases/deploy-csatoj-VERSION.py' root@163.61.73.77:/root/
ssh -p 22 root@163.61.73.77
```

5. Chỉ khi dấu nhắc đã là `root@...`, chạy trên **VPS Ubuntu**:

```bash
/home/csat/dmojsite-vnoj/bin/python -B /root/deploy-csatoj-VERSION.py --apply --migrate-csat
```

Gói mới có hai migration bổ sung: `judge/0247_portal_links` và `csat_onboarding/0001_initial`. Không dùng script UI cũ. Runner mới kiểm kế hoạch và chỉ cho phép hai migration này (hoặc không còn migration); `--migrate-csat` là lựa chọn áp dụng rõ ràng. Build trước trong thư mục tạm, backup nguồn/static/database vào `/home/csat/.csatoj-backups/`, dừng riêng web rồi migrate/cập nhật. Không restart judge/Celery, không sửa cấu hình database/media/test bài.

Nếu cập nhật thất bại, runner phục hồi nguồn/static; giữ các bảng bổ sung để tránh mất dữ liệu. Không tự nhập lại database hoặc đảo migration. Khi có `ROLLBACK_NEEDS_ATTENTION`, giữ backup và kiểm log trước khi tiếp tục.

Sau `DEPLOY_OK`, bật popup cho tài khoản tạo từ thời điểm đó bằng cách thêm/cập nhật `CSAT_WELCOME_ENABLED = True` trong `/home/csat/site-vnoj/dmoj/local_settings.py`, rồi restart riêng `dmoj-site-vnoj.service`. Canonical trong cấu hình cuối cùng phải là `csatoj.vn`. API Portal v2 giữ tắt cho đến khi cấu hình/kiểm chứng riêng theo [PORTAL_API_V2.md](PORTAL_API_V2.md).

## Xác nhận sau triển khai

- Chỉ coi deploy thành công khi thấy `DEPLOY_OK` đúng commit; ghi lại đường dẫn backup.
- Trên VPS: `systemctl is-active dmoj-site-vnoj.service`.
- Kiểm trang chủ, Giới thiệu, Bài tập qua `https://csatoj.vn`, cả sáng/tối, tài khoản và tổ chức thật. Kiểm Newsfeed/Blogs, phân trang và link Máy chấm.
- Script kiểm origin bỏ qua Cloudflare; nếu public còn giao diện cũ, làm mới cache các trang/static liên quan trong Cloudflare rồi tải lại trình duyệt.
- Nếu có `STOPPED` trước bước cập nhật: xử lý nguyên nhân rồi chạy lại. Nếu `ROLLBACK_NEEDS_ATTENTION`: giữ nguyên backup, kiểm `journalctl -u dmoj-site-vnoj.service -n 80 --no-pager` trước khi can thiệp tiếp.

CI không tự deploy và chưa bật API Portal production. Preview giao diện dùng dữ liệu mẫu, không thay cho nghiệm thu dữ liệu/quyền thật.
