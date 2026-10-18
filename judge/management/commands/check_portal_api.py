from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from judge.models import Contest, Profile


class Command(BaseCommand):
    help = 'Check Portal export configuration and scope IDs without printing credentials or student data.'

    def handle(self, *args, **options):
        if not settings.CSAT_PORTAL_API_ENABLED:
            raise CommandError('CSAT Portal API is disabled.')
        key = settings.CSAT_PORTAL_API_KEY
        if not isinstance(key, str) or not 32 <= len(key) <= 512:
            raise CommandError('Configure a dedicated random Portal API key (32-512 characters).')
        try:
            students = {int(value) for value in settings.CSAT_PORTAL_STUDENT_IDS}
        except (ValueError, TypeError):
            raise CommandError('Student scope must contain numeric Profile IDs.')
        if not students or min(students) <= 0:
            raise CommandError('Configure a nonempty list of verified student Profile IDs.')
        if Profile.objects.filter(pk__in=students, user__is_active=True).count() != len(students):
            raise CommandError('Student scope includes missing or inactive accounts.')
        contests = set(settings.CSAT_PORTAL_CONTEST_KEYS)
        if Contest.objects.filter(key__in=contests).count() != len(contests):
            raise CommandError('Contest scope includes unknown keys.')
        backend = settings.CACHES['default']['BACKEND']
        if 'locmem' in backend or 'dummy' in backend:
            raise CommandError('Production requires a shared cache for the Portal API rate limit.')
        self.stdout.write(self.style.SUCCESS(
            'Portal export configured: %d students, %d contests. Verify Portal parent/student authorization separately.'
            % (len(students), len(contests)),
        ))
