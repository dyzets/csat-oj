"""CSAT's read-only, server-to-server export. Does not change judge scoring."""
import hashlib
import hmac

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, Max, Q, Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.views import View


def student_summary(profile):
    from judge.models import Problem, Submission

    # Practice metrics deliberately exclude contest attempts and private problems.
    problems = Problem.get_public_problems()
    submissions = Submission.objects.filter(
        user=profile, problem__in=problems, contest_object__isnull=True,
    )
    counts = submissions.aggregate(
        submissions=Count('id'), attempted=Count('problem_id', distinct=True),
        solved=Count('problem_id', filter=Q(status='D', result='AC', is_pretested=False), distinct=True),
        last_submission_at=Max('date'),
    )
    best = submissions.filter(status='D', is_pretested=False, points__gt=0).values('problem_id').annotate(
        best_points=Max('points'),
    )
    counts['points'] = best.aggregate(total=Sum('best_points'))['total'] or 0
    counts['total'] = problems.count()
    return {
        'scope': 'public_practice_non_contest',
        'account': {'profile_id': profile.pk, 'username': profile.user.username},
        'site_rating': profile.rating,
        'metrics': counts,
    }


def contest_summary(profile, contest_key):
    from judge.models import Contest, ContestParticipation, ContestSubmission

    contest = get_object_or_404(Contest, key=contest_key)
    result = {
        'scope': 'contest_live',
        'account': {'profile_id': profile.pk, 'username': profile.user.username},
        'contest': {'key': contest.key, 'name': contest.name, 'start_time': contest.start_time,
                    'end_time': contest.end_time},
        'status': 'withheld',
        'metrics': None,
    }
    # A Portal key is not permission to bypass unreleased/frozen scoreboards.
    if (not contest.is_visible or contest.end_time >= timezone.now() or contest.is_frozen or
            contest.scoreboard_visibility == Contest.SCOREBOARD_HIDDEN):
        return result

    participation = ContestParticipation.objects.filter(
        contest=contest, user=profile, virtual=ContestParticipation.LIVE,
    ).first()
    if participation is None:
        result['status'] = 'not_participated'
        return result
    if participation.is_disqualified:
        result['status'] = 'disqualified'
        return result

    peers = ContestParticipation.objects.filter(
        contest=contest, virtual=ContestParticipation.LIVE, is_disqualified=False,
    )
    # Same competition ranking keys as VNOJ: score DESC, cumtime, tiebreaker.
    better = (
        Q(score__gt=participation.score) |
        Q(score=participation.score, cumtime__lt=participation.cumtime) |
        Q(score=participation.score, cumtime=participation.cumtime,
          tiebreaker__lt=participation.tiebreaker)
    )
    submissions = ContestSubmission.objects.filter(participation=participation)
    counts = submissions.aggregate(
        submissions=Count('id'), attempted=Count('problem_id', distinct=True),
        solved=Count('problem_id', distinct=True, filter=Q(
            submission__status='D', submission__result='AC', submission__is_pretested=False, is_pretest=False,
        )),
    )
    counts.update(total=contest.contest_problems.count(), score=participation.score,
                  rank=peers.filter(better).count() + 1, participants=peers.count())
    result.update(status='available', metrics=counts)
    return result


def export_student(profile_id, contest_key=None):
    from judge.models import Profile

    profile = get_object_or_404(Profile.objects.select_related('user'), pk=profile_id, user__is_active=True)
    return contest_summary(profile, contest_key) if contest_key else student_summary(profile)


class PortalStudentAPI(View):
    http_method_names = ['get']

    def respond(self, data, status=200):
        response = JsonResponse(data, status=status)
        patch_cache_control(response, private=True, no_store=True)
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    def dispatch(self, request, *args, **kwargs):
        if (not getattr(settings, 'CSAT_PORTAL_API_ENABLED', False) or
                getattr(settings, 'CSAT_PORTAL_ACCOUNT_ACCESS_MODE', 'scopes') != 'scopes'):
            return self.respond({'error': 'not_found'}, 404)
        expected = getattr(settings, 'CSAT_PORTAL_API_KEY', '')
        if not isinstance(expected, str) or not 32 <= len(expected) <= 512:
            return self.respond({'error': 'not_configured'}, 503)
        provided = request.headers.get('X-CSAT-Portal-Key', '')
        if len(provided) > 512 or not hmac.compare_digest(provided.encode(), expected.encode()):
            return self.respond({'error': 'unauthorized'}, 401)
        if request.method != 'GET':
            response = self.respond({'error': 'method_not_allowed'}, 405)
            response['Allow'] = 'GET'
            return response

        # Empty scopes deny all. Never accept a scope supplied by the caller.
        students = {str(value) for value in getattr(settings, 'CSAT_PORTAL_STUDENT_IDS', ())}
        contests = set(getattr(settings, 'CSAT_PORTAL_CONTEST_KEYS', ()))
        if (str(kwargs['profile_id']) not in students or
                (kwargs.get('contest_key') is not None and kwargs['contest_key'] not in contests)):
            return self.respond({'error': 'not_found'}, 404)

        # Use a shared Redis/Memcached cache in production; no IP header trust.
        fingerprint = hashlib.sha256(expected.encode()).hexdigest()[:16]
        bucket = int(timezone.now().timestamp()) // 60
        cache_key = 'csat-portal-rate:%s:%s' % (fingerprint, bucket)
        try:
            count = 1 if cache.add(cache_key, 1, timeout=120) else cache.incr(cache_key)
        except Exception:
            return self.respond({'error': 'temporarily_unavailable'}, 503)
        if count > getattr(settings, 'CSAT_PORTAL_RATE_LIMIT', 60):
            response = self.respond({'error': 'rate_limited'}, 429)
            response['Retry-After'] = '60'
            return response
        try:
            return super().dispatch(request, *args, **kwargs)
        except Http404:
            return self.respond({'error': 'not_found'}, 404)

    def get(self, request, profile_id, contest_key=None):
        return self.respond({
            'api_version': 'csat-portal-v1',
            'as_of': timezone.now().isoformat(),
            'data': export_student(profile_id, contest_key),
        })
