from django.http import HttpResponse
from django.urls import include, path

urlpatterns = [
    path('user/<str:username>', lambda request, username: HttpResponse('profile'), name='user_page'),
    path('connections/', include('csat_portal_access.ui_urls')),
]
