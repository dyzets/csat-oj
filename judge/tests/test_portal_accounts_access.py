from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from judge.csat_portal.accounts import configured_ids
from judge.csat_portal.v2 import APIError


@override_settings(
    ROOT_URLCONF='judge.csat_portal.urls_v2', MIDDLEWARE=(), CSAT_PORTAL_ACCOUNTS_ENABLED=True,
    CSAT_PORTAL_V2_ENABLED=False, CSAT_PORTAL_INSTANCE_ID='20000000-0000-4000-8000-000000000001',
    CSAT_PORTAL_READ_KEY='read-' + 'r' * 32, CSAT_PORTAL_MANAGE_KEY='', CSAT_PORTAL_V2_RATE_LIMIT=120,
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
)
class PortalAccountAccessTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.headers = {'HTTP_X_CSAT_PORTAL_KEY': 'read-' + 'r' * 32,
                        'HTTP_X_CSAT_OJ_INSTANCE': '20000000-0000-4000-8000-000000000001'}
        self.profile = patch('judge.csat_portal.accounts.get_profile', return_value=SimpleNamespace(pk=1)).start()
        self.summary = patch('judge.csat_portal.accounts.AccountData', autospec=True).start()
        self.summary.return_value.summary.return_value = {'account': {'profile_id': 1}}
        self.addCleanup(patch.stopall)

    def test_separate_enable_flag_and_no_manage_key_needed(self):
        response = self.client.get('/accounts/1/', **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['account']['profile_id'], 1)
        self.assertIn('private', response['Cache-Control'])
        self.assertIn('no-store', response['Cache-Control'])
        self.assertNotIn('Access-Control-Allow-Origin', response)
        with override_settings(CSAT_PORTAL_ACCOUNTS_ENABLED=False, CSAT_PORTAL_V2_ENABLED=True):
            self.assertEqual(self.client.get('/accounts/1/', **self.headers).status_code, 404)

    def test_authentication_precedes_database_lookup(self):
        for changes, status in (({'HTTP_X_CSAT_PORTAL_KEY': ''}, 401),
                                ({'HTTP_X_CSAT_OJ_INSTANCE': 'wrong'}, 409),
                                ({'HTTP_X_CSAT_PORTAL_KEY': 'manage-' + 'm' * 32}, 401)):
            self.assertEqual(self.client.get('/accounts/1/', **dict(self.headers, **changes)).status_code, status)
        self.profile.assert_not_called()

    def test_configuration_invalid_and_duplicate_keys(self):
        for changes in ({'CSAT_PORTAL_INSTANCE_ID': ''}, {'CSAT_PORTAL_READ_KEY': 'short'},
                        {'CSAT_PORTAL_V2_RATE_LIMIT': 0}, {'CSAT_PORTAL_V2_RATE_LIMIT': '120'},
                        {'CSAT_PORTAL_MANAGE_KEY': 'read-' + 'r' * 32}):
            with override_settings(**changes):
                self.assertEqual(self.client.get('/accounts/1/', **self.headers).status_code, 503)
        self.profile.assert_not_called()

    def test_write_methods_and_cookie_only_requests_denied(self):
        for method in ('post', 'put', 'delete', 'patch'):
            self.assertEqual(getattr(self.client, method)('/accounts/1/', **self.headers).status_code, 405)
        self.client.cookies['sessionid'] = 'not-a-service-key'
        self.assertEqual(self.client.get('/accounts/1/').status_code, 401)
        self.profile.assert_not_called()

    @override_settings(CSAT_PORTAL_V2_RATE_LIMIT=1)
    def test_rate_limit_and_cache_outage(self):
        self.assertEqual(self.client.get('/accounts/1/', **self.headers).status_code, 200)
        limited = self.client.get('/accounts/1/', **self.headers)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited['Retry-After'], '60')
        with patch('judge.csat_portal.v2.cache.add', side_effect=RuntimeError):
            self.assertEqual(self.client.get('/accounts/1/', **self.headers).status_code, 503)

    def test_scope_configuration_rejects_malformed_ids(self):
        for value in ('1,2', (True,), (-1,), ('abc',), (1.5,)):
            with override_settings(CSAT_PORTAL_STUDENT_IDS=value), self.assertRaises(APIError):
                configured_ids('CSAT_PORTAL_STUDENT_IDS')
        with override_settings(CSAT_PORTAL_STUDENT_IDS=('1', 2)):
            self.assertEqual(configured_ids('CSAT_PORTAL_STUDENT_IDS'), {1, 2})

    def test_oversized_batch_and_invalid_json(self):
        for body, status in (('x' * 16385, 413), ('{invalid', 422)):
            response = self.client.post('/accounts/1/class-results/', body,
                                        content_type='application/json', **self.headers)
            self.assertEqual(response.status_code, status)
        self.summary.return_value.class_results.assert_not_called()
