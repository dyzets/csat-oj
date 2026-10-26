from django.apps import AppConfig
from django.conf import settings


class PortalAccessConfig(AppConfig):
    name = 'csat_portal_access'
    verbose_name = 'CSAT Portal access'
    default_auto_field = 'django.db.models.AutoField'

    def ready(self):
        from django_jinja import library

        library.global_function('csat_portal_connections_enabled', lambda: (
            getattr(settings, 'CSAT_PORTAL_CONNECTIONS_ENABLED', False) is True and
            getattr(settings, 'CSAT_PORTAL_ACCOUNT_ACCESS_MODE', 'scopes') == 'grants'
        ))
