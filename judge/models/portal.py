"""Integration metadata only; never changes membership or judge results."""
from django.db import models


class PortalLink(models.Model):
    kind = models.CharField(max_length=8, choices=[('student', 'Student'), ('class', 'Class'), ('session', 'Session')])
    portal_id = models.UUIDField()
    revision = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=True)
    payload = models.JSONField(default=dict)
    # Nullable unique slots work on MySQL, unlike conditional unique constraints.
    active_profile = models.OneToOneField(
        'Profile', null=True, blank=True, on_delete=models.PROTECT, related_name='+',
    )
    active_organization = models.OneToOneField(
        'Organization', null=True, blank=True, on_delete=models.PROTECT, related_name='+',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['kind', 'portal_id'], name='portal_link_identity')]


class PortalLinkEvent(models.Model):
    link = models.ForeignKey(PortalLink, on_delete=models.PROTECT, related_name='events')
    revision = models.PositiveIntegerField()
    request_id = models.UUIDField(unique=True)
    request_hash = models.CharField(max_length=64)
    actor_id = models.UUIDField()
    reason = models.CharField(max_length=500)
    payload = models.JSONField()
    active = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['link', 'revision'], name='portal_link_event_revision')]
