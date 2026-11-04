import json
from datetime import datetime, timezone as datetime_timezone
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from judge.csat_portal.accounts import scoreboard_state
from judge.models import Contest, ContestParticipation, ContestProblem, ContestSubmission, Language, Organization, \
    PortalLink, Rating, Submission
from judge.models.tests.util import create_contest, create_problem, create_user


@override_settings(
    ROOT_URLCONF='judge.csat_portal.urls_v2', MIDDLEWARE=(), CSAT_PORTAL_V2_ENABLED=False,
    CSAT_PORTAL_ACCOUNTS_ENABLED=True, CSAT_PORTAL_INSTANCE_ID='20000000-0000-4000-8000-000000000001',
    CSAT_PORTAL_READ_KEY='read-test-' + 'r' * 32, CSAT_PORTAL_MANAGE_KEY='', CSAT_PORTAL_V2_RATE_LIMIT=120,
    CSAT_PORTAL_STUDENT_IDS=(), CSAT_PORTAL_ORGANIZATION_IDS=(),
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
)
class PortalAccountTests(TestCase):
    def setUp(self):
        cache.clear()
        self.student = create_user('account_student').profile
        self.peer = create_user('account_peer').profile
        self.outside = create_user('account_outside').profile
        self.org = Organization.objects.create(name='CSAT class', slug='csat-class')
        self.other_org = Organization.objects.create(name='Other private class', slug='other-class')
        self.student.organizations.add(self.org, self.other_org)
        self.peer.organizations.add(self.org)
        scope = override_settings(CSAT_PORTAL_ORGANIZATION_IDS=(self.org.pk,))
        scope.enable()
        self.addCleanup(scope.disable)
        self.language = Language.get_default_language()
        self.public = create_problem('account_public', is_public=True)
        self.private = create_problem('account_private', is_public=True, is_organization_private=True,
                                      organization=self.other_org)
        self.hidden = create_problem('account_hidden', is_public=False)
        self.contest = create_contest(
            'account_contest', organization=self.other_org, is_organization_private=True,
            is_visible=True, format_name='icpc', start_time=timezone.now() - timezone.timedelta(hours=2),
            end_time=timezone.now() + timezone.timedelta(hours=1),
            scoreboard_visibility=Contest.SCOREBOARD_VISIBLE,
        )
        self.problem = ContestProblem.objects.create(contest=self.contest, problem=self.hidden, order=0, points=100)
        self.part = ContestParticipation.objects.create(
            contest=self.contest, user=self.student, score=50, cumtime=20, frozen_score=10,
        )
        self.headers = {'HTTP_X_CSAT_PORTAL_KEY': 'read-test-' + 'r' * 32,
                        'HTTP_X_CSAT_OJ_INSTANCE': '20000000-0000-4000-8000-000000000001'}
        self.base = '/accounts/%d/' % self.student.pk

    def get(self, path='', params=None):
        response = self.client.get(self.base + path, params or {}, **self.headers)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()['data']

    def submit(self, problem=None, participation=None, **kwargs):
        values = {'problem': problem or self.public, 'user': self.student, 'language': self.language,
                  'status': 'D', 'result': 'AC', 'points': 100}
        if participation:
            values.update(problem=self.hidden, contest_object=participation.contest)
        values.update(kwargs)
        submission = Submission.objects.create(**values)
        if participation:
            ContestSubmission.objects.create(submission=submission, participation=participation,
                                             problem=self.problem, points=100)
        return submission

    def class_results(self, **changes):
        body = {'contest_ids': [self.contest.pk], 'roster_profile_ids': [self.student.pk, self.peer.pk],
                'roster_complete': True}
        body.update(changes)
        return self.client.post(self.base + 'class-results/', body, content_type='application/json', **self.headers)

    def test_read_only_without_bindings_or_manage_key(self):
        with CaptureQueriesContext(connection) as queries:
            result = self.get()
        self.assertEqual(result['account']['username'], self.student.user.username)
        self.assertEqual(PortalLink.objects.count(), 0)
        writes = [query for query in queries
                  if query['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))]
        self.assertEqual(writes, [])
        self.assertEqual(self.client.put('/bindings/student/20000000-0000-4000-8000-000000000001/',
                                         **self.headers).status_code, 404)

    def test_account_scope_is_not_a_content_organization_filter(self):
        self.submit(problem=self.private)
        data = self.get()
        self.assertEqual(data['learning']['practice']['solved_count'], 1)
        self.assertEqual(data['learning']['public_practice']['solved_count'], 0)
        self.assertEqual(data['counts']['organizations'], 2)
        self.assertEqual(len(self.get('organizations/')['items']), 2)
        self.assertEqual(len(self.get('contests/')['items']), 1)

    def test_attempted_solved_and_submission_counts_are_distinct(self):
        self.submit()
        self.submit()
        self.submit(problem=self.private, status='G', result=None)
        self.submit(problem=self.private, is_pretested=True)
        self.submit(problem=self.hidden)
        self.submit(user=self.peer)
        data = self.get()['learning']
        self.assertEqual(data['practice']['submission_count'], 4)
        self.assertEqual(data['practice']['attempted_count'], 2)
        self.assertEqual(data['practice']['solved_count'], 1)
        self.submit(participation=self.part)
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 2)

    def test_private_permission_revocation_and_inactive_account(self):
        self.submit(problem=self.private)
        self.submit(participation=self.part)
        self.student.organizations.remove(self.other_org)
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 0)
        self.assertEqual(self.get('contests/')['items'], [])
        self.student.user.is_active = False
        self.student.user.save(update_fields=['is_active'])
        self.assertEqual(self.client.get(self.base, **self.headers).status_code, 404)

    def test_explicit_private_invitation_and_problem_authorship(self):
        self.student.organizations.remove(self.other_org)
        self.contest.is_organization_private = False
        self.contest.is_private = True
        self.contest.save()
        self.contest.private_contestants.add(self.student)
        self.hidden.authors.add(self.student)
        self.submit(problem=self.hidden)
        self.assertEqual(self.get()['learning']['practice']['solved_count'], 1)
        self.assertEqual(len(self.get('contests/')['items']), 1)
        self.contest.private_contestants.clear()
        self.hidden.authors.clear()
        self.assertEqual(self.get()['learning']['practice']['solved_count'], 0)
        self.assertEqual(self.get('contests/')['items'], [])

    def test_empty_scope_denies_and_explicit_profile_scope_allows(self):
        with override_settings(CSAT_PORTAL_ORGANIZATION_IDS=()):
            self.assertEqual(self.client.get(self.base, **self.headers).status_code, 404)
            with override_settings(CSAT_PORTAL_STUDENT_IDS=(self.student.pk,)):
                self.assertEqual(self.client.get(self.base, **self.headers).status_code, 200)
        self.assertEqual(self.client.get('/accounts/%d/' % self.outside.pk, **self.headers).status_code, 404)

    def test_rename_uses_stable_id_and_resolve_requires_exact_username(self):
        self.student.user.username = 'renamed_account'
        self.student.user.save(update_fields=['username'])
        self.assertEqual(self.get()['account']['username'], 'renamed_account')
        for username, status in (('renamed_account', 200), ('account_student', 404), ('RENAMED_ACCOUNT', 404),
                                 ('account_outside', 404)):
            response = self.client.get('/accounts/resolve/', {'username': username}, **self.headers)
            self.assertEqual(response.status_code, status)
            if status == 200:
                self.assertEqual(response.json()['data']['profile_id'], self.student.pk)

    def test_pagination_binds_cursor_to_account_and_filters(self):
        result = self.get('organizations/', {'limit': 1})
        self.assertIsNotNone(result['next_cursor'])
        next_page = self.get('organizations/', {'limit': 1, 'cursor': result['next_cursor']})
        self.assertIsNone(next_page['next_cursor'])
        self.assertNotEqual(result['items'][0], next_page['items'][0])
        for path in ('contests/',):
            self.assertEqual(self.client.get(self.base + path, {'cursor': result['next_cursor']},
                                             **self.headers).status_code, 422)
        self.assertEqual(self.client.get('/accounts/%d/organizations/' % self.peer.pk,
                                         {'cursor': result['next_cursor']}, **self.headers).status_code, 422)
        self.assertEqual(self.client.get(self.base + 'organizations/', {'cursor': 'tampered'},
                                         **self.headers).status_code, 422)

    def test_live_ranks_ties_virtual_disqualification_and_class_roster(self):
        peer = ContestParticipation.objects.create(contest=self.contest, user=self.peer, score=50, cumtime=20)
        outside = ContestParticipation.objects.create(contest=self.contest, user=self.outside, score=90)
        ContestParticipation.objects.create(contest=self.contest, user=self.student, score=1000, virtual=1)
        data = self.class_results().json()['data']
        metrics = data['contests'][0]['metrics']
        self.assertEqual((metrics['contest_rank'], metrics['contest_participants']), (2, 3))
        self.assertEqual((metrics['class_rank'], metrics['class_participants']), (1, 2))
        ContestParticipation.objects.filter(pk=outside.pk).update(is_disqualified=True)
        self.assertEqual(self.class_results().json()['data']['contests'][0]['metrics']['contest_rank'], 1)
        ContestParticipation.objects.filter(pk=peer.pk).update(tiebreaker=-1)
        self.assertEqual(self.class_results().json()['data']['contests'][0]['metrics']['class_rank'], 2)
        virtual = self.get('contests/', {'mode': 'virtual'})['items'][0]
        self.assertIsNone(virtual['metrics']['contest_rank'])
        self.assertEqual(virtual['metrics']['score'], 1000)

    def test_incomplete_roster_withholds_only_class_rank(self):
        for changes in ({'roster_complete': False}, {'roster_profile_ids': [self.student.pk, self.outside.pk]}):
            data = self.class_results(**changes).json()['data']
            self.assertFalse(data['roster_complete'])
            self.assertIsNone(data['contests'][0]['metrics']['class_rank'])
            self.assertEqual(data['contests'][0]['metrics']['contest_rank'], 1)
        self.assertEqual(self.class_results(roster_profile_ids=[self.peer.pk]).status_code, 422)
        self.assertEqual(self.class_results(roster_profile_ids=[self.student.pk] * 2).status_code, 422)

    def test_frozen_scores_and_hidden_board_cannot_leak_through_totals(self):
        self.submit(participation=self.part)
        self.contest.frozen_last_minutes = 120
        self.contest.save()
        row = self.get('contests/')['items'][0]
        self.assertEqual(row['status'], 'frozen')
        self.assertEqual(row['metrics']['score'], 10)
        self.assertIsNone(row['metrics']['solved_count'])
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 0)
        self.assertEqual(self.get()['learning']['learning_total']['status'], 'limited')
        self.assertEqual(self.class_results().json()['data']['totals']['status'], 'limited')
        self.contest.scoreboard_visibility = Contest.SCOREBOARD_HIDDEN
        self.contest.save()
        self.assertIsNone(self.get('contests/')['items'][0]['metrics'])
        self.student.user.is_superuser = True
        self.student.user.save(update_fields=['is_superuser'])
        self.assertIsNone(self.get('contests/')['items'][0]['metrics'])
        self.contest.scoreboard_visibility = Contest.SCOREBOARD_VISIBLE
        self.contest.frozen_last_minutes = 0
        self.contest.save()
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 1)

    def test_after_participation_scoreboard_for_completed_student(self):
        self.contest.time_limit = timezone.timedelta(minutes=10)
        self.contest.scoreboard_visibility = Contest.SCOREBOARD_AFTER_PARTICIPATION
        self.contest.save()
        self.assertEqual(self.get('contests/')['items'][0]['status'], 'withheld')
        ContestParticipation.objects.filter(pk=self.part.pk).update(
            real_start=timezone.now() - timezone.timedelta(hours=1),
        )
        self.assertEqual(self.get('contests/')['items'][0]['status'], 'available')

    def test_registered_spectating_disqualified_not_zero_rank(self):
        epoch = datetime(1970, 1, 1, tzinfo=datetime_timezone.utc)
        ContestParticipation.objects.filter(pk=self.part.pk).update(real_start=epoch)
        row = self.get('contests/')['items'][0]
        self.assertEqual(row['participation']['state'], 'registered')
        self.assertIsNone(row['metrics'])
        self.assertEqual(self.get()['counts']['live_contests'], 0)
        self.assertEqual(self.get()['counts']['registered_contests'], 1)
        ContestParticipation.objects.filter(pk=self.part.pk).update(real_start=timezone.now(), is_disqualified=True)
        self.assertEqual(self.get('contests/')['items'][0]['participation']['state'], 'disqualified')
        self.assertIsNone(self.get('contests/')['items'][0]['metrics'])
        ContestParticipation.objects.create(contest=self.contest, user=self.student, virtual=-1)
        self.assertIsNone(self.get('contests/', {'mode': 'spectate'})['items'][0]['metrics'])

    def test_rejudge_pretests_deleted_problems_and_history_rating(self):
        submission = self.submit(participation=self.part)
        Rating.objects.create(user=self.student, contest=self.contest, participation=self.part, rank=1,
                              rating=1400, mean=1400, performance=1400, last_rated=timezone.now())
        row = self.get('contests/%s/' % self.contest.key)['items'][0]
        self.assertEqual(row['rating']['value'], 1400)
        self.assertEqual(row['metrics']['solved_count'], 1)
        Submission.objects.filter(pk=submission.pk).update(result='WA')
        self.assertEqual(self.get('contests/')['items'][0]['metrics']['solved_count'], 0)
        Submission.objects.filter(pk=submission.pk).update(result='AC')
        ContestSubmission.objects.filter(submission=submission).update(is_pretest=True)
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 0)
        self.hidden.deleted_at = timezone.now()
        self.hidden.save(update_fields=['deleted_at'])
        self.assertEqual(self.get('contests/')['items'][0]['metrics']['submission_count'], 0)

    def test_class_totals_deduplicate_problems_across_contests(self):
        self.submit(participation=self.part)
        other = create_contest('second_account_contest', is_visible=True)
        problem = ContestProblem.objects.create(contest=other, problem=self.hidden, order=0, points=100)
        part = ContestParticipation.objects.create(contest=other, user=self.student)
        submission = self.submit(problem=self.hidden, contest_object=other)
        ContestSubmission.objects.create(submission=submission, participation=part, problem=problem)
        response = self.class_results(contest_ids=[self.contest.pk, other.pk])
        self.assertEqual(response.status_code, 200, response.content)
        totals = response.json()['data']['totals']
        self.assertEqual((totals['submission_count'], totals['attempted_count'], totals['solved_count']), (2, 1, 1))
        self.assertEqual(totals['assigned_count'], 1)
        self.assertEqual(self.get()['learning']['learning_total']['solved_count'], 1)

    def test_invalid_filters_and_payload_are_json_errors(self):
        for params in ({'limit': 0}, {'limit': 101}, {'mode': 'wrong'}, {'from': '2026-10-01'},
                       {'until': 'bad'}, {'from': '2026-10-02T00:00:00Z', 'until': '2026-10-01T00:00:00Z'}):
            response = self.client.get(self.base + 'contests/', params, **self.headers)
            self.assertEqual(response.status_code, 422)
        for body in ('not json', '[]', json.dumps({'roster_complete': 'true'})):
            response = self.client.post(self.base + 'class-results/', body,
                                        content_type='application/json', **self.headers)
            self.assertEqual(response.status_code, 422)

    def test_dates_use_offsets_and_half_open_bounds(self):
        submission = self.submit()
        Submission.objects.filter(pk=submission.pk).update(date=datetime(2026, 10, 25, tzinfo=datetime_timezone.utc))
        self.assertEqual(self.get('', {'from': '2026-10-25T07:00:00+07:00'})['learning']['practice']['solved_count'], 1)
        data = self.get('', {'until': '2026-10-25T07:00:00+07:00'})
        self.assertEqual(data['learning']['practice']['solved_count'], 0)

    def test_profile_ranks_and_no_contact_secrets(self):
        self.student.is_unlisted = True
        self.student.save(update_fields=['is_unlisted'])
        data = self.get()
        self.assertIsNone(data['site']['performance_rank'])
        self.assertIsNone(data['site']['rating_rank'])
        response = self.client.get(self.base, **self.headers)
        for field in ('email', 'phone_number', 'password', 'access_code', 'ip_auth', 'totp_key', 'api_token'):
            self.assertNotIn('"%s"' % field, response.content.decode())
        self.assertIn('no-store', response['Cache-Control'])

    def test_configuration_check_has_no_secrets_and_rejects_unsafe_cache(self):
        with self.assertRaisesMessage(CommandError, 'shared Redis/Memcached'):
            call_command('check_portal_accounts', stdout=StringIO())
        shared = {'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache',
                              'LOCATION': 'redis://127.0.0.1:6379/15'}}
        with override_settings(CACHES=shared):
            output = StringIO()
            call_command('check_portal_accounts', stdout=output)
            self.assertIn('configuration valid', output.getvalue())
            self.assertNotIn(self.headers['HTTP_X_CSAT_PORTAL_KEY'], output.getvalue())
            self.assertNotIn(self.student.user.username, output.getvalue())
            with patch('judge.management.commands.check_portal_accounts.cache') as counter:
                counter.add.return_value = True
                counter.incr.return_value = 2
                call_command('check_portal_accounts', '--probe-cache', stdout=StringIO())
                counter.delete.assert_called_once()
                counter.incr.side_effect = RuntimeError('cache unavailable')
                with self.assertRaisesMessage(CommandError, 'counter unavailable'):
                    call_command('check_portal_accounts', '--probe-cache', stdout=StringIO())
            with override_settings(CSAT_PORTAL_ACCOUNTS_ENABLED=False):
                with self.assertRaisesMessage(CommandError, 'disabled'):
                    call_command('check_portal_accounts', stdout=StringIO())
                call_command('check_portal_accounts', '--allow-disabled', stdout=StringIO())

    def test_configuration_check_rejects_missing_ids_and_invalid_rate(self):
        for changes in ({'CSAT_PORTAL_STUDENT_IDS': (999999999,)},
                        {'CSAT_PORTAL_ORGANIZATION_IDS': (999999999,)},
                        {'CSAT_PORTAL_ORGANIZATION_IDS': ()},
                        {'CSAT_PORTAL_V2_RATE_LIMIT': 0}):
            with override_settings(**changes), self.assertRaises(CommandError):
                call_command('check_portal_accounts', stdout=StringIO())

    def test_configuration_check_rejects_non_atomic_counter_backends(self):
        for backend in ('django.core.cache.backends.filebased.FileBasedCache',
                        'django.core.cache.backends.db.DatabaseCache'):
            with override_settings(CACHES={'default': {'BACKEND': backend}}):
                with self.assertRaisesMessage(CommandError, 'shared Redis/Memcached'):
                    call_command('check_portal_accounts', stdout=StringIO())

    def test_summary_reads_each_contest_once_without_loading_virtual_payloads(self):
        for index in range(1, 31):
            ContestParticipation.objects.create(
                contest=self.contest, user=self.student, virtual=index, format_data={'large': 'x' * 10000},
            )
        self.submit(participation=self.part)
        with patch('judge.csat_portal.accounts.scoreboard_state', wraps=scoreboard_state) as board:
            with CaptureQueriesContext(connection) as queries:
                data = self.get()
        self.assertEqual(board.call_count, 1)
        self.assertEqual(data['learning']['learning_total']['solved_count'], 1)
        self.assertEqual(data['counts']['virtual_participations'], 30)
        self.assertFalse(any('format_data' in query['sql'] for query in queries))

    def test_class_batch_cannot_read_an_inaccessible_contest(self):
        hidden = create_contest('inaccessible_account_contest', is_visible=True, is_private=True)
        response = self.class_results(contest_ids=[self.contest.pk, hidden.pk])
        self.assertEqual(response.status_code, 404)
        self.assertNotIn(hidden.name, response.content.decode())

    def test_site_ranks_match_points_and_rating_order(self):
        self.student.rating = 1200
        self.student.performance_points = 100
        self.student.save(update_fields=['rating', 'performance_points'])
        self.peer.rating = 1300
        self.peer.performance_points = 90
        self.peer.save(update_fields=['rating', 'performance_points'])
        site = self.get()['site']
        self.assertEqual((site['performance_rank'], site['rating_rank']), (1, 2))
        self.peer.is_unlisted = True
        self.peer.save(update_fields=['is_unlisted'])
        self.assertEqual(self.get()['site']['rating_rank'], 1)

    def test_ranking_query_count_does_not_grow_with_peer_count(self):
        with CaptureQueriesContext(connection) as initial:
            self.get('contests/')
        for index in range(30):
            peer = create_user('account_load_peer_%d' % index).profile
            ContestParticipation.objects.create(contest=self.contest, user=peer, score=100)
        with CaptureQueriesContext(connection) as expanded:
            row = self.get('contests/')['items'][0]
        self.assertEqual(row['metrics']['contest_rank'], 31)
        self.assertEqual(len(initial), len(expanded))
        self.assertLessEqual(len(expanded), 12)

    def test_contest_cursor_ignores_new_rows_and_rechecks_permissions(self):
        ContestParticipation.objects.create(contest=self.contest, user=self.student, virtual=1)
        first = self.get('contests/', {'limit': 1})
        newer = ContestParticipation.objects.create(contest=self.contest, user=self.student, virtual=2)
        second = self.get('contests/', {'limit': 1, 'cursor': first['next_cursor']})
        self.assertEqual(second['items'][0]['participation']['participation_id'], self.part.pk)
        self.assertNotEqual(second['items'][0]['participation']['participation_id'], newer.pk)
        self.student.organizations.remove(self.other_org)
        self.assertEqual(self.get('contests/', {'cursor': first['next_cursor']})['items'], [])

    def test_activity_vietnam_midnight_leap_day_and_rejudge(self):
        params = {'from': '2024-02-28T00:00:00+07:00', 'until': '2024-03-02T00:00:00+07:00'}
        before = self.submit()
        after = self.submit(result='WA')
        excluded = self.submit()
        Submission.objects.filter(pk=before.pk).update(date=datetime.fromisoformat('2024-02-28T16:59:59+00:00'))
        Submission.objects.filter(pk=after.pk).update(date=datetime.fromisoformat('2024-02-28T17:00:00+00:00'))
        Submission.objects.filter(pk=excluded.pk).update(date=datetime.fromisoformat('2024-03-01T17:00:00+00:00'))
        data = self.get(params=params)
        activity = data['activity']
        self.assertEqual(activity['timezone'], 'Asia/Ho_Chi_Minh')
        self.assertEqual(activity['metric'], 'submission_count')
        self.assertEqual(activity['days'], [
            {'date': '2024-02-28', 'submission_count': 1},
            {'date': '2024-02-29', 'submission_count': 1},
            {'date': '2024-03-01', 'submission_count': 0},
        ])
        self.assertEqual((activity['total_submissions'], activity['active_days']), (2, 2))
        self.assertEqual(data['learning']['learning_total']['attempted_count'], 1)
        Submission.objects.filter(pk=after.pk).update(result='AC')
        self.assertEqual(self.get(params=params)['activity'], activity)

    def test_activity_empty_default_year_and_bounded_ranges(self):
        self.contest.delete()
        fixed_now = datetime(2024, 3, 1, 12, tzinfo=datetime_timezone.utc)
        with patch('judge.csat_portal.activity.timezone.now', return_value=fixed_now):
            activity = self.get()['activity']
            self.assertEqual((activity['start_date'], activity['end_date']), ('2023-03-02', '2024-03-01'))
            self.assertEqual(len(activity['days']), 366)
            self.assertEqual(activity['available_years'], [2024])
            self.assertEqual(activity['total_submissions'], 0)
            current = self.get(params={'from': '2024-01-01T00:00:00+07:00',
                                       'until': '2025-01-01T00:00:00+07:00'})['activity']
            self.assertEqual((len(current['days']), current['end_date']), (61, '2024-03-01'))
        leap = self.get(params={'from': '2024-01-01T00:00:00+07:00',
                                'until': '2025-01-01T00:00:00+07:00'})['activity']
        self.assertEqual(len(leap['days']), 366)
        for params in ({'from': '2000-01-01T00:00:00+07:00'},
                       {'from': '2024-01-01T12:00:00+07:00', 'until': '2024-01-02T00:00:00+07:00'},
                       {'from': '2099-01-01T00:00:00+07:00'}):
            activity = self.get(params=params)['activity']
            self.assertEqual(activity['status'], 'unavailable')
            self.assertEqual(activity['days'], [])
            self.assertIsNone(activity['total_submissions'])
            self.assertLessEqual(activity['start_date'], activity['end_date'])

    def test_activity_does_not_reveal_hidden_dates_or_years(self):
        self.submit(problem=self.private)
        hidden = self.submit(problem=self.hidden)
        Submission.objects.filter(pk=hidden.pk).update(date=datetime(2001, 1, 1, tzinfo=datetime_timezone.utc))
        self.assertNotIn(2001, self.get()['activity']['available_years'])
        self.assertEqual(self.get()['activity']['total_submissions'], 1)
        self.student.organizations.remove(self.other_org)
        self.assertEqual(self.get()['activity']['total_submissions'], 0)
        self.student.organizations.add(self.other_org)
        for frozen, visibility in ((120, Contest.SCOREBOARD_VISIBLE), (0, Contest.SCOREBOARD_HIDDEN)):
            self.contest.frozen_last_minutes = frozen
            self.contest.scoreboard_visibility = visibility
            self.contest.save()
            before = self.get()['activity']
            secret = self.submit(participation=self.part)
            Submission.objects.filter(pk=secret.pk).update(date=datetime(2002, 1, 1, tzinfo=datetime_timezone.utc))
            after = self.get()['activity']
            self.assertEqual(before, after)
            self.assertEqual(after['status'], 'limited')
            self.assertTrue(all(day['submission_count'] is None for day in after['days']))
            self.assertIsNone(after['total_submissions'])
            self.assertIsNone(after['active_days'])
            self.assertNotIn(2002, after['available_years'])

    def test_activity_queries_are_bounded_and_share_visibility(self):
        from judge.csat_portal.accounts import AccountData
        from judge.csat_portal.activity import submission_activity

        self.submit(participation=self.part)
        scope = AccountData(self.student).learning_scope
        with self.assertNumQueries(2):
            activity = submission_activity(scope[1], {})
        for _ in range(10):
            self.submit(participation=self.part)
        with self.assertNumQueries(2):
            expanded = submission_activity(scope[1], {})
        self.assertEqual(expanded['total_submissions'], activity['total_submissions'] + 10)

    @override_settings(CSAT_PORTAL_ACCOUNT_ACCESS_MODE='grants')
    def test_activity_uses_grant_revision_and_no_store(self):
        from csat_portal_access.models import AccountGrant

        grant = AccountGrant.objects.create(profile=self.student, status='active', revision=1)
        headers = dict(self.headers, HTTP_X_CSAT_GRANT_REVISION='1')
        response = self.client.get(self.base, **headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn('activity', response.json()['data'])
        self.assertIn('no-store', response['Cache-Control'])
        grant.revision = 2
        grant.save()
        self.assertEqual(self.client.get(self.base, **headers).status_code, 409)
        grant.status = 'revoked'
        grant.save()
        response = self.client.get(self.base, **headers)
        self.assertEqual(response.status_code, 404)
        self.assertNotIn('activity', response.json())

    def test_activity_window_does_not_replace_lifetime_totals(self):
        self.submit()
        older = self.submit()
        Submission.objects.filter(pk=older.pk).update(date=datetime(2001, 6, 1, tzinfo=datetime_timezone.utc))
        data = self.get()
        self.assertEqual(data['learning']['learning_total']['submission_count'], 2)
        self.assertEqual(data['activity']['total_submissions'], 1)
        self.assertIn(2001, data['activity']['available_years'])
