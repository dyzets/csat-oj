"""Read-only release guard; never apply a migration from this command."""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


ALLOWED = frozenset({
    ('judge', '0247_portal_links'),
    ('csat_onboarding', '0001_initial'),
    ('csat_portal_access', '0001_initial'),
})


class Command(BaseCommand):
    help = 'Reject unreviewed pending migrations before a CSAT release; does not write to the database.'

    def handle(self, *args, **options):
        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
        pending = {(migration.app_label, migration.name) for migration, backwards in plan}
        if any(backwards for migration, backwards in plan) or not pending <= ALLOWED:
            raise CommandError('Unexpected migration plan. Stop and review before deploying.')
        self.stdout.write('MIGRATION_PLAN_OK ' + str(sorted(pending)))
