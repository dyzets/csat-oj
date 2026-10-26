from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from csat_portal_access.models import AccountGrant
from csat_portal_access.tests.test_connections import SETTINGS
from judge.csat_portal.accounts import AccountData, roster_is_current
from judge.models import Contest, ContestParticipation
from judge.models.tests.util import create_contest, create_user


@override_settings(**SETTINGS)
class RosterGrantTests(TestCase):
    def setUp(self):
        cache.clear()
        self.student = create_user('roster_student').profile
        self.peer = create_user('roster_peer').profile
        for profile in (self.student, self.peer):
            AccountGrant.objects.create(profile=profile, revision=1, status='active')
        self.contest = create_contest(
            'roster_contest', is_visible=True, format_name='icpc',
            start_time=timezone.now() - timezone.timedelta(hours=1),
            end_time=timezone.now() + timezone.timedelta(hours=1), scoreboard_visibility=Contest.SCOREBOARD_VISIBLE,
        )
        for profile, score in ((self.student, 20), (self.peer, 30)):
            ContestParticipation.objects.create(contest=self.contest, user=profile, score=score)
        self.body = {'contest_ids': [self.contest.pk], 'roster_profile_ids': [self.student.pk, self.peer.pk],
                     'roster_complete': True,
                     'roster_grants': [{'profile_id': profile.pk, 'revision': 1}
                                       for profile in (self.student, self.peer)]}

    def post(self):
        return self.client.post('/accounts/%d/class-results/' % self.student.pk, self.body,
                                content_type='application/json', HTTP_X_CSAT_PORTAL_KEY='r' * 32,
                                HTTP_X_CSAT_OJ_INSTANCE=SETTINGS['CSAT_PORTAL_INSTANCE_ID'],
                                HTTP_X_CSAT_GRANT_REVISION='1')

    def assert_incomplete(self):
        response = self.post()
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()['data']
        self.assertFalse(data['roster_complete'])
        metrics = data['contests'][0]['metrics']
        self.assertIsNone(metrics['class_rank'])
        self.assertIsNone(metrics['class_participants'])
        self.assertEqual(metrics['contest_rank'], 2)

    def test_current_revisions_and_no_large_participation_json(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.post()
        data = response.json()['data']
        self.assertTrue(data['roster_complete'])
        self.assertEqual(data['contests'][0]['metrics']['class_rank'], 2)
        self.assertFalse(any('format_data' in query['sql'] for query in queries))
        reads = [query for query in queries if 'csat_portal_access_accountgrant' in query['sql'] and
                 ' IN ' in query['sql']]
        self.assertEqual(len(reads), 2)

    def test_missing_and_stale_roster_revisions_withhold_only_class_rank(self):
        original = self.body.pop('roster_grants')
        self.assert_incomplete()
        self.body['roster_grants'] = original[:1]
        self.assert_incomplete()
        self.body['roster_grants'] = original
        AccountGrant.objects.filter(profile=self.peer).update(revision=3)
        self.assert_incomplete()

    def test_revoked_or_inactive_peer_is_incomplete(self):
        AccountGrant.objects.filter(profile=self.peer).update(status='revoked')
        self.assert_incomplete()
        AccountGrant.objects.filter(profile=self.peer).update(status='active')
        self.peer.user.is_active = False
        self.peer.user.save(update_fields=['is_active'])
        self.assert_incomplete()

    def test_granted_roster_never_bypasses_hidden_or_frozen_scores(self):
        self.contest.scoreboard_visibility = Contest.SCOREBOARD_HIDDEN
        self.contest.save(update_fields=['scoreboard_visibility'])
        result = self.post().json()['data']['contests'][0]
        self.assertEqual(result['status'], 'withheld')
        self.assertIsNone(result['metrics'])
        self.contest.scoreboard_visibility = Contest.SCOREBOARD_VISIBLE
        self.contest.frozen_last_minutes = 120
        self.contest.save(update_fields=['scoreboard_visibility', 'frozen_last_minutes'])
        result = self.post().json()['data']['contests'][0]
        self.assertEqual(result['status'], 'frozen')
        self.assertIsNone(result['metrics']['solved_count'])
        self.assertIsNone(result['rating'])

    def test_peer_regrant_during_calculation_clears_class_metrics(self):
        original = AccountData.contest_result

        def regrant(data, *args, **kwargs):
            result = original(data, *args, **kwargs)
            AccountGrant.objects.filter(profile=self.peer).update(revision=3)
            return result

        with patch.object(AccountData, 'contest_result', regrant):
            self.assert_incomplete()

    def test_malformed_roster_grants_rejected(self):
        for entries in (None, {}, [{'profile_id': self.student.pk, 'revision': True}],
                        self.body['roster_grants'] * 2, [{'profile_id': self.student.pk, 'revision': -1}]):
            self.body['roster_grants'] = entries
            response = self.post()
            self.assertEqual(response.status_code, 422, response.content)
            self.assertEqual(response.json()['error'], 'invalid_roster_grants')

    def test_roster_validation_uses_one_query_for_two_hundred_bindings(self):
        roster = list(range(1, 201))
        with self.assertNumQueries(1):
            self.assertFalse(roster_is_current(roster, dict.fromkeys(roster, 1)))

    def test_maximum_class_batch_has_bounded_queries(self):
        profiles = [self.student, self.peer]
        profiles += [create_user('batch_peer_%d' % index).profile for index in range(198)]
        AccountGrant.objects.bulk_create([
            AccountGrant(profile=profile, revision=1, status='active') for profile in profiles[2:]
        ])
        contests = [self.contest]
        contests += [create_contest(
            'batch_contest_%d' % index, is_visible=True, start_time=self.contest.start_time,
            end_time=self.contest.end_time, scoreboard_visibility=Contest.SCOREBOARD_VISIBLE,
        ) for index in range(19)]
        ContestParticipation.objects.bulk_create([
            ContestParticipation(contest=contest, user=profile, score=30, format_data={'unused': 'x' * 1000})
            for contest in contests for profile in profiles
            if contest != self.contest or profile not in (self.student, self.peer)
        ])
        self.body.update(contest_ids=[contest.pk for contest in contests],
                         roster_profile_ids=[profile.pk for profile in profiles],
                         roster_grants=[{'profile_id': profile.pk, 'revision': 1} for profile in profiles])
        with CaptureQueriesContext(connection) as queries:
            response = self.post()
        self.assertEqual(response.status_code, 200, response.content)
        result = response.json()['data']
        self.assertTrue(result['roster_complete'])
        self.assertEqual(len(result['contests']), 20)
        self.assertEqual(result['contests'][0]['metrics']['class_rank'], 200)
        self.assertFalse(any('format_data' in query['sql'] for query in queries))
        # Constant per contest, never per classmate (4,000 participation rows).
        self.assertLessEqual(len(queries), 75)

    def test_disabled_preflight_still_validates_connection_configuration(self):
        with override_settings(CSAT_PORTAL_ACCOUNTS_ENABLED=False, CSAT_PORTAL_CONNECTIONS_ENABLED=False,
                               CACHES={'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache'}}):
            call_command('check_portal_accounts', allow_disabled=True, stdout=StringIO())
            for invalid in ({'CSAT_PORTAL_MANAGE_KEY': ''}, {'CSAT_PORTAL_CONNECTIONS_RATE_LIMIT': 0}):
                with override_settings(**invalid), self.assertRaises(CommandError):
                    call_command('check_portal_accounts', allow_disabled=True, stdout=StringIO())
