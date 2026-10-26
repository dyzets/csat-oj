import json
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.views.debug import ExceptionReporter

from csat_portal_access.api import ExchangeAPI
from csat_portal_access.tests.test_connections import SETTINGS
from csat_portal_access.views import connection
from judge.csat_portal.v2 import PortalV2


@override_settings(**dict(SETTINGS, DEBUG=False, TEMPLATES=[]))
class PrivateErrorTests(SimpleTestCase):
    code = 'synthetic-connection-' + 'x' * 22

    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()

    def assert_private_failure(self, operation):
        with self.assertLogs('judge.csat_portal.errors', level='ERROR') as logs:
            response = operation()
        self.assertEqual(response.status_code, 500)
        self.assertIn('no-store', response['Cache-Control'])
        rendered = response.content.decode() + str(logs.output)
        for record in logs.records:
            self.assertIsNone(record.exc_info)
            self.assertFalse(hasattr(record, 'request'))
            # Match native email/Discord reporting of a record without exc_info.
            reporter = ExceptionReporter(None, None, record.getMessage(), None, is_email=True)
            rendered += reporter.get_traceback_text() + reporter.get_traceback_html()
        for secret in (self.code, 'r' * 32, 'm' * 32, 'synthetic-private-body'):
            self.assertNotIn(secret, rendered)

    def test_api_error_does_not_report_credentials_or_exception_message(self):
        class BrokenRead(PortalV2):
            enabled_setting = 'CSAT_PORTAL_ACCOUNTS_ENABLED'

            def get(self, request):
                raise RuntimeError('r' * 32 + 'm' * 32 + 'synthetic-private-body')

        request = self.factory.get('/', HTTP_X_CSAT_PORTAL_KEY='r' * 32,
                                   HTTP_X_CSAT_OJ_INSTANCE=SETTINGS['CSAT_PORTAL_INSTANCE_ID'])
        self.assert_private_failure(lambda: BrokenRead.as_view()(request))

    def test_real_missing_template_does_not_report_issued_code(self):
        request = self.factory.post('/', {'action': 'issue', 'revision': '0', 'confirm': 'yes'})
        request._dont_enforce_csrf_checks = True
        request.user = SimpleNamespace(is_active=True, is_staff=True, has_perm=lambda permission: True)
        with patch('csat_portal_access.views.get_object_or_404', return_value=SimpleNamespace(pk=1)), \
                patch('csat_portal_access.views.AccountGrant'), \
                patch('csat_portal_access.views.change_grant', return_value=(None, self.code)):
            self.assert_private_failure(lambda: connection(request, 1))

    def test_json_and_database_failure_never_reach_native_reporters(self):
        payload = json.dumps({'code': self.code, 'request_id': 'synthetic-private-body'})
        for target in ('csat_portal_access.api.json.loads', 'csat_portal_access.services.exchange'):
            request = self.factory.post('/', payload, content_type='application/json',
                                        HTTP_X_CSAT_PORTAL_KEY='m' * 32,
                                        HTTP_X_CSAT_OJ_INSTANCE=SETTINGS['CSAT_PORTAL_INSTANCE_ID'])
            with patch(target, side_effect=RuntimeError(payload)):
                self.assert_private_failure(lambda: ExchangeAPI.as_view()(request))

    def test_logging_transport_failure_does_not_propagate_original_error(self):
        request = self.factory.post('/', '{}', content_type='application/json', HTTP_X_CSAT_PORTAL_KEY='m' * 32,
                                    HTTP_X_CSAT_OJ_INSTANCE=SETTINGS['CSAT_PORTAL_INSTANCE_ID'])
        with patch('csat_portal_access.api.json.loads', side_effect=RuntimeError(self.code)), \
                patch('judge.csat_portal.errors.logger.error', side_effect=RuntimeError('transport failed')):
            response = ExchangeAPI.as_view()(request)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(self.code, response.content.decode())
