"""Read-only account export; Portal owns student, class and session bindings."""
import json
from datetime import datetime, timezone as datetime_timezone
from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.db.models import Count, Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.functional import cached_property

from judge.csat_portal.activity import submission_activity
from judge.csat_portal.config import account_access_mode, accounts_enabled
from judge.csat_portal.v2 import APIError, PortalV2


def configured_ids(name):
    values = getattr(settings, name, ())
    if not isinstance(values, (tuple, list, set)):
        raise APIError('not_configured', 503)
    try:
        if any(isinstance(value, bool) or not str(value).isdigit() for value in values):
            raise ValueError
        result = {int(value) for value in values}
        if any(value < 1 for value in result):
            raise ValueError
        return result
    except (TypeError, ValueError):
        raise APIError('not_configured', 503)


def exportable_profiles():
    from judge.models import Profile

    if account_access_mode() == 'grants':
        return Profile.objects.filter(user__is_active=True, csat_portal_grant__status='active').select_related('user')
    students = configured_ids('CSAT_PORTAL_STUDENT_IDS')
    organizations = configured_ids('CSAT_PORTAL_ORGANIZATION_IDS')
    # These scopes select accounts, not the content those accounts may see.
    return Profile.objects.filter(user__is_active=True).filter(
        Q(pk__in=students) | Q(organizations__pk__in=organizations),
    ).select_related('user').distinct()


def get_profile(profile_id=None, username=None):
    lookup = {'pk': profile_id} if profile_id is not None else {'user__username': username}
    profile = exportable_profiles().filter(**lookup).first()
    # MySQL username collation may be case-insensitive; require exact confirmation.
    if profile is None or (username is not None and profile.user.username != username):
        raise APIError('account_unavailable', 404)
    return profile


def account_identity(profile):
    return {'profile_id': profile.pk, 'username': profile.user.username,
            'url': '/user/' + quote(profile.user.username, safe='')}


def organization_identity(organization):
    return {'organization_id': organization.pk, 'slug': organization.slug, 'name': organization.name,
            'url': '/organization/' + quote(organization.slug, safe='')}


def read_filters(request):
    result = {}
    for name in ('from', 'until'):
        value = request.GET.get(name)
        if value is not None:
            try:
                parsed = parse_datetime(value)
            except ValueError:
                parsed = None
            if parsed is None or timezone.is_naive(parsed):
                raise APIError('invalid_date_range')
            result[name] = parsed
    if 'from' in result and 'until' in result and result['from'] >= result['until']:
        raise APIError('invalid_date_range')
    return result


def date_filter(queryset, field, filters):
    if 'from' in filters:
        queryset = queryset.filter(**{field + '__gte': filters['from']})
    if 'until' in filters:
        queryset = queryset.filter(**{field + '__lt': filters['until']})
    return queryset


def paginate(queryset, request, context):
    """Stable descending primary-key order, with a cursor bound to account/filter."""
    try:
        limit = int(request.GET.get('limit', '20'))
    except ValueError:
        raise APIError('invalid_limit')
    if not 1 <= limit <= 100:
        raise APIError('invalid_limit')
    token = request.GET.get('cursor')
    if token:
        if len(token) > 2048:
            raise APIError('invalid_cursor')
        try:
            cursor = signing.loads(token, salt='csat-account-page', max_age=86400)
            if (not isinstance(cursor, dict) or cursor.get('context') != context or
                    type(cursor.get('after')) is not int or cursor['after'] < 1):
                raise ValueError
        except (signing.BadSignature, ValueError, TypeError):
            raise APIError('invalid_cursor')
        queryset = queryset.filter(pk__lt=cursor['after'])
    rows = list(queryset.order_by('-pk')[:limit + 1])
    next_cursor = signing.dumps({'after': rows[limit - 1].pk, 'context': context},
                                salt='csat-account-page') if len(rows) > limit else None
    return rows[:limit], next_cursor


