import uuid
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from judge.csat_portal.v2 import APIError, live_contest, save_link, session_metrics
from judge.models import Contest, ContestParticipation, Organization, PortalLink, PortalLinkEvent
from judge.models.tests.util import create_contest, create_user


@override_settings(
    ROOT_URLCONF='judge.csat_portal.urls_v2', MIDDLEWARE=(),
    CSAT_PORTAL_V2_ENABLED=True, CSAT_PORTAL_INSTANCE_ID='20000000-0000-4000-8000-000000000001',
    CSAT_PORTAL_READ_KEY='read-test-' + 'r' * 32, CSAT_PORTAL_MANAGE_KEY='manage-test-' + 'm' * 32,
    CSAT_PORTAL_V2_RATE_LIMIT=120,
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
)
class PortalV2Tests(TestCase):
    def setUp(self):
        cache.clear()
        self.student = create_user('linked_student').profile
        self.peer = create_user('linked_peer').profile
        self.outside = create_user('outside_class').profile
        self.org = Organization.objects.create(name='Portal fixture', slug='portal-fixture')
        self.student.organizations.add(self.org)
        self.peer.organizations.add(self.org)
        self.scope = override_settings(CSAT_PORTAL_ORGANIZATION_IDS=(self.org.pk,))
        self.scope.enable()
        self.addCleanup(self.scope.disable)
        self.sid, self.pid, self.cid, self.session_id = [str(uuid.uuid4()) for _ in range(4)]
        self.contest = create_contest(
            'portal_v2', organization=self.org, is_visible=True, format_name='icpc',
            start_time=timezone.now() - timezone.timedelta(hours=1),
            end_time=timezone.now() + timezone.timedelta(hours=1),
            scoreboard_visibility=Contest.SCOREBOARD_VISIBLE,
        )

    def body(self, payload, revision=0, active=True):
        return {'request_id': str(uuid.uuid4()), 'actor_id': str(uuid.uuid4()), 'reason': 'Verified fixture',
                'expected_revision': revision, 'active': active, 'payload': payload}

    def bind_session(self):
        save_link('student', self.sid, self.body({'profile_id': self.student.pk}))
        save_link('student', self.pid, self.body({'profile_id': self.peer.pk}))
        save_link('class', self.cid, self.body({'organization_id': self.org.pk}))
        return save_link('session', self.session_id, self.body({
            'class_id': self.cid, 'class_revision': 1, 'contest_ids': [self.contest.pk],
            'roster': [{'student_id': self.sid, 'revision': 1}, {'student_id': self.pid, 'revision': 1}],
        }))

    def test_idempotency_revisions_uniqueness_and_revoke(self):
        body = self.body({'profile_id': self.student.pk})
        first = save_link('student', self.sid, body)
        self.assertEqual(save_link('student', self.sid, body), first)
        self.assertEqual(PortalLinkEvent.objects.count(), 1)
        for other_id, other_body in (
            (self.sid, dict(body, reason='Different request')),
            (self.sid, self.body({'profile_id': self.peer.pk})),
            (self.pid, self.body({'profile_id': self.student.pk})),
        ):
            with self.assertRaises(APIError) as error:
                save_link('student', other_id, other_body)
            self.assertEqual(error.exception.status, 409)
        save_link('student', self.sid, self.body({}, revision=1, active=False))
        self.assertIsNone(PortalLink.objects.get(portal_id=self.sid).active_profile_id)
        save_link('student', self.pid, self.body({'profile_id': self.student.pk}))

    def test_contests_must_belong_to_class_and_accounts_must_be_members(self):
        self.bind_session()
        link = PortalLink.objects.get(kind='session')
        self.peer.organizations.clear()
        with self.assertRaises(APIError) as error:
            save_link('session', self.session_id, self.body(link.payload, revision=1))
        self.assertEqual(error.exception.code, 'student_not_in_organization')
        self.peer.organizations.add(self.org)
        Contest.objects.filter(pk=self.contest.pk).update(organization=None)
        with self.assertRaises(APIError) as error:
            session_metrics(self.session_id, self.sid)
        self.assertEqual(error.exception.code, 'contest_outside_class')

    def test_concurrent_retry_recovers_committed_ack_after_revision_conflict(self):
        body = self.body({'profile_id': self.student.pk})
        acknowledged = save_link('student', self.sid, body)
        event = PortalLinkEvent.objects.get(request_id=body['request_id'])
        # Simulate a transaction whose first lookup happened before the other
        # request committed, but whose row lock observes the committed revision.
        with patch('judge.models.PortalLinkEvent.objects.filter') as lookup:
            lookup.return_value.first.side_effect = [None, event]
            self.assertEqual(save_link('student', self.sid, body), acknowledged)
        self.assertEqual(PortalLinkEvent.objects.count(), 1)

    def test_concurrent_retry_rejects_reused_id_with_different_body(self):
        body = self.body({'profile_id': self.student.pk})
        save_link('student', self.sid, body)
        event = PortalLinkEvent.objects.get(request_id=body['request_id'])
        with patch('judge.models.PortalLinkEvent.objects.filter') as lookup:
            lookup.return_value.first.side_effect = [None, event]
            with self.assertRaises(APIError) as error:
                save_link('student', self.sid, dict(body, reason='Different operation'))
        self.assertEqual(error.exception.code, 'idempotency_conflict')

    def test_class_and_global_ranks_ties_virtual_disqualification(self):
        self.bind_session()
        for profile, score in ((self.student, 80), (self.peer, 80), (self.outside, 100)):
            ContestParticipation.objects.create(contest=self.contest, user=profile, score=score, cumtime=20)
        ContestParticipation.objects.create(contest=self.contest, user=self.student, score=1000, virtual=1)
        result = session_metrics(self.session_id, self.sid)['contests'][0]['metrics']
        self.assertEqual((result['class_rank'], result['contest_rank']), (1, 2))
        self.assertEqual((result['class_participants'], result['contest_participants']), (2, 3))
        ContestParticipation.objects.filter(user=self.outside).update(is_disqualified=True)
        self.assertEqual(session_metrics(self.session_id, self.sid)['contests'][0]['metrics']['contest_rank'], 1)

    def test_relink_or_revoke_invalidates_roster_without_leaking_another_account(self):
        self.bind_session()
        ContestParticipation.objects.create(contest=self.contest, user=self.student, score=50)
        save_link('student', self.pid, self.body({}, revision=1, active=False))
        result = session_metrics(self.session_id, self.sid)
        self.assertFalse(result['roster_complete'])
        self.assertIsNone(result['contests'][0]['metrics']['class_rank'])
        save_link('student', self.sid, self.body({'profile_id': self.outside.pk}, revision=1))
        with self.assertRaises(APIError):
            session_metrics(self.session_id, self.sid)

    def test_frozen_uses_frozen_fields_and_never_queries_live_attempts(self):
        ContestParticipation.objects.create(contest=self.contest, user=self.student, score=999,
                                            frozen_score=50, frozen_cumtime=20)
        ContestParticipation.objects.create(contest=self.contest, user=self.peer, score=0,
                                            frozen_score=100, frozen_cumtime=10)
        self.contest.frozen_last_minutes = 120
        self.contest.save()
        with patch('judge.models.ContestSubmission.objects.filter') as submissions:
            result = live_contest(self.contest, self.student.pk, {self.student.pk, self.peer.pk})
        submissions.assert_not_called()
        self.assertEqual(result['status'], 'frozen')
        self.assertEqual((result['metrics']['score'], result['metrics']['class_rank']), (50, 2))
        for name in ('attempted', 'solved', 'submissions', 'problem_sets'):
            self.assertIsNone(result['metrics'][name])

    def test_keys_instance_disabled_and_read_key_cannot_manage(self):
        headers = {'HTTP_X_CSAT_PORTAL_KEY': 'read-test-' + 'r' * 32,
                   'HTTP_X_CSAT_OJ_INSTANCE': '20000000-0000-4000-8000-000000000001'}
        url = '/bindings/student/%s/' % self.sid
        self.assertEqual(self.client.get(url, **headers).status_code, 401)
        headers['HTTP_X_CSAT_PORTAL_KEY'] = 'manage-test-' + 'm' * 32
        self.assertEqual(self.client.get(url, **headers).status_code, 200)
        headers['HTTP_X_CSAT_OJ_INSTANCE'] = str(uuid.uuid4())
        self.assertEqual(self.client.get(url, **headers).status_code, 409)
        with override_settings(CSAT_PORTAL_V2_ENABLED=False):
            self.assertEqual(self.client.get(url, **headers).status_code, 404)

    def test_batch_returns_only_requested_student_and_excludes_unbound_sessions(self):
        self.bind_session()
        with patch('judge.csat_portal.v2.student_summary', return_value={'metrics': {'solved': 0}}):
            response = self.client.post('/parent-batch/', {
                'student_id': self.sid, 'session_ids': [self.session_id, str(uuid.uuid4())],
            }, content_type='application/json', HTTP_X_CSAT_PORTAL_KEY='read-test-' + 'r' * 32,
                HTTP_X_CSAT_OJ_INSTANCE='20000000-0000-4000-8000-000000000001')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['sessions'][1]['error'], 'link_unavailable')
        self.assertNotIn(self.pid, response.content.decode())
        self.assertIn('no-store', response['Cache-Control'])
