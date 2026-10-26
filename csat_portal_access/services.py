"""All mutations lock the Profile first, including creation of its first grant."""
import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from csat_portal_access.models import AccountGrant, ConnectionCode, ExchangeReceipt, GrantEvent
from judge.csat_portal.accounts import account_identity
from judge.csat_portal.v2 import APIError, identity
from judge.models import Profile


def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def locked_profile(profile_id):
    profile = Profile.objects.select_for_update().filter(pk=profile_id).first()
    if profile is None:
        raise APIError('account_unavailable', 404)
    return profile


@sensitive_variables('code')
def change_grant(profile_id, actor, expected_revision, action, *, allow_active_issue=True):
    if action not in ('issue', 'revoke'):
        raise APIError('invalid_action')
    with transaction.atomic():
        profile = locked_profile(profile_id)
        if action == 'issue' and not profile.user.is_active:
            raise APIError('account_unavailable', 404)
        grant = AccountGrant.objects.filter(profile=profile).first()
        if type(expected_revision) is not int or expected_revision != (grant.revision if grant else 0):
            raise APIError('revision_conflict', 409)
        if action == 'issue' and not allow_active_issue and grant and grant.status == 'active':
            raise APIError('already_connected', 409)
        if grant is None:
            grant = AccountGrant(profile=profile)
        grant.revision += 1
        grant.status = 'pending' if action == 'issue' else 'revoked'
        grant.save()
        ConnectionCode.objects.filter(grant=grant).delete()
        code = None
        if action == 'issue':
            code = secrets.token_urlsafe(32)
            ConnectionCode.objects.create(grant=grant, digest=digest(code), revision=grant.revision,
                                          expires_at=timezone.now() + timedelta(minutes=10))
        GrantEvent.objects.create(grant=grant, actor=actor, action=action, revision=grant.revision)
        return grant, code


def grant_state(profile_id):
    grant = AccountGrant.objects.filter(profile_id=profile_id, profile__user__is_active=True).first()
    if grant is None:
        raise APIError('account_unavailable', 404)
    return {'id': grant.pk, 'revision': grant.revision, 'status': grant.status}


def require_revision(profile_id, revision):
    state = grant_state(profile_id)
    if state['status'] != 'active':
        raise APIError('account_unavailable', 404)
    if type(revision) is not int or revision != state['revision']:
        raise APIError('grant_revision_conflict', 409)
    return state


def receipt_result(receipt):
    if receipt.expires_at <= timezone.now():
        raise APIError('receipt_unavailable', 404)
    state = grant_state(receipt.grant.profile_id)
    if state['status'] != 'active' or state['revision'] != receipt.revision:
        raise APIError('grant_revision_conflict', 409)
    return {'account': receipt.identity, 'grant': state}


def lookup_receipt(request_id):
    receipt = ExchangeReceipt.objects.select_related('grant').filter(request_id=identity(request_id)).first()
    if receipt is None:
        raise APIError('receipt_unavailable', 404)
    return receipt_result(receipt)


@sensitive_variables('code')
def exchange(code, request_id):
    request_id = identity(request_id)
    if not isinstance(code, str) or len(code) != 43 or not code.isascii():
        raise APIError('invalid_connection_code')
    fingerprint = digest(code)

    def replay():
        receipt = ExchangeReceipt.objects.select_related('grant').filter(request_id=request_id).first()
        if receipt:
            if receipt.fingerprint != fingerprint:
                raise APIError('idempotency_conflict', 409)
            return receipt_result(receipt)

    try:
        with transaction.atomic():
            previous = replay()
            if previous:
                return previous
            candidate = ConnectionCode.objects.filter(digest=fingerprint).values('grant__profile_id').first()
            if candidate is None:
                raise APIError('invalid_connection_code')
            profile = locked_profile(candidate['grant__profile_id'])
            # Re-read after the Profile lock: another exchange/revoke may have won.
            previous = replay()
            if previous:
                return previous
            token = ConnectionCode.objects.select_related('grant').filter(digest=fingerprint).first()
            if (token is None or token.consumed_at is not None or token.expires_at <= timezone.now() or
                    token.grant.status != 'pending' or token.revision != token.grant.revision or
                    not profile.user.is_active):
                raise APIError('invalid_connection_code')
            token.consumed_at = timezone.now()
            token.save(update_fields=['consumed_at'])
            grant = token.grant
            grant.status = 'active'
            grant.save(update_fields=['status', 'updated_at'])
            receipt = ExchangeReceipt.objects.create(
                request_id=request_id, grant=grant, revision=grant.revision, fingerprint=fingerprint,
                identity=account_identity(profile), expires_at=timezone.now() + timedelta(hours=24),
            )
            GrantEvent.objects.create(grant=grant, action='exchange', revision=grant.revision)
            return receipt_result(receipt)
    except IntegrityError:
        # A conflicting request ID for another account rolls the entire mutation back.
        previous = replay()
        if previous:
            return previous
        raise APIError('idempotency_conflict', 409)
