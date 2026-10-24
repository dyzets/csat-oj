from django.urls import path

from .views import claim


app_name = 'csat_onboarding'
urlpatterns = [path('claim/', claim, name='claim')]
