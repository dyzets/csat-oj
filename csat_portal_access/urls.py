from django.urls import path

from csat_portal_access.api import ConnectionAPI, ExchangeAPI

urlpatterns = [
    path('exchange/', ExchangeAPI.as_view()),
    path('exchanges/<uuid:request_id>/', ConnectionAPI.as_view(section='receipt')),
    path('accounts/<int:profile_id>/', ConnectionAPI.as_view()),
]
