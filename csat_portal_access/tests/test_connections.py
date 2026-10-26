import uuid
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, Permission
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import close_old_connections, connection
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from csat_portal_access.models import AccountGrant, ConnectionCode, ExchangeReceipt, GrantEvent
from csat_portal_access.services import change_grant, exchange, lookup_receipt
from csat_portal_access.views import connection as connection_view
from judge.csat_portal.accounts import exportable_profiles
from judge.csat_portal.v2 import APIError
from judge.models.tests.util import create_user


SETTINGS = {
    'ROOT_URLCONF': 'judge.csat_portal.urls_v2', 'MIDDLEWARE': (),
    'CSRF_FAILURE_VIEW': 'django.views.csrf.csrf_failure',
    'CSAT_PORTAL_ACCOUNT_ACCESS_MODE': 'grants', 'CSAT_PORTAL_ACCOUNTS_ENABLED': True,
    'CSAT_PORTAL_CONNECTIONS_ENABLED': True, 'CSAT_PORTAL_V2_ENABLED': False,
    'CSAT_PORTAL_API_ENABLED': False, 'CSAT_PORTAL_CONNECTIONS_RATE_LIMIT': 30,
    'CSAT_PORTAL_READ_KEY': 'r' * 32, 'CSAT_PORTAL_MANAGE_KEY': 'm' * 32,
    'CSAT_PORTAL_INSTANCE_ID': '20000000-0000-4000-8000-000000000001',
    'CACHES': {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
}


@override_settings(**SETTINGS)
class ConnectionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = create_user('connection_admin', is_staff=True, is_superuser=True)
        self.student = create_user('connection_student').profile
        self.headers = {'HTTP_X_CSAT_PORTAL_KEY': 'm' * 32,
                        'HTTP_X_CSAT_OJ_INSTANCE': SETTINGS['CSAT_PORTAL_INSTANCE_ID']}

    def issue(self, revision=0):
        return change_grant(self.student.pk, self.admin, revision, 'issue')

    def post(self, code, request_id=None, **headers):
        return self.client.post('/connections/exchange/', {
            'code': code, 'request_id': request_id or str(uuid.uuid4()),
        }, content_type='application/json', **(headers or self.headers))

    def assert_error(self, code, operation):
        with self.assertRaises(APIError) as caught:
            operation()
        self.assertEqual(caught.exception.code, code)

    def test_code_exchange_and_retry_are_single_use(self):
        grant, code = self.issue()
        self.assertEqual(len(code), 43)
        self.assertNotEqual(ConnectionCode.objects.get().digest, code)
        self.assertFalse(exportable_profiles().exists())
        request_id = str(uuid.uuid4())
        first = self.post(code, request_id)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(first.json()['data']['grant']['revision'], 1)
        again = self.post(code, request_id)
        self.assertEqual(first.json()['data'], again.json()['data'])
        self.assertEqual(ExchangeReceipt.objects.count(), 1)
        self.assertEqual(GrantEvent.objects.filter(action='exchange').count(), 1)
        self.assertEqual(self.post(code).status_code, 422)
        self.assertNotIn(code, str(first.json()))
        self.assertEqual(grant.pk, first.json()['data']['grant']['id'])

    def test_timeout_receipt_and_conflicting_request(self):
        _, code = self.issue()
        request_id = str(uuid.uuid4())
        result = self.post(code, request_id)
        receipt = self.client.get('/connections/exchanges/%s/' % request_id, **self.headers)
        self.assertEqual(receipt.json()['data'], result.json()['data'])
        self.assertEqual(self.post('x' * 43, request_id).json()['error'], 'idempotency_conflict')

    def test_serialization_failure_after_commit_can_recover_same_receipt(self):
        _, code = self.issue()
        request_id = str(uuid.uuid4())

        def committed_but_unserializable(*args):
            result = exchange(*args)
            return dict(result, invalid=object())

        with patch('csat_portal_access.services.exchange', side_effect=committed_but_unserializable), \
                self.assertLogs('judge.csat_portal.errors', level='ERROR'):
            response = self.post(code, request_id)
        self.assertEqual(response.status_code, 500)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(AccountGrant.objects.get().status, 'active')
        retry = self.post(code, request_id)
        receipt = self.client.get('/connections/exchanges/%s/' % request_id, **self.headers)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json()['data'], receipt.json()['data'])
        self.assertEqual(ExchangeReceipt.objects.count(), 1)
        self.assertEqual(GrantEvent.objects.filter(action='exchange').count(), 1)

    def test_expired_code_and_receipt_do_not_reactivate(self):
        _, code = self.issue()
        ConnectionCode.objects.update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        self.assertEqual(self.post(code).status_code, 422)
        _, code = self.issue(1)
        request_id = str(uuid.uuid4())
        self.assertEqual(self.post(code, request_id).status_code, 200)
        ExchangeReceipt.objects.update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        self.assert_error('receipt_unavailable', lambda: lookup_receipt(request_id))
        self.assertEqual(self.post(code, request_id).status_code, 404)
        self.assertEqual(self.post(code).status_code, 422)

    def test_reissue_invalidates_old_code_and_stale_admin_form(self):
        _, old = self.issue()
        _, new = self.issue(1)
        self.assertEqual(self.post(old).status_code, 422)
        self.assert_error('revision_conflict', lambda: self.issue(1))
        self.assertEqual(self.post(new).status_code, 200)

    def test_revocation_blocks_scope_fallback_and_old_revision_after_regrant(self):
        _, code = self.issue()
        request_id = str(uuid.uuid4())
        self.post(code, request_id)
        read_headers = dict(self.headers, HTTP_X_CSAT_PORTAL_KEY='r' * 32, HTTP_X_CSAT_GRANT_REVISION='1')
        path = '/accounts/%s/organizations/' % self.student.pk
        self.assertEqual(self.client.get(path, **read_headers).status_code, 200)
        with override_settings(CSAT_PORTAL_STUDENT_IDS=(self.student.pk,)):
            change_grant(self.student.pk, self.admin, 1, 'revoke')
            self.assertFalse(exportable_profiles().exists())
            self.assertEqual(self.client.get(path, **read_headers).status_code, 404)
            self.assert_error('grant_revision_conflict', lambda: lookup_receipt(request_id))
            _, new = self.issue(2)
            self.post(new)
            self.assertEqual(self.client.get(path, **read_headers).status_code, 409)
            read_headers['HTTP_X_CSAT_GRANT_REVISION'] = '3'
            self.assertEqual(self.client.get(path, **read_headers).status_code, 200)

    def test_inactive_or_deleted_user_blocks_exchange_and_reads(self):
        _, code = self.issue()
        self.student.user.is_active = False
        self.student.user.save(update_fields=['is_active'])
        self.assertEqual(self.post(code).status_code, 422)
        self.assert_error('account_unavailable', lambda: self.issue(1))
        self.student.user.is_active = True
        self.student.user.save(update_fields=['is_active'])
        request_id = str(uuid.uuid4())
        self.post(code, request_id)
        self.student.delete()
        self.assertEqual(AccountGrant.objects.count(), 0)
        self.assert_error('receipt_unavailable', lambda: lookup_receipt(request_id))

    def test_account_read_rechecks_revision_after_computing_data(self):
        _, code = self.issue()
        self.post(code)

        def revoke_during_summary(*args):
            change_grant(self.student.pk, self.admin, 1, 'revoke')
            return {'secret': 'must not be sent'}

        with patch('judge.csat_portal.accounts.AccountData.summary', side_effect=revoke_during_summary):
            response = self.client.get('/accounts/%s/' % self.student.pk,
                                       **dict(self.headers, HTTP_X_CSAT_PORTAL_KEY='r' * 32,
                                              HTTP_X_CSAT_GRANT_REVISION='1'))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn('secret', response.content.decode())

    def test_rename_keeps_profile_identity_and_current_username(self):
        _, code = self.issue()
        self.post(code)
        self.student.user.username = 'renamed_student'
        self.student.user.save(update_fields=['username'])
        response = self.client.get('/accounts/%s/organizations/' % self.student.pk,
                                   **dict(self.headers, HTTP_X_CSAT_PORTAL_KEY='r' * 32,
                                          HTTP_X_CSAT_GRANT_REVISION='1'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['data']['account']['username'], 'renamed_student')
        self.assertEqual(response.json()['data']['account']['profile_id'], self.student.pk)

    def test_auth_and_private_error_responses(self):
        _, code = self.issue()
        for headers, status in ((dict(self.headers, HTTP_X_CSAT_PORTAL_KEY='r' * 32), 401),
                                (dict(self.headers, HTTP_X_CSAT_OJ_INSTANCE=str(uuid.uuid4())), 409)):
            response = self.post(code, **headers)
            self.assertEqual(response.status_code, status)
            self.assertIn('no-store', response['Cache-Control'])
        with override_settings(CSAT_PORTAL_CONNECTIONS_ENABLED=False):
            self.assertEqual(self.post(code).status_code, 404)
        with override_settings(CSAT_PORTAL_ACCOUNT_ACCESS_MODE='unknown'):
            self.assertEqual(self.post(code).status_code, 503)
        with override_settings(CSAT_PORTAL_ACCOUNT_ACCESS_MODE='scopes'):
            self.assertEqual(self.post(code).status_code, 404)

    def test_no_legacy_reader_bypass(self):
        with override_settings(CSAT_PORTAL_V2_ENABLED=True, CSAT_PORTAL_API_ENABLED=True):
            self.assertEqual(self.client.get('/students/%s/practice/' % uuid.uuid4(), **self.headers).status_code, 404)
            from judge.csat_portal.api import PortalStudentAPI
            request = RequestFactory().get('/', **self.headers)
            self.assertEqual(PortalStudentAPI.as_view()(request, profile_id=self.student.pk).status_code, 404)

    def test_exchange_limiter_and_payload(self):
        with override_settings(CSAT_PORTAL_CONNECTIONS_RATE_LIMIT=1):
            self.assertEqual(self.post('x').status_code, 422)
            response = self.post('x')
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response['Retry-After'], '60')
        cache.clear()
        response = self.client.post('/connections/exchange/', 'x' * 2049,
                                    content_type='application/json', **self.headers)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.client.get('/connections/exchange/', **self.headers).status_code, 405)

    def test_cache_failure_and_invalid_manage_key_fail_before_exchange(self):
        _, code = self.issue()
        with patch('judge.csat_portal.v2.cache.add', side_effect=RuntimeError):
            self.assertEqual(self.post(code).status_code, 503)
        with override_settings(CSAT_PORTAL_MANAGE_KEY='r' * 32):
            self.assertEqual(self.post(code).status_code, 503)
        self.assertFalse(ExchangeReceipt.objects.exists())

    def test_grant_revision_required_for_read_and_class_results(self):
        _, code = self.issue()
        self.post(code)
        headers = dict(self.headers, HTTP_X_CSAT_PORTAL_KEY='r' * 32)
        for revision in ('', '-1', 'abc', '9' * 100, '٢', '2'):
            headers['HTTP_X_CSAT_GRANT_REVISION'] = revision
            self.assertEqual(self.client.get('/accounts/%s/' % self.student.pk, **headers).status_code, 409)
            response = self.client.post('/accounts/%s/class-results/' % self.student.pk, {},
                                        content_type='application/json', **headers)
            self.assertEqual(response.status_code, 409)

    def test_admin_ui_requires_permission_confirmation_and_csrf(self):
        factory = RequestFactory()
        for actor in (AnonymousUser(), self.student.user, create_user('staff_without_access', is_staff=True)):
            request = factory.get('/')
            request.user = actor
            self.assertEqual(connection_view(request, self.student.pk).status_code, 403)
        request = factory.post('/', {'action': 'issue', 'revision': '0', 'confirm': 'yes'})
        request.user = self.admin
        self.assertEqual(connection_view(request, self.student.pk).status_code, 403)
        self.assertFalse(AccountGrant.objects.exists())
        # Use a render stub to inspect context without dependencies on the marketing shell.
        request = factory.get('/')
        request.user = self.admin
        csrf = get_token(request)
        cookie = request.META['CSRF_COOKIE']
        with patch('csat_portal_access.views.render', return_value=HttpResponse('page')) as render:
            request = factory.post('/', {'action': 'issue', 'revision': '0', 'confirm': 'yes',
                                         'csrfmiddlewaretoken': csrf})
            request.COOKIES['csrftoken'] = cookie
            request.user = self.admin
            response = connection_view(request, self.student.pk)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(render.call_args.args[2]['code']), 43)
            self.assertIn('no-store', response['Cache-Control'])
            self.assertIn("default-src 'none'", response['Content-Security-Policy'])
        request = factory.post('/', {'action': 'revoke', 'revision': '1', 'csrfmiddlewaretoken': csrf})
        request.COOKIES['csrftoken'] = cookie
        request.user = self.admin
        with patch('csat_portal_access.views.render', return_value=HttpResponse('page')) as render:
            connection_view(request, self.student.pk)
            self.assertEqual(render.call_args.kwargs['status'], 422)
        staff = create_user('staff_with_access', is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename='manage_portal_connections'))
        request = factory.get('/')
        request.user = staff
        with patch('csat_portal_access.views.render', return_value=HttpResponse('page')):
            self.assertEqual(connection_view(request, self.student.pk).status_code, 200)

    def test_preflight_grants_with_no_students_does_not_open_scope(self):
        with override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache'}}):
            output = StringIO()
            call_command('check_portal_accounts', stdout=output)
            self.assertIn('No active account grants', output.getvalue())
            with override_settings(CSAT_PORTAL_V2_ENABLED=True):
                with self.assertRaises(CommandError):
                    call_command('check_portal_accounts', stdout=StringIO())


