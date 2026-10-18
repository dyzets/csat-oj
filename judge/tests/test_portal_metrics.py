from django.test import TestCase
from django.utils import timezone

from judge.csat_portal.api import contest_summary, export_student, student_summary
from judge.models import Contest, ContestParticipation, ContestProblem, ContestSubmission, Language, Submission
from judge.models.tests.util import create_contest, create_problem, create_user


class PortalMetricsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = create_user('portal_student').profile
        cls.other = create_user('portal_other').profile
        cls.language = Language.get_default_language()
        cls.problem = create_problem('portal_public', is_public=True, points=100)
        cls.hidden = create_problem('portal_hidden', is_public=False, points=500)
        cls.contest = create_contest(
            'portal_contest', is_visible=True, format_name='icpc',
            start_time=timezone.now() - timezone.timedelta(days=2),
            end_time=timezone.now() - timezone.timedelta(days=1),
        )
        cls.contest_problem = ContestProblem.objects.create(
            contest=cls.contest, problem=cls.problem, order=0, points=100,
        )
        cls.participation = ContestParticipation.objects.create(
            contest=cls.contest, user=cls.student, score=100, cumtime=20, tiebreaker=0,
        )
        ContestParticipation.objects.create(
            contest=cls.contest, user=cls.other, score=100, cumtime=20, tiebreaker=0,
        )

    def submit(self, problem=None, user=None, **kwargs):
        data = {'problem': problem or self.problem, 'user': user or self.student,
                'language': self.language, 'status': 'D', 'result': 'AC', 'points': 100}
        data.update(kwargs)
        return Submission.objects.create(**data)

    def test_practice_deduplication_scope_and_rejudge(self):
        first = self.submit()
        second = self.submit()
        self.submit(problem=self.hidden, points=500)
        self.submit(user=self.other)
        self.submit(contest_object=self.contest)
        self.submit(status='G', result=None, points=200)
        metrics = student_summary(self.student)['metrics']
        self.assertEqual((metrics['submissions'], metrics['attempted'], metrics['solved'], metrics['points']),
                         (3, 1, 1, 100))
        Submission.objects.filter(pk__in=(first.pk, second.pk)).update(result='WA', points=0)
        self.assertEqual(student_summary(self.student)['metrics']['solved'], 0)
        self.assertEqual(student_summary(self.student)['metrics']['points'], 0)

    def test_pretests_and_deleted_problems_not_counted_as_solved(self):
        self.submit(is_pretested=True)
        self.assertEqual(student_summary(self.student)['metrics']['solved'], 0)
        self.problem.deleted_at = timezone.now()
        self.problem.save(update_fields=['deleted_at'])
        self.assertEqual(student_summary(self.student)['metrics']['submissions'], 0)

    def test_contest_ties_virtual_exclusion_and_exact_score(self):
        virtual = create_user('portal_virtual').profile
        ContestParticipation.objects.create(contest=self.contest, user=virtual, score=1000, virtual=1)
        result = contest_summary(self.student, self.contest.key)
        self.assertEqual(result['status'], 'available')
        self.assertEqual(result['metrics']['rank'], 1)
        self.assertEqual(result['metrics']['participants'], 2)
        self.assertEqual(result['metrics']['score'], self.participation.score)
        ContestParticipation.objects.filter(user=self.other).update(cumtime=10)
        self.assertEqual(contest_summary(self.student, self.contest.key)['metrics']['rank'], 2)

    def test_contest_counts_only_live_participation_and_deduplicates(self):
        for _ in range(2):
            submission = self.submit(contest_object=self.contest)
            ContestSubmission.objects.create(
                participation=self.participation, problem=self.contest_problem, submission=submission, points=100,
            )
        self.submit()  # Practice AC is not an extra contest solve.
        result = contest_summary(self.student, self.contest.key)['metrics']
        self.assertEqual((result['submissions'], result['solved'], result['total']), (2, 1, 1))

    def test_unreleased_hidden_and_frozen_contests_withhold_metrics(self):
        scenarios = (
            {'end_time': timezone.now() + timezone.timedelta(days=1)},
            {'is_visible': False},
            {'scoreboard_visibility': Contest.SCOREBOARD_HIDDEN},
            {'frozen_last_minutes': 60},
        )
        for changes in scenarios:
            with self.subTest(changes=changes):
                Contest.objects.filter(pk=self.contest.pk).update(**changes)
                result = contest_summary(self.student, self.contest.key)
                self.assertEqual(result['status'], 'withheld')
                self.assertIsNone(result['metrics'])
                Contest.objects.filter(pk=self.contest.pk).update(
                    end_time=self.contest.end_time, is_visible=True,
                    scoreboard_visibility=Contest.SCOREBOARD_VISIBLE, frozen_last_minutes=0,
                )

    def test_missing_participation_and_disqualification_are_not_zero_scores(self):
        new_student = create_user('portal_no_contest').profile
        result = contest_summary(new_student, self.contest.key)
        self.assertEqual(result['status'], 'not_participated')
        self.assertIsNone(result['metrics'])
        ContestParticipation.objects.filter(pk=self.participation.pk).update(is_disqualified=True)
        result = contest_summary(self.student, self.contest.key)
        self.assertEqual(result['status'], 'disqualified')
        self.assertIsNone(result['metrics'])

    def test_stable_identity_survives_username_change_without_contact_data(self):
        self.student.user.username = 'renamed_student'
        self.student.user.save(update_fields=['username'])
        result = export_student(self.student.pk)
        self.assertEqual(result['account'], {'profile_id': self.student.pk, 'username': 'renamed_student'})
        self.assertNotIn('email', result)
        self.assertNotIn('phone_number', result)