def participation_state(participation):
    if participation.pre_registered:
        return 'registered'
    if participation.start > timezone.now():
        return 'not_started'
    if participation.is_disqualified:
        return 'disqualified'
    return 'completed' if participation.ended else 'in_progress'


def scoreboard_state(contest, live_participation=None):
    """Never use an admin service credential to bypass the published scoreboard."""
    from judge.models import Contest

    if not contest.is_visible or not contest.can_join or contest.scoreboard_visibility == Contest.SCOREBOARD_HIDDEN:
        return 'withheld'
    visible = contest.show_scoreboard or (
        contest.scoreboard_visibility == Contest.SCOREBOARD_AFTER_PARTICIPATION and
        live_participation is not None and not live_participation.pre_registered and live_participation.ended
    )
    if not visible:
        return 'withheld'
    return 'frozen' if contest.is_frozen else 'available'


def submission_metrics(queryset):
    solved = Q(status='D', result='AC', is_pretested=False) & (
        Q(contest__isnull=True) | Q(contest__is_pretest=False)
    )
    return queryset.aggregate(
        submission_count=Count('pk'), attempted_count=Count('problem_id', distinct=True),
        solved_count=Count('problem_id', distinct=True, filter=solved), last_submission_at=Max('date'),
    )


def roster_revisions(body, roster):
    """Missing bindings fail closed; malformed supplied bindings are caller errors."""
    if account_access_mode() != 'grants':
        return None
    entries = body.get('roster_grants', [])
    if not isinstance(entries, list) or len(entries) > 200:
        raise APIError('invalid_roster_grants')
    revisions = {}
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {'profile_id', 'revision'} or
                any(type(entry[key]) is not int or entry[key] < 1 for key in ('profile_id', 'revision')) or
                entry['profile_id'] not in roster or entry['profile_id'] in revisions):
            raise APIError('invalid_roster_grants')
        revisions[entry['profile_id']] = entry['revision']
    return revisions


def roster_is_current(roster, revisions):
    if revisions is None:
        return exportable_profiles().filter(pk__in=roster).count() == len(roster)
    if len(revisions) != len(roster):
        return False
    from csat_portal_access.models import AccountGrant

    current = dict(AccountGrant.objects.filter(
        profile_id__in=roster, status='active', profile__user__is_active=True,
    ).values_list('profile_id', 'revision'))
    return current == revisions


