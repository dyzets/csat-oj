"""Run theme ordering contract tests without the full OJ database."""
import sys
from pathlib import Path

import django
from django.conf import settings
from django.test.runner import DiscoverRunner


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
settings.configure(SECRET_KEY='isolated-theme-tests', INSTALLED_APPS=[])
django.setup()
sys.exit(bool(DiscoverRunner(verbosity=2).run_tests(['judge.tests.test_theme_ordering'])))
