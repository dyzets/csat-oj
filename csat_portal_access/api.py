import json

from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables

from judge.csat_portal.config import account_access_mode
from judge.csat_portal.v2 import APIError, PortalV2


class ConnectionAPI(PortalV2):
    manage = True
    http_method_names = ['get']
    enabled_setting = 'CSAT_PORTAL_CONNECTIONS_ENABLED'
    rate_setting = 'CSAT_PORTAL_CONNECTIONS_RATE_LIMIT'
    rate_default = 30
    rate_namespace = 'portal-connections'
    section = 'account'

    def is_enabled(self):
        return (getattr(settings, self.enabled_setting, False) is True and
                account_access_mode() == 'grants')

    def get(self, request, profile_id=None, request_id=None):
        from csat_portal_access.services import grant_state, lookup_receipt

        if self.section == 'receipt':
            return lookup_receipt(request_id)
        return {'grant': grant_state(profile_id)}


class ExchangeAPI(ConnectionAPI):
    http_method_names = ['post']

    @method_decorator(sensitive_post_parameters('code'))
    @sensitive_variables('body')
    def post(self, request):
        from csat_portal_access.services import exchange

        if len(request.body) > 2048:
            raise APIError('payload_too_large', 413)
        try:
            body = json.loads(request.body)
        except (ValueError, UnicodeDecodeError):
            raise APIError('invalid_json')
        if not isinstance(body, dict) or set(body) != {'code', 'request_id'}:
            raise APIError('invalid_payload')
        return exchange(body['code'], body['request_id'])
