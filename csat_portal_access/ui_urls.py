from django.urls import path

from csat_portal_access.views import connection

urlpatterns = [path('<int:profile_id>/', connection, name='csat_portal_connection')]
