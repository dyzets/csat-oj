"""Order CSAT theme writes without changing the legacy theme form contract."""
from functools import wraps
from uuid import UUID

from django.core.cache import cache
from django.db import transaction
from django.http import JsonResponse


def ordered_theme(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        account = str(request.user.pk) if request.user.is_authenticated else 'guest'
        if request.POST.get('theme_account', account) != account:
            return JsonResponse({'error': 'Account changed; reload this page'}, status=403)
        client = request.POST.get('theme_client')
        revision = request.POST.get('theme_revision')
        if client is None and revision is None:
            response = view(request, *args, **kwargs)
            response['Cache-Control'] = 'private, no-store'
            return response
        try:
            client = str(UUID(client))
            revision = int(revision)
            if not 0 < revision < 2 ** 53:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            return JsonResponse({'error': 'Invalid theme revision'}, status=400)

        key = 'csat:theme:%s:%s' % (account, client)

        def save():
            latest = cache.get(key)
            if latest and revision < latest['revision']:
                return JsonResponse({'theme': latest['theme'], 'stale': True})
            response = view(request, *args, **kwargs)
            if response.status_code < 400:
                cache.set(key, {'revision': revision, 'theme': request.POST.get('theme', 'light')}, 86400 * 30)
            return response

        if request.user.is_authenticated:
            # All workers serialize against the actual profile row, including keepalive
            # requests whose originating browser page has already been destroyed.
            with transaction.atomic():
                type(request.profile).objects.select_for_update().get(pk=request.profile.pk)
                response = save()
        else:
            # Guest writes only set cookies; a shared cache prevents concurrent responses
            # from accepting an older revision. Busy callers retry the latest choice.
            lock = key + ':lock'
            if not cache.add(lock, True, 30):
                response = JsonResponse({'error': 'Theme save in progress'}, status=409)
            else:
                try:
                    response = save()
                finally:
                    cache.delete(lock)
        response['Cache-Control'] = 'private, no-store'
        return response
    return wrapper
