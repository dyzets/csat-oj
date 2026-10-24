from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Welcome


@receiver(post_save, sender=get_user_model(), dispatch_uid='csat_onboarding_new_user')
def welcome_new_user(sender, instance, created, raw=False, using='default', **kwargs):
    if created and not raw and getattr(settings, 'CSAT_WELCOME_ENABLED', False):
        Welcome.objects.using(using).get_or_create(user=instance)
