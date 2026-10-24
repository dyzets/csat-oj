from django.apps import AppConfig


class OnboardingConfig(AppConfig):
    name = 'csat_onboarding'
    verbose_name = 'CSAT Chào mừng'
    default_auto_field = 'django.db.models.AutoField'

    def ready(self):
        from . import signals  # noqa: F401
