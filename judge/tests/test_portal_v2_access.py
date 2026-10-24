import hashlib
import json
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.db import IntegrityError
from django.test import SimpleTestCase, override_settings

from judge.csat_portal.v2 import APIError, save_link


@override_settings(
    ROOT_URLCONF='judge.csat_portal.urls_v2', MIDDLEWARE=(), CSAT_PORTAL_V2_ENABLED=True,
    CSAT_PORTAL_INSTANCE_ID='20000000-0000-4000-8000-000000000001',
    CSAT_PORTAL_READ_KEY='read-' + 'r' * 32, CSAT_PORTAL_MANAGE_KEY='manage-' + 'm' * 32,
    CSAT_PORTAL_V2_RATE_LIMIT=120,
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
)
class PortalV2AccessTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.student, self.session = str(uuid.uuid4()), str(uuid.uuid4())
        self.headers = {'HTTP_X_CSAT_PORTAL_KEY': 'read-' + 'r' * 32,
                        'HTTP_X_CSAT_OJ_INSTANCE': '20000000-0000-4000-8000-000000000001'}
        self.practice = patch('judge.csat_portal.v2.PracticeAPI.get', return_value={'revision': 1}).start()
        self.metrics = patch('judge.csat_portal.v2.session_metrics', return_value={'revision': 1}).start()
        self.addCleanup(patch.stopall)

    def batch(self, body=None, **headers):
        return self.client.post('/parent-batch/', body or {'student_id': self.student, 'session_ids': [self.session]},
                                content_type='application/json', **dict(self.headers, **headers))

    def test_success_and_private_response(self):
        response = self.batch()
        self.assertEqual(response.status_code, 200)
        self.metrics.assert_called_once_with(self.session, self.student)
        self.assertEqual(response.json()['api_version'], 'csat-portal-v2')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertNotIn('Access-Control-Allow-Origin', response)

    def test_keys_and_instance_checked_before_read(self):
        for headers, status in (({'HTTP_X_CSAT_PORTAL_KEY': ''}, 401),
                                ({'HTTP_X_CSAT_PORTAL_KEY': 'manage-' + 'm' * 32}, 401),
                                ({'HTTP_X_CSAT_OJ_INSTANCE': str(uuid.uuid4())}, 409)):
            self.assertEqual(self.batch(**headers).status_code, status)
        self.practice.assert_not_called()
        self.metrics.assert_not_called()
        self.assertEqual(self.client.get('/bindings/student/%s/' % self.student, **self.headers).status_code, 401)

    def test_bad_configuration_and_disabled_fail_closed(self):
        for settings, status in (({'CSAT_PORTAL_V2_ENABLED': False}, 404),
                                 ({'CSAT_PORTAL_INSTANCE_ID': ''}, 503),
                                 ({'CSAT_PORTAL_READ_KEY': 'short'}, 503),
                                 ({'CSAT_PORTAL_MANAGE_KEY': 'read-' + 'r' * 32}, 503)):
            with override_settings(**settings):
                self.assertEqual(self.batch().status_code, status)
        self.practice.assert_not_called()

    def test_invalid_batch_and_method_rejected(self):
        for body in ({'student_id': self.student, 'session_ids': [self.session] * 101},
                     {'student_id': 'bad', 'session_ids': []}, {'student_id': self.student, 'session_ids': 'bad'}):
            self.assertEqual(self.batch(body).status_code, 422)
        self.assertEqual(self.client.get('/parent-batch/', **self.headers).status_code, 405)
        self.practice.assert_not_called()

    def test_partial_unavailable_does_not_substitute_zero_results(self):
        self.metrics.side_effect = APIError('link_unavailable', 404)
        result = self.batch().json()['data']['sessions'][0]
        self.assertEqual(result, {'session_id': self.session, 'error': 'link_unavailable'})

    @override_settings(CSAT_PORTAL_V2_RATE_LIMIT=1)
    def test_rate_limit_and_cache_failure(self):
        self.assertEqual(self.batch().status_code, 200)
        response = self.batch()
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response['Retry-After'], '60')
        with patch('judge.csat_portal.v2.cache.add', side_effect=ConnectionError):
            self.assertEqual(self.batch().status_code, 503)


class PortalV2RetryTests(SimpleTestCase):
    """Exercise delayed ACK recovery with controlled ORM collision outcomes."""

    def retry(self, collision, event_hash=None, committed=True):
        portal_id = str(uuid.uuid4())
        body = {'request_id': str(uuid.uuid4()), 'actor_id': str(uuid.uuid4()),
                'expected_revision': 0, 'active': False, 'reason': 'Revoke fixture', 'payload': {}}
        fingerprint = hashlib.sha256(json.dumps(
            ['student', portal_id, body], sort_keys=True, separators=(',', ':'),
        ).encode()).hexdigest()
        event = SimpleNamespace(request_hash=event_hash or fingerprint, revision=1, active=False)
        models = MagicMock()
        models.PortalLinkEvent.objects.filter.return_value.first.side_effect = [None, event if committed else None]
        models.PortalLink.objects.select_for_update.return_value.filter.return_value.first.return_value = (
            SimpleNamespace(revision=1) if collision == 'revision' else None
        )
        models.PortalLink.return_value.save.side_effect = IntegrityError('concurrent unique slot')
        with patch.dict('sys.modules', {'judge.models': models}), patch('judge.csat_portal.v2.transaction.atomic'):
            return save_link('student', portal_id, body)

    def test_committed_duplicate_returns_ack_for_insert_and_revision_races(self):
        for collision in ('insert', 'revision'):
            with self.subTest(collision=collision):
                result = self.retry(collision)
                self.assertEqual(result['revision'], 1)
                self.assertFalse(result['active'])

    def test_different_body_cannot_reuse_concurrently_committed_request(self):
        with self.assertRaises(APIError) as error:
            self.retry('insert', event_hash='different')
        self.assertEqual(error.exception.code, 'idempotency_conflict')

    def test_unrelated_unique_conflict_still_fails(self):
        with self.assertRaises(APIError) as error:
            self.retry('insert', committed=False)
        self.assertEqual(error.exception.code, 'binding_conflict')
