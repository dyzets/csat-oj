from django.urls import path

from csat_portal_access.directory import directory
from csat_portal_access.views import connection

urlpatterns = [
    path('', directory, name='csat_portal_directory'),
    path('<int:profile_id>/', connection, name='csat_portal_connection'),
]
