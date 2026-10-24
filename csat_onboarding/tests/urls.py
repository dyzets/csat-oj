from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import include, path


def csrf(request):
    return JsonResponse({'token': get_token(request)})


urlpatterns = [
    path('csat/welcome/', include('csat_onboarding.urls')),
    path('test-csrf/', csrf),
]
