from django.conf import settings
from django.db import models


class AccountGrant(models.Model):
    profile = models.OneToOneField('judge.Profile', on_delete=models.CASCADE, related_name='csat_portal_grant')
    status = models.CharField(max_length=12, default='pending', choices=(
        ('pending', 'Chờ kết nối'), ('active', 'Đã cấp quyền cho Portal'), ('revoked', 'Đã thu hồi'),
    ))
    revision = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()
        permissions = [('manage_portal_connections', 'Can grant and revoke CSAT Portal account access')]


class ConnectionCode(models.Model):
    grant = models.ForeignKey(AccountGrant, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    revision = models.PositiveIntegerField()
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True)

    class Meta:
        default_permissions = ()


class ExchangeReceipt(models.Model):
    # There is one trusted Portal client. Key rotation does not change its identity.
    request_id = models.UUIDField(primary_key=True)
    grant = models.ForeignKey(AccountGrant, on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    fingerprint = models.CharField(max_length=64)
    identity = models.JSONField()
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        default_permissions = ()


class GrantEvent(models.Model):
    grant = models.ForeignKey(AccountGrant, on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=12)
    revision = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
