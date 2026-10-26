from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from csat_portal_access.management.commands.check_csat_migrations import ALLOWED


class ReleaseGuardTests(SimpleTestCase):
    def run_plan(self, plan):
        with patch('csat_portal_access.management.commands.check_csat_migrations.MigrationExecutor') as executor:
            executor.return_value.migration_plan.return_value = plan
            output = StringIO()
            call_command('check_csat_migrations', stdout=output)
            executor.return_value.migrate.assert_not_called()
            return output.getvalue()

    def test_only_reviewed_additive_migrations_or_empty_plan(self):
        plan = [(SimpleNamespace(app_label=app, name=name), False) for app, name in ALLOWED]
        self.assertIn('MIGRATION_PLAN_OK', self.run_plan(plan))
        self.assertIn('MIGRATION_PLAN_OK', self.run_plan([]))

    def test_reverse_or_unreviewed_migrations_stop_release(self):
        for app, name, backwards in (('judge', '0246_remove_exam_province', False),
                                     ('csat_portal_access', '0002_unreviewed', False),
                                     ('csat_portal_access', '0001_initial', True)):
            with self.assertRaises(CommandError):
                self.run_plan([(SimpleNamespace(app_label=app, name=name), backwards)])
