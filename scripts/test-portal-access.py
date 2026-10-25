"""Run the Portal HTTP access tests with Django only; no application DB required."""
import sys
from pathlib import Path

import django
from django.conf import settings
from django.test.runner import DiscoverRunner


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
settings.configure(
    SECRET_KEY='isolated-tests-only',
    INSTALLED_APPS=[],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    USE_TZ=True,
)
django.setup()
sys.exit(bool(DiscoverRunner(verbosity=2).run_tests([
    'judge.tests.test_portal_api', 'judge.tests.test_portal_v2_access', 'judge.tests.test_portal_accounts_access',
])))
