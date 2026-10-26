"""Staff-only member directory; no analytics or native leaderboard changes."""
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Prefetch
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods

from csat_portal_access.models import ConnectionCode
from csat_portal_access.services import change_grant
from csat_portal_access.views import connection_access_denied, secure_connection_page
from judge.csat_portal.errors import private_errors
from judge.csat_portal.v2 import APIError
from judge.models import Organization, Profile


SORTS = {'rating': '-rating', 'points': '-performance_points', 'problems': '-problem_count',
         'username': 'user__username'}


@never_cache
@private_errors
@csrf_protect
@require_http_methods(['GET', 'POST'])
@sensitive_variables('code')
def directory(request):
    denied = connection_access_denied(request)
    if denied is not None:
        return denied
    error, code, target, confirmation, notice, status = None, None, None, None, None, 200
    if request.method == 'POST':
        try:
            raw_id, raw_revision = request.POST.get('profile_id', ''), request.POST.get('revision', '')
            if not all(value.isascii() and value.isdigit() and len(value) <= 10
                       for value in (raw_id, raw_revision)):
                raise APIError('invalid_request')
            target = get_object_or_404(Profile.objects.select_related('user', 'csat_portal_grant'), pk=int(raw_id))
            revision, action = int(raw_revision), request.POST.get('action')
            grant = getattr(target, 'csat_portal_grant', None)
            if revision != (grant.revision if grant else 0):
                raise APIError('revision_conflict', 409)
            if action == 'revoke' and request.POST.get('confirm') != 'yes':
                if grant is None or grant.status == 'revoked':
                    raise APIError('revision_conflict', 409)
                confirmation = revision
            else:
                _, code = change_grant(target.pk, request.user, revision, action, allow_active_issue=False)
                if action == 'revoke':
                    notice = ('Đã huỷ kết nối của %s. Portal không còn được đọc dữ liệu tài khoản này.'
                              % target.user.username)
        except APIError as failure:
            status = failure.status
            error = ('Trạng thái đã thay đổi hoặc tài khoản đã kết nối. '
                     'Hãy kiểm tra bảng bên dưới trước khi thao tác lại.'
                     if status == 409 else 'Không thể thực hiện. Kiểm tra tài khoản hoặc tải lại danh sách.')

    query = request.GET.get('q', '').strip()[:150]
    sort = request.GET.get('sort', 'rating')
    if sort not in SORTS:
        sort = 'rating'
    available_code = ConnectionCode.objects.filter(
        grant__profile_id=OuterRef('pk'), revision=OuterRef('csat_portal_grant__revision'),
        consumed_at__isnull=True, expires_at__gt=timezone.now(),
    )
    profiles = (Profile.objects.select_related('user', 'csat_portal_grant')
                .only('user__username', 'user__first_name', 'user__is_active', 'rating', 'performance_points',
                      'problem_count', 'csat_portal_grant__status', 'csat_portal_grant__revision')
                .prefetch_related(Prefetch('organizations', queryset=Organization.objects.only('id', 'name', 'slug')))
                .annotate(has_live_code=Exists(available_code)).order_by(SORTS[sort], 'id'))
    if query:
        profiles = profiles.filter(user__username__icontains=query)
    page = Paginator(profiles, 50).get_page(request.GET.get('page'))
    response = render(request, 'csat_portal_access/directory.html', {
        'title': 'Kết nối Portal', 'members': page, 'query': query, 'sort': sort,
        'page_query': urlencode({'q': query, 'sort': sort}),
        'error': error, 'code': code, 'target': target, 'confirmation': confirmation, 'notice': notice,
    }, status=status)
    return secure_connection_page(response)
