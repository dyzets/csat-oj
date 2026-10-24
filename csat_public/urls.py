from django.urls import path

from .views import public_document

urlpatterns = [
    path('robots.txt', public_document, {'document': 'robots'}, name='csat_robots'),
    path('sitemap-csat.xml', public_document, {'document': 'sitemap'}, name='csat_sitemap'),
]
