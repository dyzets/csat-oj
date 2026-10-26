from django.urls import include, path

from judge.csat_portal.accounts import AccountAPI, AccountClassResultsAPI
from judge.csat_portal.v2 import (BindingAPI, OrganizationContestsAPI, ParentBatchAPI, PracticeAPI, ResolveAPI,
                                  SessionMetricsAPI)


urlpatterns = [
    path('connections/', include('csat_portal_access.urls')),
    path('accounts/resolve/', AccountAPI.as_view(section='resolve')),
    path('accounts/<int:profile_id>/', AccountAPI.as_view()),
    path('accounts/<int:profile_id>/organizations/', AccountAPI.as_view(section='organizations')),
    path('accounts/<int:profile_id>/contests/', AccountAPI.as_view(section='contests')),
    path('accounts/<int:profile_id>/contests/<slug:contest_key>/', AccountAPI.as_view(section='contests')),
    path('accounts/<int:profile_id>/class-results/', AccountClassResultsAPI.as_view()),
    path('parent-batch/', ParentBatchAPI.as_view()),
    path('resolve/<str:kind>/', ResolveAPI.as_view()),
    path('organizations/<int:organization_id>/contests/', OrganizationContestsAPI.as_view()),
    path('bindings/<str:kind>/<uuid:portal_id>/', BindingAPI.as_view()),
    path('sessions/<uuid:session_id>/students/<uuid:student_id>/', SessionMetricsAPI.as_view()),
    path('students/<uuid:student_id>/practice/', PracticeAPI.as_view()),
]
