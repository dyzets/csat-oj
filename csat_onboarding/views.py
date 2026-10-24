from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Welcome


@never_cache
@require_POST
def claim(request):
    if not getattr(settings, 'CSAT_WELCOME_ENABLED', False):
        return JsonResponse({'show': False}, status=404)
    if not request.user.is_authenticated or not request.session.session_key:
        return JsonResponse({'show': False}, status=401)
    session = salted_hmac('csat-welcome', request.session.session_key).hexdigest()
    with transaction.atomic():
        notice = Welcome.objects.select_for_update().filter(user=request.user).first()
        # Do not backfill existing accounts or repeat within a login session.
        show = bool(notice and len(notice.sessions) < 3 and session not in notice.sessions)
        if show:
            notice.sessions.append(session)
            notice.save(update_fields=['sessions'])
    return JsonResponse({'show': show})
