from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature

from csat_onboarding.models import Welcome
from csat_onboarding.signals import welcome_new_user


CONFIG = {
    'CSAT_WELCOME_ENABLED': True,
    'ROOT_URLCONF': 'csat_onboarding.tests.urls',
    'MIDDLEWARE': [
        'django.contrib.sessions.middleware.SessionMiddleware',
        'django.contrib.auth.middleware.AuthenticationMiddleware',
        'django.middleware.csrf.CsrfViewMiddleware',
    ],
}
ENDPOINT = '/csat/welcome/claim/'


@override_settings(**CONFIG)
class WelcomeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('new-student')
        self.client.force_login(self.user)

    def test_once_per_session_three_sessions_per_account(self):
        for _ in range(3):
            client = Client()
            client.force_login(self.user)
            self.assertTrue(client.post(ENDPOINT).json()['show'])
            self.assertFalse(client.post(ENDPOINT).json()['show'])
        self.assertFalse(self.client.post(ENDPOINT).json()['show'])
        self.assertEqual(len(Welcome.objects.get(user=self.user).sessions), 3)

    def test_existing_accounts_and_raw_import_are_not_backfilled(self):
        with override_settings(CSAT_WELCOME_ENABLED=False):
            old = get_user_model().objects.create_user('old-student')
        welcome_new_user(get_user_model(), old, created=False)
        welcome_new_user(get_user_model(), old, created=True, raw=True)
        self.client.force_login(old)
        self.assertFalse(self.client.post(ENDPOINT).json()['show'])
        self.assertFalse(Welcome.objects.filter(user=old).exists())

    def test_creation_signal_is_idempotent_and_account_scoped(self):
        welcome_new_user(get_user_model(), self.user, created=True)
        self.assertEqual(Welcome.objects.filter(user=self.user).count(), 1)
        self.client.post(ENDPOINT)
        other = get_user_model().objects.create_user('other-student')
        self.client.force_login(other)
        self.assertTrue(self.client.post(ENDPOINT).json()['show'])
        self.assertEqual(len(Welcome.objects.get(user=self.user).sessions), 1)

    def test_auth_csrf_post_and_private_response(self):
        self.assertEqual(Client().post(ENDPOINT).status_code, 401)
        self.assertEqual(self.client.get(ENDPOINT).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        # VNOJ's CSRF failure page redirects; Django's default returns 403.
        self.assertIn(client.post(ENDPOINT).status_code, (302, 403))
        self.assertEqual(Welcome.objects.get(user=self.user).sessions, [])
        token = client.get('/test-csrf/').json()['token']
        response = client.post(ENDPOINT, HTTP_X_CSRFTOKEN=token)
        self.assertTrue(response.json()['show'])
        self.assertIn('private', response['Cache-Control'])
        self.assertIn('no-store', response['Cache-Control'])
        with override_settings(CSAT_WELCOME_ENABLED=False):
            self.assertEqual(self.client.post(ENDPOINT).status_code, 404)
        self.assertEqual(self.client.get('/ho-tro/').status_code, 404)


@override_settings(**CONFIG)
class WelcomeConcurrencyTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_two_sessions_cannot_claim_fourth_display(self):
        user = get_user_model().objects.create_user('concurrent-student')
        Welcome.objects.filter(user=user).update(sessions=['first', 'second'])
        clients = [Client(), Client()]
        for client in clients:
            client.force_login(user)
        barrier = Barrier(2)

        def claim(client):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return client.post(ENDPOINT).json()['show']
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(claim, clients))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(len(Welcome.objects.get(user=user).sessions), 3)
