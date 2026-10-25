"""Defaults for CSAT account export, without extending upstream settings."""
import os

from django.conf import settings


def accounts_enabled():
    return getattr(settings, 'CSAT_PORTAL_ACCOUNTS_ENABLED',
                   os.environ.get('CSAT_PORTAL_ACCOUNTS_ENABLED', '').lower() == 'true') is True


SHARED_COUNTER_BACKENDS = frozenset((
    'django.core.cache.backends.redis.RedisCache',
    'django.core.cache.backends.memcached.PyMemcacheCache',
    'django.core.cache.backends.memcached.PyLibMCCache',
    'django_redis.cache.RedisCache',
))
