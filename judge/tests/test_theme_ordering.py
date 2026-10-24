import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from judge.utils.theme import ordered_theme


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class ThemeOrderingTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.client_id = 'f1f044d6-0985-4bf2-829e-4b35b18e3469'
        self.saved = []

        @ordered_theme
        def save(request):
            self.saved.append(request.POST['theme'])
            return JsonResponse({'theme': request.POST['theme']})
        self.view = save

    def request(self, revision=2, theme='dark', **extra):
        request = self.factory.post('/set-theme/', dict(
            theme=theme, theme_client=self.client_id, theme_revision=revision, **extra,
        ))
        request.user = SimpleNamespace(is_authenticated=False)
        return request

    def test_older_request_cannot_overwrite_newer_choice(self):
        self.view(self.request())
        response = self.view(self.request(1, 'light'))
        self.assertEqual(self.saved, ['dark'])
        self.assertEqual(json.loads(response.content), {'theme': 'dark', 'stale': True})
        self.assertEqual(response['Cache-Control'], 'private, no-store')

    def test_account_changed_tab_cannot_write_another_account(self):
        response = self.view(self.request(theme_account='42'))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.saved, [])

    def test_busy_guest_retries_without_writing(self):
        cache.set('csat:theme:guest:%s:lock' % self.client_id, True)
        response = self.view(self.request())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.saved, [])

    def test_invalid_revision_is_rejected(self):
        for revision in (0, -1, 'invalid', 2 ** 53):
            with self.subTest(revision=revision):
                self.assertEqual(self.view(self.request(revision)).status_code, 400)
        self.assertEqual(self.saved, [])

    def test_legacy_form_still_works(self):
        request = self.factory.post('/set-theme/', {'theme': 'light'})
        request.user = SimpleNamespace(is_authenticated=False)
        self.assertEqual(self.view(request).status_code, 200)
        self.assertEqual(self.saved, ['light'])

    def test_profile_lock_is_taken_before_ordering_and_write(self):
        class Profile:
            objects = MagicMock()
            pk = 12
        request = self.request(theme_account='7')
        request.user = SimpleNamespace(is_authenticated=True, pk=7)
        request.profile = Profile()
        with patch('judge.utils.theme.transaction.atomic'):
            self.assertEqual(self.view(request).status_code, 200)
        Profile.objects.select_for_update.assert_called_once_with()
        Profile.objects.select_for_update.return_value.get.assert_called_once_with(pk=12)
        self.assertEqual(self.saved, ['dark'])
