import re
from pathlib import Path

from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings

from csat_portal_access.models import AccountGrant, ConnectionCode
from csat_portal_access.services import digest
from csat_portal_access.tests.test_connections import SETTINGS
from csat_portal_access.views import connection
from judge.models.tests.util import create_user


TEMPLATES = [{
    'BACKEND': 'django_jinja.backend.Jinja2',
    'DIRS': [str(Path(__file__).resolve().parents[2] / 'templates')],
    'APP_DIRS': False,
    'OPTIONS': {'match_extension': '.html', 'autoescape': True},
}]


@override_settings(**dict(SETTINGS, TEMPLATES=TEMPLATES, ROOT_URLCONF='csat_portal_access.tests.urls'))
class ConnectionTemplateTests(TestCase):
    def test_confirmed_post_displays_issued_code_only_in_post_response(self):
        admin = create_user('issue_render_admin', is_staff=True, is_superuser=True)
        target = create_user('issue_render_student').profile
        factory = RequestFactory()
        initial = factory.get('/', secure=True)
        initial.user = admin
        csrf = get_token(initial)
        initial_response = connection(initial, target.pk)
        self.assertEqual(initial_response.status_code, 200)
        self.assertEqual(initial_response['Referrer-Policy'], 'same-origin')
        request = factory.post('/', {
            'action': 'issue', 'revision': '0', 'confirm': 'yes', 'csrfmiddlewaretoken': csrf,
        }, secure=True, HTTP_ORIGIN='https://testserver')
        request.user = admin
        request.COOKIES['csrftoken'] = initial.META['CSRF_COOKIE']
        response = connection(request, target.pk)
        self.assertEqual(response.status_code, 200)
        match = re.search(r'id="connection-code"[^>]*value="([A-Za-z0-9_-]{43})"', response.content.decode())
        self.assertIsNotNone(match)
        grant = AccountGrant.objects.get(profile=target)
        self.assertEqual(grant.status, 'pending')
        self.assertTrue(ConnectionCode.objects.filter(grant=grant, digest=digest(match.group(1))).exists())
        self.assertIn('no-store', response['Cache-Control'])
        self.assertNotIn(b'id="connection-code"', connection(initial, target.pk).content)

    def test_null_and_foreign_origins_remain_rejected(self):
        admin = create_user('origin_admin', is_staff=True, is_superuser=True)
        target = create_user('origin_student').profile
        factory = RequestFactory()
        initial = factory.get('/', secure=True)
        csrf = get_token(initial)
        for origin in ('null', 'https://foreign.invalid'):
            request = factory.post('/', {
                'action': 'issue', 'revision': '0', 'confirm': 'yes', 'csrfmiddlewaretoken': csrf,
            }, secure=True, HTTP_ORIGIN=origin)
            request.user = admin
            request.COOKIES['csrftoken'] = initial.META['CSRF_COOKIE']
            self.assertEqual(connection(request, target.pk).status_code, 403)
        self.assertFalse(AccountGrant.objects.filter(profile=target).exists())

    def test_real_jinja_template_escapes_identity_and_contains_csrf(self):
        user = create_user('render_admin', is_staff=True, is_superuser=True)
        target = create_user('render_student').profile
        request = RequestFactory().get('/')
        request.user = user
        response = connection(request, target.pk)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'csrfmiddlewaretoken', response.content)
        self.assertNotIn(b'<script', response.content)
        target.user.username = '<img src=x onerror=alert(1)>'
        html = render_to_string('csat_portal_access/connection.html', {
            'title': 'CSAT', 'target': target, 'grant': None, 'code': 'x' * 43, 'error': None,
        }, request=request)
        self.assertIn('&lt;img', html)
        self.assertNotIn('<img', html)
        self.assertIn('https://portal.csatoj.vn/admin/oj', html)

    def test_profile_button_is_hidden_when_disabled_or_not_staff(self):
        user = create_user('render_button', is_staff=True, is_superuser=True)
        request = RequestFactory().get('/')
        request.user = user

        def button():
            return render_to_string('csat_portal_access/profile-button.html',
                                    {'request': request, 'user': user.profile})

        self.assertIn('connections/', button())
        with override_settings(CSAT_PORTAL_CONNECTIONS_ENABLED=False):
            self.assertNotIn('<a', button())
        user.is_staff = False
        self.assertNotIn('<a', button())