class AccountData:
    def __init__(self, profile):
        from judge.models import Contest, ContestParticipation

        self.profile = profile
        # Uses the student's existing VNOJ visibility rules, including private invitations.
        self.contests = Contest.get_visible_contests(profile.user).distinct()
        self.participations = ContestParticipation.objects.filter(
            user=profile, contest__in=self.contests,
        ).select_related('contest', 'contest__organization', 'rating').defer('contest__description', 'format_data')

    @cached_property
    def learning_scope(self):
        from judge.models import Contest, ContestParticipation, Problem, Submission

        # Visit each contest once, regardless of the number/size of virtual attempts.
        # Only an AFTER_PARTICIPATION board needs the student's live timing record.
        live = {part.contest_id: part for part in self.participations.filter(
            virtual=ContestParticipation.LIVE, contest__scoreboard_visibility=Contest.SCOREBOARD_AFTER_PARTICIPATION,
        ).select_related(None).only('id', 'contest_id', 'real_start', 'virtual').iterator(chunk_size=200)}
        history = self.contests.filter(pk__in=self.participations.values('contest_id')).only(
            'id', 'is_visible', 'start_time', 'end_time', 'time_limit', 'scoreboard_visibility',
            'frozen_last_minutes', 'format_name', 'format_config',
        )
        readable, limited = set(), False
        for contest in history.iterator(chunk_size=200):
            participation = live.get(contest.pk)
            if participation is not None:
                participation.contest = contest
            state = scoreboard_state(contest, participation)
            if state == 'available':
                readable.add(contest.pk)
            else:
                limited = True
        visible_problems = Problem.get_visible_problems(self.profile.user)
        submissions = Submission.objects.filter(
            user=self.profile, problem__deleted_at__isnull=True,
        )
        practice = submissions.filter(contest_object__isnull=True, contest__isnull=True,
                                      problem__in=visible_problems)
        # Contest-only problems may be private while their published scoreboard is readable.
        contest_attempts = Q(contest_object_id__in=readable, contest__participation__user=self.profile,
                             contest__participation__contest_id__in=readable)
        total = submissions.filter(
            Q(pk__in=practice.values('pk')) | contest_attempts,
        )
        return practice, total, limited

    def learning(self, filters):
        from judge.models import Problem

        practice, total, limited = self.learning_scope
        practice = date_filter(practice, 'date', filters)
        total = date_filter(total, 'date', filters)
        return {
            'scope': 'currently_accessible_learning',
            'public_practice': submission_metrics(practice.filter(problem__in=Problem.get_public_problems())),
            'practice': submission_metrics(practice),
            'learning_total': dict(submission_metrics(total), status='limited' if limited else 'available'),
        }

    def summary(self, filters):
        from judge.models import Profile

        profile = self.profile
        ranked = Profile.objects.filter(is_unlisted=False)
        epoch = datetime(1970, 1, 1, tzinfo=datetime_timezone.utc)
        following_day = datetime(1970, 1, 2, tzinfo=datetime_timezone.utc)
        history = date_filter(self.participations, 'contest__start_time', filters)
        started = history.exclude(real_start__gte=epoch, real_start__lt=following_day).filter(
            contest__start_time__lte=timezone.now(), real_start__lte=timezone.now(),
        )
        base = '/api/csat/v2/accounts/%d/' % profile.pk
        performance_rank = None if profile.is_unlisted else ranked.filter(
            performance_points__gt=profile.performance_points,
        ).count() + 1
        rating_rank = None if profile.is_unlisted or profile.rating is None else ranked.filter(
            rating__gt=profile.rating,
        ).count() + 1
        return {
            'account': account_identity(profile),
            'learning': self.learning(filters),
            'activity': submission_activity(self.learning_scope[1], filters, limited=self.learning_scope[2]),
            'site': {
                'scope': 'oj_profile', 'points': profile.points, 'performance_points': profile.performance_points,
                'problem_count': profile.problem_count, 'rating': profile.rating,
                'performance_rank': performance_rank, 'rating_rank': rating_rank,
                'rank_status': 'unlisted' if profile.is_unlisted else 'listed',
            },
            'counts': {
                'organizations': profile.organizations.count(),
                'live_contests': started.filter(virtual=0).values('contest_id').distinct().count(),
                'virtual_participations': started.filter(virtual__gt=0).count(),
                'registered_contests': history.filter(real_start__gte=epoch, real_start__lt=following_day).count(),
            },
            'links': {'organizations': base + 'organizations/', 'contests': base + 'contests/'},
        }

    def contest_result(self, contest, participation, live_participation=None, roster=None):
        from judge.models import ContestParticipation, ContestSubmission

        status = scoreboard_state(contest, live_participation)
        organization = organization_identity(contest.organization) if contest.organization_id else None
        result = {
            'contest': {'contest_id': contest.pk, 'key': contest.key, 'name': contest.name,
                        'url': '/contest/' + quote(contest.key, safe=''), 'start_time': contest.start_time,
                        'end_time': contest.end_time, 'format': contest.format_name,
                        'organization': organization},
            'status': status, 'participation': None, 'metrics': None, 'rating': None,
        }
        if participation is None:
            result['status'] = 'not_participated' if status != 'withheld' else status
            return result
        mode = 'live' if participation.live else ('spectate' if participation.spectate else 'virtual')
        state = participation_state(participation)
        result['participation'] = {'participation_id': participation.pk, 'mode': mode,
                                   'virtual_index': participation.virtual if participation.virtual > 0 else None,
                                   'state': state,
                                   'start_time': None if participation.pre_registered else participation.start,
                                   'end_time': participation.end_time}
        if status == 'withheld' or state in ('registered', 'not_started', 'disqualified') or participation.spectate:
            return result
        fields = ('frozen_score', 'frozen_cumtime', 'frozen_tiebreaker') if status == 'frozen' else (
            'score', 'cumtime', 'tiebreaker',
        )
        score, cumtime, tiebreaker = (getattr(participation, field) for field in fields)
        metrics = {'score': score, 'cumtime': cumtime, 'contest_rank': None, 'contest_participants': None,
                   'rank_scope': 'live' if participation.live else 'unranked_virtual',
                   'class_rank': None, 'class_participants': None, 'submission_count': None,
                   'attempted_count': None, 'solved_count': None,
                   'assigned_count': contest.contest_problems.filter(problem__deleted_at__isnull=True).count()}
        if participation.live:
            peers = ContestParticipation.objects.filter(contest=contest, virtual=0, is_disqualified=False)
            better = (Q(**{fields[0] + '__gt': score}) |
                      Q(**{fields[0]: score, fields[1] + '__lt': cumtime}) |
                      Q(**{fields[0]: score, fields[1]: cumtime, fields[2] + '__lt': tiebreaker}))
            aggregates = {'participants': Count('pk'), 'better': Count('pk', filter=better)}
            if roster is not None:
                aggregates.update(class_participants=Count('pk', filter=Q(user_id__in=roster)),
                                  class_better=Count('pk', filter=Q(user_id__in=roster) & better))
            ranks = peers.aggregate(**aggregates)
            metrics.update(contest_rank=ranks['better'] + 1, contest_participants=ranks['participants'])
            if roster is not None:
                metrics.update(class_rank=ranks['class_better'] + 1, class_participants=ranks['class_participants'])
        if status == 'available':
            attempts = ContestSubmission.objects.filter(
                participation=participation, submission__user=self.profile, problem__problem__deleted_at__isnull=True,
            )
            metrics.update(attempts.aggregate(
                submission_count=Count('pk'), attempted_count=Count('problem__problem_id', distinct=True),
                solved_count=Count('problem__problem_id', distinct=True, filter=Q(
                    submission__status='D', submission__result='AC', submission__is_pretested=False, is_pretest=False,
                )),
            ))
            rating = getattr(participation, 'rating', None)
            if rating is not None:
                result['rating'] = {'value': rating.rating, 'rated_at': rating.last_rated}
        result['metrics'] = metrics
        return result

    def contest_page(self, request, filters, key=None):
        from judge.models import ContestParticipation

        queryset = date_filter(self.participations, 'contest__start_time', filters)
        if key is not None:
            queryset = queryset.filter(contest__key=key)
            if not queryset.exists():
                raise APIError('contest_unavailable', 404)
        mode = request.GET.get('mode', 'all')
        if mode not in ('all', 'live', 'virtual', 'spectate'):
            raise APIError('invalid_mode')
        if mode == 'live':
            queryset = queryset.filter(virtual=0)
        elif mode == 'virtual':
            queryset = queryset.filter(virtual__gt=0)
        elif mode == 'spectate':
            queryset = queryset.filter(virtual=ContestParticipation.SPECTATE)
        context = [self.profile.pk, 'contests', key, mode, {k: v.isoformat() for k, v in filters.items()}]
        rows, cursor = paginate(queryset, request, context)
        live = {part.contest_id: part for part in self.participations.filter(
            contest_id__in={part.contest_id for part in rows}, virtual=0,
        )}
        return {'account': account_identity(self.profile),
                'items': [self.contest_result(part.contest, part, live.get(part.contest_id)) for part in rows],
                'next_cursor': cursor}

    def class_results(self, body):
        from judge.models import ContestProblem, Submission

        if not isinstance(body, dict) or type(body.get('roster_complete')) is not bool:
            raise APIError('invalid_roster')
        contests, roster = body.get('contest_ids'), body.get('roster_profile_ids')
        for values, maximum in ((contests, 20), (roster, 200)):
            if (not isinstance(values, list) or not 1 <= len(values) <= maximum or
                    any(type(value) is not int or value < 1 for value in values) or len(set(values)) != len(values)):
                raise APIError('invalid_batch')
        if self.profile.pk not in roster:
            raise APIError('student_not_in_roster')
        revisions = roster_revisions(body, roster)
        complete = body['roster_complete'] and roster_is_current(roster, revisions)
        visible = list(self.contests.filter(pk__in=contests).select_related('organization')
                       .order_by('start_time', 'pk'))
        if len(visible) != len(contests):
            raise APIError('contest_unavailable', 404)
        parts = {part.contest_id: part for part in self.participations.filter(contest_id__in=contests, virtual=0)}
        results = [self.contest_result(contest, parts.get(contest.pk), parts.get(contest.pk),
                                       roster if complete else None) for contest in visible]
        readable = [contest.pk for contest in visible
                    if scoreboard_state(contest, parts.get(contest.pk)) == 'available']
        counted = [part.pk for part in parts.values() if part.contest_id in readable and
                   participation_state(part) in ('in_progress', 'completed')]
        attempts = Submission.objects.filter(user=self.profile, contest__participation_id__in=counted,
                                             problem__deleted_at__isnull=True)
        totals = submission_metrics(attempts)
        totals['assigned_count'] = ContestProblem.objects.filter(
            contest_id__in=readable, problem__deleted_at__isnull=True,
        ).values('problem_id').distinct().count()
        totals['status'] = 'available' if len(readable) == len(visible) else 'limited'
        if complete and not roster_is_current(roster, revisions):
            complete = False
            for result in results:
                if result['metrics']:
                    result['metrics']['class_rank'] = None
                    result['metrics']['class_participants'] = None
        return {'account': account_identity(self.profile), 'roster_complete': complete,
                'class_rank_basis': 'portal_roster', 'contests': results, 'totals': totals}