@override_settings(**SETTINGS)
class ConnectionConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'mysql':
            self.skipTest('Row-lock contention requires MySQL.')
        self.admin = create_user('concurrent_admin', is_staff=True, is_superuser=True)
        self.student = create_user('concurrent_student').profile

    def parallel(self, operations):
        barrier = Barrier(len(operations))

        def run(operation):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:
                    operation()
                    return 'ok'
                except APIError as error:
                    return error.code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=len(operations)) as executor:
            return list(executor.map(run, operations))

    def test_simultaneous_initial_issue_has_one_winner(self):
        results = self.parallel([lambda: change_grant(self.student.pk, self.admin, 0, 'issue')] * 2)
        self.assertCountEqual(results, ['ok', 'revision_conflict'])
        self.assertEqual(AccountGrant.objects.count(), 1)
        self.assertEqual(ConnectionCode.objects.count(), 1)

    def test_two_exchanges_same_request_return_same_receipt(self):
        _, code = change_grant(self.student.pk, self.admin, 0, 'issue')
        request_id = str(uuid.uuid4())
        self.assertEqual(self.parallel([lambda: exchange(code, request_id)] * 2), ['ok', 'ok'])
        self.assertEqual(ExchangeReceipt.objects.count(), 1)

    def test_two_exchanges_different_requests_have_one_winner(self):
        _, code = change_grant(self.student.pk, self.admin, 0, 'issue')
        results = self.parallel([lambda: exchange(code, str(uuid.uuid4()))] * 2)
        self.assertCountEqual(results, ['ok', 'invalid_connection_code'])
        self.assertEqual(ExchangeReceipt.objects.count(), 1)

    def test_exchange_racing_revoke_never_leaves_active_grant(self):
        _, code = change_grant(self.student.pk, self.admin, 0, 'issue')
        self.parallel([lambda: exchange(code, str(uuid.uuid4())),
                       lambda: change_grant(self.student.pk, self.admin, 1, 'revoke')])
        self.assertEqual(AccountGrant.objects.get().status, 'revoked')
        self.assertFalse(exportable_profiles().exists())

    def test_one_request_id_cannot_activate_two_accounts(self):
        other = create_user('concurrent_other').profile
        _, first = change_grant(self.student.pk, self.admin, 0, 'issue')
        _, second = change_grant(other.pk, self.admin, 0, 'issue')
        request_id = str(uuid.uuid4())
        results = self.parallel([lambda: exchange(first, request_id), lambda: exchange(second, request_id)])
        self.assertCountEqual(results, ['ok', 'idempotency_conflict'])
        self.assertEqual(AccountGrant.objects.filter(status='active').count(), 1)
        self.assertEqual(ConnectionCode.objects.filter(consumed_at__isnull=False).count(), 1)
        self.assertEqual(ExchangeReceipt.objects.count(), 1)
