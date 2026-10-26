"""Keep CSAT credentials and connection codes out of exception reporters.

Native mail/Discord reporters include exception messages and template context,
which sensitive_variables cannot reliably redact. Contain failures at the CSAT
request boundary and log only code locations, never the original exception,
request, source lines or locals. Native logging and other DMOJ views are untouched.
"""
import logging
from functools import wraps

from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.http import Http404, JsonResponse


logger = logging.getLogger('judge.csat_portal.errors')


def private_errors(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        frames = []
        try:
            return view(request, *args, **kwargs)
        except (Http404, PermissionDenied, SuspiciousOperation) as error:
            status = 404 if isinstance(error, Http404) else (403 if isinstance(error, PermissionDenied) else 400)
            response = JsonResponse({'error': 'request_unavailable'}, status=status)
        except Exception as error:
            # Do not pass exc_info, the exception string or request to handlers.
            trace = error.__traceback__
            while trace is not None:
                frames.append('%s:%d:%s' % (
                    trace.tb_frame.f_code.co_filename, trace.tb_lineno, trace.tb_frame.f_code.co_name,
                ))
                trace = trace.tb_next
            response = JsonResponse({'error': 'temporarily_unavailable'}, status=500)
        if frames:
            # Outside the exception handler: even a broken logging transport
            # must not chain the original exception into its own traceback.
            try:
                logger.error('CSAT request failed; code locations: %s', ' > '.join(frames))
            except Exception:
                pass
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        response['Referrer-Policy'] = 'no-referrer'
        return response
    return wrapped
