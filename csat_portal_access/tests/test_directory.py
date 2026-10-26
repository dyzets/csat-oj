import re
import uuid

from django.contrib.auth.models import AnonymousUser, Permission
from django.db import connection as database
from django.middleware.csrf import get_token
from django.test import RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from csat_portal_access.directory import directory
from csat_portal_access.models import AccountGrant, ConnectionCode
from csat_portal_access.services import change_grant, exchange
from csat_portal_access.tests.test_connections import SETTINGS
from csat_portal_access.tests.test_templates import TEMPLATES
from judge.models.tests.util import create_user


@override_settings(**dict(SETTINGS, TEMPLATES=TEMPLATES, ROOT_URLCONF='csat_portal_access.tests.urls'))
class DirectoryTests(TestCase):
    def setUp(self):
        self.admin = create_user('directory_admin', is_staff=True, is_superuser=True)
        self.student = create_user('directory_student').profile
        self.factory = RequestFactory()

    def request(self, data=None, query='', actor=None, origin='https://testserver', csrf=True):
        initial = self.factory.get('/connections/' + query, secure=True)
        token = get_token(initial)
        request = (self.factory.post('/connections/' + query, {
            **data, **({'csrfmiddlewaretoken': token} if csrf else {}),
        }, secure=True, HTTP_ORIGIN=origin) if data is not None else initial)
        request.COOKIES['csrftoken'] = initial.META['CSRF_COOKIE']
        request.user = self.admin if actor is None else actor
        return directory(request)

    def issue(self, revision=0, **kwargs):
        return self.request({'profile_id': str(self.student.pk), 'revision': str(revision), 'action': 'issue'},
                            **kwargs)

    def test_one_click_real_template_and_no_code_on_get_or_retry(self):
        response = self.issue()
        self.assertEqual(response.status_code, 200, response.content)
        match = re.search(r'id="connection-code"[^>]*value="([A-Za-z0-9_-]{43})"', response.content.decode())
        self.assertIsNotNone(match)
        self.assertEqual(AccountGrant.objects.get(profile=self.student).revision, 1)
        self.assertEqual(self.issue().status_code, 409)
        self.assertNotIn(match.group(1).encode(), self.request().content)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(response['Referrer-Policy'], 'same-origin')
        self.assertIn("default-src 'none'", response['Content-Security-Policy'])
        self.assertNotIn(b'<script', response.content)

    def test_revoke_requires_confirmation_and_stale_confirmation_cannot_revoke(self):
        self.issue()
        data = {'profile_id': str(self.student.pk), 'revision': '1', 'action': 'revoke'}
        response = self.request(data)
        self.assertContains(response, 'Xác nhận huỷ kết nối')
        self.assertEqual(AccountGrant.objects.get(profile=self.student).status, 'pending')
        self.assertEqual(self.issue(1).status_code, 200)
        self.assertEqual(self.request(dict(data, confirm='yes')).status_code, 409)
        data.update(revision='2', confirm='yes')
        self.assertEqual(self.request(data).status_code, 200)
        self.assertEqual(AccountGrant.objects.get(profile=self.student).status, 'revoked')
        self.assertFalse(ConnectionCode.objects.exists())

    def test_active_connection_cannot_be_reissued_even_after_exchange_on_same_revision(self):
        _, code = change_grant(self.student.pk, self.admin, 0, 'issue')
        exchange(code, str(uuid.uuid4()))
        self.assertEqual(self.issue(1).status_code, 409)
        grant = AccountGrant.objects.get(profile=self.student)
        self.assertEqual((grant.status, grant.revision), ('active', 1))
        html = self.request(query='?q=directory_student').content.decode()
        self.assertIn('Đã kết nối', html)
        self.assertNotIn('value="issue"', html)
        self.assertIn('value="revoke"', html)
        self.assertEqual(self.request({'profile_id': str(self.student.pk), 'revision': '1',
                                       'action': 'revoke', 'confirm': 'yes'}).status_code, 200)

    def test_permissions_flags_and_csrf(self):
        staff = create_user('directory_staff', is_staff=True)
        for user in (AnonymousUser(), self.student.user, staff):
            self.assertEqual(self.request(actor=user).status_code, 403)
            self.assertEqual(self.issue(actor=user).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(codename='manage_portal_connections'))
        staff = type(staff).objects.get(pk=staff.pk)
        self.assertEqual(self.request(actor=staff).status_code, 200)
        staff.is_active = False
        self.assertEqual(self.request(actor=staff).status_code, 403)
        for config in ({'CSAT_PORTAL_CONNECTIONS_ENABLED': False}, {'CSAT_PORTAL_ACCOUNT_ACCESS_MODE': 'scopes'}):
            with override_settings(**config):
                self.assertEqual(self.issue().status_code, 404)
        self.assertEqual(self.issue(csrf=False).status_code, 403)
        for origin in ('null', 'https://foreign.invalid'):
            self.assertEqual(self.issue(origin=origin).status_code, 403)
        self.assertFalse(AccountGrant.objects.exists())

    def test_expired_pending_inactive_and_escaped_search(self):
        self.issue()
        ConnectionCode.objects.update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        self.assertContains(self.request(query='?q=directory_student'), 'Mã đã hết hạn')
        self.student.user.is_active = False
        self.student.user.save(update_fields=['is_active'])
        self.assertEqual(self.issue(1).status_code, 404)
        html = self.request(query='?q=directory_student').content.decode()
        self.assertIn('Tài khoản bị vô hiệu', html)
        self.assertNotIn('value="issue"', html)
        response = self.request(query='?q=%3Cscript%3E')
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotIn(b'<script>', response.content)
        self.assertContains(response, 'Không tìm thấy')

    def test_pagination_sort_and_bounded_queries(self):
        for index in range(52):
            create_user('paged_%03d' % index)
        # Warm Jinja before measuring. No per-row grant/user/organization queries.
        self.request()
        with CaptureQueriesContext(database) as queries:
            response = self.request(query='?q=paged_&sort=username')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertLessEqual(len(queries), 4)
        self.assertContains(response, 'paged_049')
        self.assertNotContains(response, 'paged_050')
        response = self.request(query='?q=paged_&sort=username&page=2')
        self.assertContains(response, 'paged_050')
        self.assertContains(response, 'paged_051')
        self.assertNotContains(response, 'paged_049')
        self.assertEqual(self.request(query='?sort=invalid&page=invalid').status_code, 200)

    def test_invalid_actions_ids_and_revisions_do_not_mutate(self):
        for data in (
            {'profile_id': 'bad', 'revision': '0', 'action': 'issue'},
            {'profile_id': str(self.student.pk), 'revision': '-1', 'action': 'issue'},
            {'profile_id': str(self.student.pk), 'revision': '0', 'action': 'other'},
        ):
            self.assertEqual(self.request(data).status_code, 422)
        self.assertFalse(AccountGrant.objects.exists())
