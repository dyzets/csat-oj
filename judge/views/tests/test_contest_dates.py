from calendar import month_name
from datetime import datetime, timezone as datetime_timezone

import pytz
from django.template import engines
from django.test import TestCase
from django.utils import timezone, translation
from django_jinja.backend import Jinja2

from judge.forms import ContestForm
from judge.models import Contest
from judge.models.tests.util import create_user


class ContestDateRoundTripTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = create_user('contest_date_editor', user_permissions=('add_contest',))

    def test_month_survives_form_database_and_localized_rendering(self):
        local_timezone = pytz.timezone('Asia/Ho_Chi_Minh')
        backend = next(engine for engine in engines.all() if isinstance(engine, Jinja2))
        template = backend.from_string(
            '{{ contest.start_time|date("Y-m-d H:i:s O") }}|'
            '{{ contest.start_time|date("F") }}',
        )
        for language in ('en', 'vi'):
            with translation.override(language), timezone.override(local_timezone):
                for month in range(1, 13):
                    with self.subTest(language=language, month=month):
                        value = '2026-%02d-14 12:00:00' % month
                        form = ContestForm({
                            'key': 'date_%s_%02d' % (language, month),
                            'name': 'Contest date round trip',
                            'start_time': value,
                            'end_time': '2026-%02d-14 15:00:00' % month,
                            'format_name': 'default',
                            'scoreboard_visibility': Contest.SCOREBOARD_VISIBLE,
                        }, user=self.editor)
                        self.assertTrue(form.is_valid(), form.errors.as_json())

                        contest = form.save()
                        contest.refresh_from_db()

                        self.assertEqual(
                            contest.start_time.astimezone(datetime_timezone.utc),
                            datetime(2026, month, 14, 5, tzinfo=datetime_timezone.utc),
                        )
                        self.assertEqual(
                            template.render({'contest': contest}),
                            '%s +0700|%s' % (value, translation.gettext(month_name[month])),
                        )
                        edit_form = ContestForm(instance=contest, user=self.editor)
                        self.assertIn('value="%s"' % value, str(edit_form['start_time']))
