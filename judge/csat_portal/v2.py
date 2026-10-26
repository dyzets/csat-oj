"""Scoped Portal bindings and live read model. Disabled until explicitly configured."""
import hashlib
import hmac
import json
import uuid

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.debug import sensitive_variables

from judge.csat_portal.api import student_summary
from judge.csat_portal.errors import private_errors


class APIError(Exception):
    def __init__(self, code, status=422):
        self.code, self.status = code, status


def identity(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise APIError('invalid_uuid')


def positive(value):
    if type(value) is not int or value < 1:
        raise APIError('invalid_integer')
    return value


def organization_scope():
    try:
        return {int(value) for value in settings.CSAT_PORTAL_ORGANIZATION_IDS}
    except (ValueError, TypeError):
        raise APIError('not_configured', 503)


def active_link(kind, portal_id, revision=None):
    from judge.models import PortalLink

    link = PortalLink.objects.filter(kind=kind, portal_id=identity(portal_id), active=True).first()
    if not link or (revision is not None and link.revision != revision):
        raise APIError('link_unavailable', 404)
    return link


def validate_payload(kind, payload):
    from judge.models import Contest, Organization, Profile

    if not isinstance(payload, dict):
        raise APIError('invalid_payload')
    if kind == 'student':
        profile_id = positive(payload.get('profile_id'))
        if not Profile.objects.filter(pk=profile_id, user__is_active=True).exists():
            raise APIError('account_unavailable', 404)
        return {'profile_id': profile_id}
    if kind == 'class':
        org_id = positive(payload.get('organization_id'))
        if org_id not in organization_scope() or not Organization.objects.filter(pk=org_id).exists():
            raise APIError('organization_unavailable', 404)
        return {'organization_id': org_id}
    if kind != 'session':
        raise APIError('invalid_kind')
    class_link = active_link('class', payload.get('class_id'), positive(payload.get('class_revision')))
    org_id = class_link.payload['organization_id']
    if org_id not in organization_scope():
        raise APIError('organization_unavailable', 404)
    contests, roster = payload.get('contest_ids'), payload.get('roster')
    if not isinstance(contests, list) or not 1 <= len(contests) <= 20:
        raise APIError('invalid_contests')
    contests = [positive(value) for value in contests]
    if len(set(contests)) != len(contests) or Contest.objects.filter(
        pk__in=contests, organization_id=org_id,
    ).count() != len(contests):
        raise APIError('contest_outside_class')
    if not isinstance(roster, list) or not 1 <= len(roster) <= 200:
        raise APIError('invalid_roster')
    normalized, seen = [], set()
    for entry in roster:
        if not isinstance(entry, dict):
            raise APIError('invalid_roster')
        student_id = identity(entry.get('student_id'))
        student = active_link('student', student_id, positive(entry.get('revision')))
        profile_id = student.payload['profile_id']
        if student_id in seen or not Profile.objects.filter(
            pk=profile_id, user__is_active=True, organizations__id=org_id,
        ).exists():
            raise APIError('student_not_in_organization')
        seen.add(student_id)
        normalized.append({'student_id': student_id, 'revision': student.revision, 'profile_id': profile_id})
    return {'class_id': str(class_link.portal_id), 'class_revision': class_link.revision,
            'organization_id': org_id, 'contest_ids': sorted(contests), 'roster': normalized}


def save_link(kind, portal_id, body):
    from judge.models import PortalLink, PortalLinkEvent

    portal_id = identity(portal_id)
    request_id, actor = identity(body.get('request_id')), identity(body.get('actor_id'))
    expected = body.get('expected_revision')
    if type(expected) is not int or expected < 0 or type(body.get('active')) is not bool:
        raise APIError('invalid_revision_or_state')
    reason = body.get('reason')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500:
        raise APIError('reason_required')
    if kind not in ('student', 'class', 'session'):
        raise APIError('invalid_kind')
    fingerprint = hashlib.sha256(json.dumps(
        [kind, portal_id, body], sort_keys=True, separators=(',', ':'),
    ).encode()).hexdigest()

    def replay():
        event = PortalLinkEvent.objects.filter(request_id=request_id).first()
        if event:
            if event.request_hash != fingerprint:
                raise APIError('idempotency_conflict', 409)
            return {'portal_id': portal_id, 'revision': event.revision, 'active': event.active}

    try:
        with transaction.atomic():
            previous = replay()
            if previous:
                return previous
            link = PortalLink.objects.select_for_update().filter(kind=kind, portal_id=portal_id).first()
            if (link.revision if link else 0) != expected:
                raise APIError('revision_conflict', 409)
            payload = validate_payload(kind, body.get('payload')) if body['active'] else (link.payload if link else {})
            if link is None:
                link = PortalLink(kind=kind, portal_id=portal_id)
            link.revision, link.active, link.payload = expected + 1, body['active'], payload
            link.active_profile_id = payload.get('profile_id') if link.active and kind == 'student' else None
            link.active_organization_id = payload.get('organization_id') if link.active and kind == 'class' else None
            link.save()
            PortalLinkEvent.objects.create(
                link=link, revision=link.revision, request_id=request_id, request_hash=fingerprint,
                actor_id=actor, reason=reason.strip(), payload=payload, active=link.active,
            )
            return {'portal_id': portal_id, 'revision': link.revision, 'active': link.active}
    except (IntegrityError, APIError) as error:
        if isinstance(error, APIError) and error.code != 'revision_conflict':
            raise
        # A concurrent copy may have committed after our first read. Re-read only
        # after rollback, outside the transaction's old snapshot and failed writes.
        previous = replay()
        if previous:
            return previous
        if isinstance(error, APIError):
            raise
        raise APIError('binding_conflict', 409)


def live_contest(contest, profile_id, roster_ids):
    from judge.models import ContestParticipation, ContestSubmission

    result = {'contest_id': contest.pk, 'key': contest.key, 'name': contest.name,
              'start_time': contest.start_time, 'end_time': contest.end_time,
              'status': 'withheld', 'metrics': None}
    if not contest.is_visible or not contest.show_scoreboard:
        return result
    # One peer read: both ranks and this student's score use exactly the same rows.
    frozen = contest.is_frozen
    fields = ('frozen_score', 'frozen_cumtime', 'frozen_tiebreaker') if frozen else ('score', 'cumtime', 'tiebreaker')
    rows = list(ContestParticipation.objects.filter(contest=contest, virtual=ContestParticipation.LIVE).values(
        'id', 'user_id', 'is_disqualified', *fields,
    ))
    own = next((row for row in rows if row['user_id'] == profile_id), None)
    if own is None or own['is_disqualified']:
        result['status'] = 'disqualified' if own else 'not_participated'
        return result
    peers = [row for row in rows if not row['is_disqualified']]
    classmates = [row for row in peers if row['user_id'] in roster_ids]

    def order(row):
        return (-row[fields[0]], row[fields[1]], row[fields[2]])

    metrics = {'score': own[fields[0]], 'class_rank': 1 + sum(order(row) < order(own) for row in classmates),
               'class_participants': len(classmates), 'contest_rank': 1 + sum(order(row) < order(own) for row in peers),
               'contest_participants': len(peers), 'submissions': None, 'attempted': None, 'solved': None,
               'total': contest.contest_problems.count(), 'problem_sets': None}
    if not frozen:
        attempts = list(ContestSubmission.objects.filter(participation_id=own['id']).values(
            'problem__problem_id', 'submission__status', 'submission__result', 'submission__is_pretested', 'is_pretest',
        ))
        attempted = {row['problem__problem_id'] for row in attempts}
        solved = {row['problem__problem_id'] for row in attempts if row['submission__status'] == 'D' and
                  row['submission__result'] == 'AC' and not row['submission__is_pretested'] and not row['is_pretest']}
        metrics.update(submissions=len(attempts), attempted=len(attempted), solved=len(solved), problem_sets={
            'attempted': sorted(attempted), 'solved': sorted(solved),
            'assigned': list(contest.contest_problems.values_list('problem_id', flat=True)),
        })
    result.update(status='frozen' if frozen else 'available', metrics=metrics)
    return result


def session_metrics(session_id, student_id):
    from judge.models import Contest, PortalLink, Profile

    session = active_link('session', session_id)
    payload = session.payload
    active_link('class', payload['class_id'], payload['class_revision'])
    if payload['organization_id'] not in organization_scope():
        raise APIError('link_unavailable', 404)
    student_id = identity(student_id)
    entry = next((row for row in payload['roster'] if row['student_id'] == student_id), None)
    if not entry:
        raise APIError('not_in_roster', 404)
    active_link('student', student_id, entry['revision'])
    if not Profile.objects.filter(pk=entry['profile_id'], user__is_active=True).exists():
        raise APIError('account_unavailable', 404)
    # Revoked/relinked peers make the historical roster incomplete; never silently publish a full class rank.
    current = {str(link.portal_id): link for link in PortalLink.objects.filter(
        kind='student', portal_id__in=[row['student_id'] for row in payload['roster']], active=True,
    )}
    enabled = set(Profile.objects.filter(pk__in=[row['profile_id'] for row in payload['roster']],
                                         user__is_active=True).values_list('pk', flat=True))
    complete = all(row['profile_id'] in enabled and row['student_id'] in current and
                   current[row['student_id']].revision == row['revision']
                   for row in payload['roster'])
    contests = list(Contest.objects.filter(pk__in=payload['contest_ids'], organization_id=payload['organization_id']))
    if len(contests) != len(payload['contest_ids']):
        raise APIError('contest_outside_class', 404)
    results = [live_contest(contest, entry['profile_id'], {row['profile_id'] for row in payload['roster']})
               for contest in sorted(contests, key=lambda item: (item.start_time, item.pk))]
    if not complete:
        for result in results:
            if result['metrics']:
                result['metrics']['class_rank'] = None
                result['metrics']['class_participants'] = None
    return {'session_id': str(session.portal_id), 'revision': session.revision, 'student_id': student_id,
            'class_id': payload['class_id'], 'roster_complete': complete, 'contests': results}


@method_decorator(csrf_exempt, name='dispatch')
class PortalV2(View):
    """No browser/session auth: separate scoped service credentials, never cookies."""
    http_method_names = ['get', 'put']
    manage = False
    enabled_setting = 'CSAT_PORTAL_V2_ENABLED'
    require_manage_key = True
    rate_setting = 'CSAT_PORTAL_V2_RATE_LIMIT'
    rate_default = 120
    rate_namespace = 'portal-v2'

    def is_enabled(self):
        if (self.enabled_setting == 'CSAT_PORTAL_V2_ENABLED' and
                getattr(settings, 'CSAT_PORTAL_ACCOUNT_ACCESS_MODE', 'scopes') != 'scopes'):
            return False
        return getattr(settings, self.enabled_setting, False)

    def response(self, data, status=200):
        response = JsonResponse(data, status=status)
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        if status == 429:
            response['Retry-After'] = '60'
        return response

    @method_decorator(private_errors)
    @sensitive_variables()
    def dispatch(self, request, *args, **kwargs):
        try:
            if not self.is_enabled():
                raise APIError('not_found', 404)
            try:
                instance = identity(settings.CSAT_PORTAL_INSTANCE_ID)
            except APIError:
                raise APIError('not_configured', 503)
            read = getattr(settings, 'CSAT_PORTAL_READ_KEY', '')
            manage = getattr(settings, 'CSAT_PORTAL_MANAGE_KEY', '')
            required = (read, manage) if self.require_manage_key else (read,)
            if not all(isinstance(key, str) and 32 <= len(key) <= 512 for key in required) or read == manage:
                raise APIError('not_configured', 503)
            key = manage if self.manage else read
            provided = request.headers.get('X-CSAT-Portal-Key', '')
            if len(provided) > 512 or not hmac.compare_digest(key.encode(), provided.encode()):
                raise APIError('unauthorized', 401)
            if request.headers.get('X-CSAT-OJ-Instance') != instance:
                raise APIError('source_mismatch', 409)
            if request.method.lower() not in self.http_method_names:
                raise APIError('method_not_allowed', 405)
            rate_limit = getattr(settings, self.rate_setting, self.rate_default)
            if type(rate_limit) is not int or rate_limit < 1:
                raise APIError('not_configured', 503)
            bucket = int(timezone.now().timestamp()) // 60
            rate_key = '%s:%s:%s' % (self.rate_namespace, hashlib.sha256(key.encode()).hexdigest()[:16], bucket)
            try:
                count = 1 if cache.add(rate_key, 1, timeout=120) else cache.incr(rate_key)
            except Exception:
                raise APIError('temporarily_unavailable', 503)
            if count > rate_limit:
                raise APIError('rate_limited', 429)
            data = super().dispatch(request, *args, **kwargs)
            return self.response({'api_version': 'csat-portal-v2', 'instance_id': instance,
                                  'as_of': timezone.now().isoformat(), 'data': data})
        except APIError as error:
            return self.response({'error': error.code}, error.status)


class ResolveAPI(PortalV2):
    manage = True
    http_method_names = ['get']

    def get(self, request, kind):
        from judge.models import Organization, Profile

        query = request.GET.get('q', '').strip()
        if not 1 <= len(query) <= 150:
            raise APIError('invalid_query')
        if kind == 'students':
            profile = Profile.objects.select_related('user').filter(user__username=query, user__is_active=True).first()
            if profile:
                return {'profile_id': profile.pk, 'username': profile.user.username}
        elif kind == 'organizations':
            org = Organization.objects.filter(pk__in=organization_scope(), slug=query).first()
            if org:
                return {'organization_id': org.pk, 'slug': org.slug, 'name': org.name}
        raise APIError('not_found', 404)


class OrganizationContestsAPI(PortalV2):
    manage = True
    http_method_names = ['get']

    def get(self, request, organization_id):
        from judge.models import Contest

        if organization_id not in organization_scope():
            raise APIError('not_found', 404)
        try:
            after = int(request.GET.get('after', '0'))
        except ValueError:
            raise APIError('invalid_cursor')
        if after < 0:
            raise APIError('invalid_cursor')
        rows = list(Contest.objects.filter(organization_id=organization_id, pk__gt=after).order_by('pk').values(
            'id', 'key', 'name', 'start_time', 'end_time',
        )[:51])
        return {'items': rows[:50], 'next_after': rows[49]['id'] if len(rows) > 50 else None}


class BindingAPI(PortalV2):
    manage = True
    http_method_names = ['get', 'put']

    def get(self, request, kind, portal_id):
        from judge.models import PortalLink

        if kind not in ('student', 'class', 'session'):
            raise APIError('invalid_kind')
        link = PortalLink.objects.filter(kind=kind, portal_id=portal_id).first()
        return {'revision': link.revision if link else 0, 'active': bool(link and link.active),
                'payload': link.payload if link else None}

    def put(self, request, kind, portal_id):
        if len(request.body) > 65536:
            raise APIError('payload_too_large', 413)
        try:
            body = json.loads(request.body)
        except (ValueError, UnicodeDecodeError):
            raise APIError('invalid_json')
        if not isinstance(body, dict):
            raise APIError('invalid_json')
        return save_link(kind, portal_id, body)


class SessionMetricsAPI(PortalV2):
    http_method_names = ['get']

    def get(self, request, session_id, student_id):
        return session_metrics(session_id, student_id)


class PracticeAPI(PortalV2):
    http_method_names = ['get']

    def get(self, request, student_id):
        from judge.models import Profile

        link = active_link('student', student_id)
        profile = Profile.objects.select_related('user').filter(
            pk=link.payload['profile_id'], user__is_active=True,
        ).first()
        if not profile:
            raise APIError('account_unavailable', 404)
        return dict(student_summary(profile), revision=link.revision)


class ParentBatchAPI(PortalV2):
    """One service request for the selected student's month; no peer identities."""
    http_method_names = ['post']

    def post(self, request):
        if len(request.body) > 8192:
            raise APIError('payload_too_large', 413)
        try:
            body = json.loads(request.body)
        except (ValueError, UnicodeDecodeError):
            raise APIError('invalid_json')
        if (not isinstance(body, dict) or not isinstance(body.get('session_ids'), list) or
                len(body['session_ids']) > 100):
            raise APIError('invalid_batch')
        student_id = identity(body.get('student_id'))
        session_ids = list(dict.fromkeys(identity(value) for value in body['session_ids']))
        practice = PracticeAPI().get(request, student_id)
        sessions = []
        for session_id in session_ids:
            try:
                sessions.append(session_metrics(session_id, student_id))
            except APIError as error:
                sessions.append({'session_id': session_id, 'error': error.code})
        return {'practice': practice, 'sessions': sessions}
