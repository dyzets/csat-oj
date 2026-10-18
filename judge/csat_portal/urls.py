from django.urls import path

from judge.csat_portal.api import PortalStudentAPI


urlpatterns = [
    path('students/<int:profile_id>/', PortalStudentAPI.as_view(), name='portal_student'),
    path('students/<int:profile_id>/contests/<slug:contest_key>/', PortalStudentAPI.as_view(),
         name='portal_student_contest'),
]
