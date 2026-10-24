from django.urls import path

from judge.csat_portal.v2 import (BindingAPI, OrganizationContestsAPI, ParentBatchAPI, PracticeAPI, ResolveAPI,
                                  SessionMetricsAPI)


urlpatterns = [
    path('parent-batch/', ParentBatchAPI.as_view()),
    path('resolve/<str:kind>/', ResolveAPI.as_view()),
    path('organizations/<int:organization_id>/contests/', OrganizationContestsAPI.as_view()),
    path('bindings/<str:kind>/<uuid:portal_id>/', BindingAPI.as_view()),
    path('sessions/<uuid:session_id>/students/<uuid:student_id>/', SessionMetricsAPI.as_view()),
    path('students/<uuid:student_id>/practice/', PracticeAPI.as_view()),
]
