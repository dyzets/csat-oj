from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase

from judge.models.tests.util import create_problem, create_problem_group
from judge.views.problem import ProblemList


class ProblemListOrderingTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.group_a = create_problem_group('a', full_name='Category A')
        cls.group_b = create_problem_group('b', full_name='Category B')
        cls.b_easy = create_problem(code='b_easy', group=cls.group_b, points=800, is_public=True)
        cls.a_hard = create_problem(
            code='a_hard', name='First alphabetically', group=cls.group_a, points=1800, is_public=True,
        )
        cls.a_easy_first = create_problem(
            code='a_easy_first', name='Zulu', group=cls.group_a, points=800, is_public=True,
        )
        cls.a_easy_second = create_problem(
            code='a_easy_second', name='Alpha', group=cls.group_a, points=800, is_public=True,
        )
        cls.a_medium = create_problem(code='a_medium', group=cls.group_a, points=1200, is_public=True)
        create_problem(code='private', group=cls.group_a, points=800, is_public=False)

    def get_list(self, query=None, **view_options):
        request = RequestFactory().get('/problems/', query or {})
        request.user = AnonymousUser()
        request.session = {}
        request.LANGUAGE_CODE = 'en'
        response = ProblemList.as_view(**view_options)(request)
        self.assertEqual(response.status_code, 200)
        return list(response.context_data['problems'])

    def test_default_and_invalid_order_group_then_difficulty(self):
        expected = [self.a_easy_first, self.a_easy_second, self.a_medium, self.a_hard, self.b_easy]
        for query in ({}, {'order': 'invalid'}):
            with self.subTest(query=query):
                self.assertEqual(self.get_list(query), expected)

    def test_explicit_descending_category_keeps_difficulty_ascending(self):
        self.assertEqual(self.get_list({'order': '-group'}), [
            self.b_easy, self.a_easy_first, self.a_easy_second, self.a_medium, self.a_hard,
        ])

    def test_explicit_points_sort_still_overrides_category(self):
        self.assertEqual(self.get_list({'order': '-points'}), [
            self.a_hard, self.a_medium, self.b_easy, self.a_easy_first, self.a_easy_second,
        ])

    def test_category_filter_keeps_difficulty_and_stable_ties(self):
        self.assertEqual(self.get_list({'category': self.group_a.pk}), [
            self.a_easy_first, self.a_easy_second, self.a_medium, self.a_hard,
        ])

    def test_pagination_preserves_equal_difficulty_order(self):
        self.assertEqual(self.get_list(paginate_by=1), [self.a_easy_first])
        self.assertEqual(self.get_list({'page': 2}, paginate_by=1), [self.a_easy_second])
        self.assertEqual(self.get_list({'page': 3}, paginate_by=1), [self.a_medium])
