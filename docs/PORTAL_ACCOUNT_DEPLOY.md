# Triển khai API tài khoản trên BNIX

Hướng dẫn bên dưới dành cho API đọc tại `0a073a16`, mode scopes. Luồng admin cấp
quyền từng tài khoản đã có mã/migration OJ local nhưng **chưa có trong gói này**;
xem [cấu hình/migration grants và bàn giao Portal](PORTAL_CONNECTION_API.md).
Không dùng allowlist tổ chức để thay thế grant, không dùng smoke test thiếu header
revision bên dưới cho mode grants. Chưa bật production; Portal làm đợt riêng.

Phạm vi: nguồn `/home/csat/site-vnoj`, Python `/home/csat/dmojsite-vnoj/bin/python`,
dịch vụ `dmoj-site-vnoj.service`. Thư mục nguồn VPS không có Git: chuyển gói phát
hành đã gắn commit/checksum, không chạy `git pull`. Không restart judge/bridge.

## 1. Mã nguồn

Dùng ba file cùng revision trong `.review/releases`: archive, `.sha256`, runner
`deploy-csatoj-<revision>.py`. Chỉ apply sau CI xanh đúng commit. Hướng dẫn theo
revision đi kèm gói có lệnh `scp` và `--apply` chính xác. Runner build trước,
backup nguồn/static/MySQL, giữ cấu hình, cập nhật web và kiểm origin. API accounts
không có migration mới; không tự thêm `--migrate-csat` khi chưa xem migration tồn.
Nếu còn hai migration CSAT của bản trước, cần xử lý riêng theo hướng dẫn runner.

## 2. Cấu hình API

Chạy trên VPS (dấu nhắc `root@...`, không phải PowerShell):

```bash
cp -a /home/csat/site-vnoj/dmoj/local_settings.py /root/csat-local-settings-before-accounts.py
chmod 600 /root/csat-local-settings-before-accounts.py
nano /home/csat/site-vnoj/dmoj/local_settings.py
```

Sửa các biến đang có; nếu chưa có, thêm ở cuối file ngoài mọi khối/dictionary:

```python
CSAT_PORTAL_ACCOUNTS_ENABLED = False
CSAT_PORTAL_INSTANCE_ID = 'UUID_V4_CO_DINH'
CSAT_PORTAL_READ_KEY = 'KHOA_NGAU_NHIEN_RIENG'
CSAT_PORTAL_STUDENT_IDS = ()
CSAT_PORTAL_ORGANIZATION_IDS = ()
CSAT_PORTAL_V2_RATE_LIMIT = 120
```

Các chuỗi trên là placeholder, chưa đủ để bật. Giữ instance/read key nếu đã có
giá trị hợp lệ. Nếu chưa có, tạo trên VPS bằng lệnh sau (không gửi khóa vào chat):

```bash
/home/csat/dmojsite-vnoj/bin/python -c "import secrets, uuid; print('INSTANCE:', uuid.uuid4()); print('READ_KEY:', secrets.token_urlsafe(48))"
```

Điền tuple ID do admin chọn: ví dụ `(12,)` là đúng cú pháp cho một ID, không phải
ID được cấp sẵn. `STUDENT_IDS` là **Profile ID**, không phải auth user ID. Scope
tổ chức cho phép đọc học tập của thành viên hiện tại, kể cả nội dung riêng tư từ
tổ chức khác mà học sinh được quyền xem. Rỗng cả hai chặn tất cả tài khoản.
Không tự cho phép toàn bộ user. Không đổi các cấu hình khác, API cũ hoặc khóa manage.

Preflight kiểm cấu hình/phạm vi và cache dùng chung; chỉ tạo khóa cache tạm:

```bash
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B /home/csat/site-vnoj/manage.py check_portal_accounts --allow-disabled --probe-cache
```

Nếu báo lỗi thì sửa cấu hình trước. Khi đạt, đổi duy nhất
`CSAT_PORTAL_ACCOUNTS_ENABLED = True` trong file vừa mở, rồi chạy:

```bash
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B /home/csat/site-vnoj/manage.py check_portal_accounts --probe-cache
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B /home/csat/site-vnoj/manage.py check
```

Chỉ khi hai lệnh đạt:

```bash
systemctl restart dmoj-site-vnoj.service
systemctl is-active dmoj-site-vnoj.service
```

## 3. Kiểm HTTP và bàn giao Portal

Cloudflare/nginx không cache `/api/csat/*`, kể cả lỗi. Lệnh dưới chạy trong thư
mục nguồn, gọi public HTTPS bằng cấu hình đã lưu, không in key hoặc hồ sơ. Không
theo redirect để tránh chuyển header chứa key sang đích khác:

```bash
cd /home/csat/site-vnoj
runuser -u csat -- /home/csat/dmojsite-vnoj/bin/python -B manage.py shell <<'PY'
import json
import urllib.request
from django.conf import settings
from judge.csat_portal.accounts import exportable_profiles

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

profile = exportable_profiles().first()
assert profile is not None, 'Scope has no active accounts'
request = urllib.request.Request(
    'https://csatoj.vn/api/csat/v2/accounts/%d/' % profile.pk,
    headers={'X-CSAT-Portal-Key': settings.CSAT_PORTAL_READ_KEY,
             'X-CSAT-OJ-Instance': settings.CSAT_PORTAL_INSTANCE_ID},
)
with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
    payload = json.load(response)
    assert response.status == 200
    assert payload['instance_id'] == settings.CSAT_PORTAL_INSTANCE_ID
    assert payload['data']['account']['profile_id'] == profile.pk
    assert 'no-store' in response.headers.get('Cache-Control', '')
    assert response.headers.get('CF-Cache-Status', '').upper() not in ('HIT', 'STALE', 'UPDATING', 'REVALIDATED')
    assert not response.headers.get('Age'), 'Unexpected cached response'
    print('ACCOUNT_API_HTTP_OK', response.headers.get('CF-Cache-Status', 'no-cf-header'))
PY
```

200 chỉ xác nhận đường truyền/xác thực/summary; chưa nghiệm thu quyền cha mẹ.
Portal backend cần `CSAT_OJ_ORIGIN=https://csatoj.vn`, `CSAT_OJ_INSTANCE_ID` và
`CSAT_OJ_READ_KEY` tương ứng. Không đặt `NEXT_PUBLIC_*`. Bên Portal chuyển caller
sang hợp đồng [accounts](PORTAL_ACCOUNT_API.md), kiểm đúng con/roster từng buổi.
Chạy pilot một lớp trước khi hiển thị đại trà; đối chiếu rank lớp/toàn contest,
freeze, rejudge, bài đã giải và thu hồi quyền. Repo Portal không được sửa đợt này.

Nếu cần tắt: đổi `CSAT_PORTAL_ACCOUNTS_ENABLED = False`, restart riêng web. Route
accounts trả 404; không rollback database. Nếu deploy runner báo `STOPPED`, dừng
và đọc lỗi, không tự chạy migration hoặc restore MySQL.
