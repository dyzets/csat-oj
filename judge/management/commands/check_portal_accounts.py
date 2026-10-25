import uuid

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError

from judge.csat_portal.accounts import configured_ids
from judge.csat_portal.config import SHARED_COUNTER_BACKENDS, accounts_enabled
from judge.csat_portal.v2 import APIError
from judge.models import Organization, Profile


class Command(BaseCommand):
    help = 'Check read-only account export configuration without printing credentials or student data.'

    def add_arguments(self, parser):
        parser.add_argument('--allow-disabled', action='store_true',
                            help='Validate configuration before enabling export.')
        parser.add_argument('--probe-cache', action='store_true',
                            help='Check the shared counter using a temporary non-student cache entry.')

    def handle(self, *args, **options):
        if not accounts_enabled() and not options['allow_disabled']:
            raise CommandError('Account export is disabled. Use --allow-disabled for preflight checks.')
        key = getattr(settings, 'CSAT_PORTAL_READ_KEY', '')
        if not isinstance(key, str) or not 32 <= len(key) <= 512:
            raise CommandError('Configure a dedicated random read key (32-512 characters).')
        if key == getattr(settings, 'CSAT_PORTAL_MANAGE_KEY', ''):
            raise CommandError('Read and manage keys must differ. Account export does not require a manage key.')
        try:
            instance = uuid.UUID(settings.CSAT_PORTAL_INSTANCE_ID)
            if instance.version != 4:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            raise CommandError('Configure a stable UUID v4 for CSAT_PORTAL_INSTANCE_ID.')
        try:
            students = configured_ids('CSAT_PORTAL_STUDENT_IDS')
            organizations = configured_ids('CSAT_PORTAL_ORGANIZATION_IDS')
        except APIError:
            raise CommandError('Account scopes must be lists/tuples of positive IDs.')
        if not students and not organizations:
            raise CommandError('Configure student IDs or organizations whose members may be exported.')
        if Profile.objects.filter(pk__in=students, user__is_active=True).count() != len(students):
            raise CommandError('Student scope includes missing or inactive accounts.')
        if Organization.objects.filter(pk__in=organizations).count() != len(organizations):
            raise CommandError('Organization scope includes missing organizations.')
        rate = getattr(settings, 'CSAT_PORTAL_V2_RATE_LIMIT', 120)
        if type(rate) is not int or rate < 1:
            raise CommandError('CSAT_PORTAL_V2_RATE_LIMIT must be a positive integer.')
        backend = settings.CACHES.get('default', {}).get('BACKEND', '')
        if backend not in SHARED_COUNTER_BACKENDS:
            raise CommandError('Production requires a shared Redis/Memcached cache for rate limiting.')
        if options['probe_cache']:
            probe = 'csat-accounts-preflight:' + uuid.uuid4().hex
            try:
                if not cache.add(probe, 1, timeout=30) or cache.incr(probe) != 2:
                    raise ValueError
                cache.delete(probe)
            except Exception:
                raise CommandError('Shared cache counter unavailable; verify the cache service/configuration.')
        self.stdout.write(self.style.SUCCESS(
            'Account export configuration valid. '
            'Verify parent permissions, HTTPS, cache bypass and real metrics separately.',
        ))
