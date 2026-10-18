from unittest.mock import patch

from django.core.cache import cache
from django.http import Http404
from django.test import SimpleTestCase, override_settings


@override_settings(
    ROOT_URLCONF='judge.csat_portal.urls',
    MIDDLEWARE=(),
    CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'portal-access-tests'}},
    CSAT_PORTAL_API_ENABLED=True,
    CSAT_PORTAL_API_KEY='test-only-portal-key-with-at-least-32-characters',
    CSAT_PORTAL_STUDENT_IDS=('12',), CSAT_PORTAL_CONTEST_KEYS=('class_a',),
    CSAT_PORTAL_RATE_LIMIT=60,
)
class PortalAPIAccessTests(SimpleTestCase):
    key = 'test-only-portal-key-with-at-least-32-characters'

    def setUp(self):
        cache.clear()
        self.export = patch('judge.csat_portal.api.export_student', return_value={'metrics': {'solved': 3}}).start()
        self.addCleanup(patch.stopall)

    def request(self, path='/students/12/', method='get', **kwargs):
        return getattr(self.client, method)(path, HTTP_X_CSAT_PORTAL_KEY=self.key, **kwargs)

    def test_correct_key_and_scope(self):
        response = self.request()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['metrics']['solved'], 3)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertIn('private', response['Cache-Control'])
        self.assertNotIn('Access-Control-Allow-Origin', response)
        self.export.assert_called_once_with(12, None)

    def test_contest_scope(self):
        self.assertEqual(self.request('/students/12/contests/class_a/').status_code, 200)
        self.export.assert_called_once_with(12, 'class_a')

    def test_cross_student_and_contest_denied_before_query(self):
        for path in ('/students/13/', '/students/12/contests/other/'):
            self.assertEqual(self.request(path).status_code, 404)
        self.export.assert_not_called()

    @override_settings(CSAT_PORTAL_STUDENT_IDS=())
    def test_empty_scope_denies(self):
        self.assertEqual(self.request().status_code, 404)
        self.export.assert_not_called()

    def test_no_key_wrong_key_and_query_key_denied(self):
        for kwargs in ({}, {'HTTP_X_CSAT_PORTAL_KEY': 'wrong'}, {'HTTP_X_GLOBAL_API_KEY': self.key}):
            self.assertEqual(self.client.get('/students/12/', **kwargs).status_code, 401)
        self.assertEqual(self.client.get('/students/12/', {'api_key': self.key}).status_code, 401)
        self.export.assert_not_called()

    @override_settings(CSAT_PORTAL_API_ENABLED=False)
    def test_disabled(self):
        self.assertEqual(self.request().status_code, 404)
        self.export.assert_not_called()

    @override_settings(CSAT_PORTAL_API_KEY='')
    def test_missing_secret_fails_closed(self):
        self.assertEqual(self.request().status_code, 503)
        self.export.assert_not_called()

    def test_write_methods_denied(self):
        for method in ('post', 'put', 'patch', 'delete'):
            response = self.request(method=method)
            self.assertEqual(response.status_code, 405)
            self.assertEqual(response['Allow'], 'GET')
        self.export.assert_not_called()

    @override_settings(CSAT_PORTAL_RATE_LIMIT=1)
    def test_rate_limit(self):
        self.assertEqual(self.request().status_code, 200)
        response = self.request()
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response['Retry-After'], '60')

    def test_cache_failure_fails_closed(self):
        with patch('judge.csat_portal.api.cache.add', side_effect=ConnectionError):
            self.assertEqual(self.request().status_code, 503)
        self.export.assert_not_called()

    def test_missing_account_is_json_not_found(self):
        self.export.side_effect = Http404
        self.assertEqual(self.request().json(), {'error': 'not_found'})
