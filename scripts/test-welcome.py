"""Isolated welcome tests; MySQL locking is additionally covered by normal CI."""
import sys
from pathlib import Path

import django
from django.conf import settings
from django.test.runner import DiscoverRunner


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
settings.configure(
    SECRET_KEY='welcome-tests-only',
    INSTALLED_APPS=[
        'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
        'csat_onboarding.apps.OnboardingConfig',
    ],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    ROOT_URLCONF='csat_onboarding.tests.urls',
    USE_TZ=True,
    ALLOWED_HOSTS=['testserver'],
    DEFAULT_AUTO_FIELD='django.db.models.AutoField',
)
django.setup()
if '--check-migrations' in sys.argv:
    from django.core.management import call_command
    call_command('makemigrations', 'csat_onboarding', check=True, dry_run=True)
else:
    sys.exit(bool(DiscoverRunner(verbosity=2).run_tests(['csat_onboarding.tests'])))
