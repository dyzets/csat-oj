from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods

from csat_portal_access.models import AccountGrant
from csat_portal_access.services import change_grant
from judge.csat_portal.config import account_access_mode
from judge.csat_portal.errors import private_errors
from judge.csat_portal.v2 import APIError
from judge.models import Profile


def connection_access_denied(request):
    if not (request.user.is_active and request.user.is_staff and
            request.user.has_perm('csat_portal_access.manage_portal_connections')):
        return HttpResponse('Không có quyền quản lý kết nối.', status=403)
    try:
        enabled = getattr(settings, 'CSAT_PORTAL_CONNECTIONS_ENABLED', False) is True
        if not enabled or account_access_mode() != 'grants':
            return HttpResponse('Kết nối Portal chưa được bật.', status=404)
    except APIError:
        return HttpResponse('Cấu hình kết nối chưa hợp lệ.', status=503)


def secure_connection_page(response):
    # no-referrer makes browser form POSTs send Origin: null and fail CSRF.
    # same-origin keeps local forms valid without disclosing referrers to Portal.
    response['Referrer-Policy'] = 'same-origin'
    response['X-Robots-Tag'] = 'noindex, nofollow'
    response['Content-Security-Policy'] = (
        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
    )
    return response


@never_cache
@private_errors
@csrf_protect
@require_http_methods(['GET', 'POST'])
@sensitive_variables('code')
def connection(request, profile_id):
    denied = connection_access_denied(request)
    if denied is not None:
        return denied
    profile = get_object_or_404(Profile.objects.select_related('user'), pk=profile_id)
    error, code, status = None, None, 200
    if request.method == 'POST':
        try:
            raw_revision = request.POST.get('revision', '')
            revision = (int(raw_revision) if raw_revision.isascii() and raw_revision.isdigit() and
                        len(raw_revision) <= 10 else None)
            if request.POST.get('confirm') != 'yes':
                raise APIError('confirmation_required')
            _, code = change_grant(profile.pk, request.user, revision, request.POST.get('action'))
        except APIError as failure:
            status = failure.status
            error = ('Thông tin đã thay đổi. Hãy tải lại trang và kiểm tra trước khi xác nhận.'
                     if status == 409 else 'Không thể thực hiện. Kiểm tra tài khoản và ô xác nhận.')
    grant = AccountGrant.objects.filter(profile=profile).first()
    response = render(request, 'csat_portal_access/connection.html', {
        'title': 'Kết nối với CSAT Portal', 'target': profile, 'grant': grant, 'code': code, 'error': error,
    }, status=status)
    return secure_connection_page(response)
