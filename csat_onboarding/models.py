from django.conf import settings
from django.db import models


class Welcome(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    # At most three session hashes; no chat, notification or session credentials.
    sessions = models.JSONField(default=list)