class AccountAPI(PortalV2):
    http_method_names = ['get']
    enabled_setting = 'CSAT_PORTAL_ACCOUNTS_ENABLED'
    require_manage_key = False
    section = 'summary'

    def is_enabled(self):
        return accounts_enabled()

    def get(self, request, profile_id=None, contest_key=None):
        return self.guarded_read(request, profile_id, lambda: self.read(request, profile_id, contest_key))

    def guarded_read(self, request, profile_id, operation):
        if account_access_mode() != 'grants' or profile_id is None:
            return operation()
        from csat_portal_access.services import require_revision

        raw = request.headers.get('X-CSAT-Grant-Revision', '')
        revision = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 10 else None
        require_revision(profile_id, revision)
        result = operation()
        require_revision(profile_id, revision)
        return result

    def read(self, request, profile_id=None, contest_key=None):
        if self.section == 'resolve':
            username = request.GET.get('username', '')
            if not 1 <= len(username) <= 150 or username != username.strip():
                raise APIError('invalid_username')
            return account_identity(get_profile(username=username))
        profile = get_profile(profile_id=profile_id)
        if self.section == 'organizations':
            rows, cursor = paginate(profile.organizations.all(), request, [profile.pk, 'organizations'])
            return {'account': account_identity(profile), 'items': [organization_identity(org) for org in rows],
                    'next_cursor': cursor}
        data = AccountData(profile)
        filters = read_filters(request)
        if self.section == 'contests':
            return data.contest_page(request, filters, contest_key)
        return data.summary(filters)


class AccountClassResultsAPI(AccountAPI):
    http_method_names = ['post']

    def post(self, request, profile_id):
        return self.guarded_read(request, profile_id, lambda: self.read_class_results(request, profile_id))

    def read_class_results(self, request, profile_id):
        profile = get_profile(profile_id=profile_id)
        if len(request.body) > 16384:
            raise APIError('payload_too_large', 413)
        try:
            body = json.loads(request.body)
        except (ValueError, UnicodeDecodeError):
            raise APIError('invalid_json')
        return AccountData(profile).class_results(body)
