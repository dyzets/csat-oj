"""Bounded daily activity over the account export's existing visibility scope."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count, DateField, F
from django.db.models.functions import Cast, ExtractYear
from django.utils import timezone


VIETNAM = ZoneInfo('Asia/Ho_Chi_Minh')


def submission_activity(submissions, filters, *, limited=False):
    today = timezone.now().astimezone(VIETNAM).date()
    try:
        anniversary = today.replace(year=today.year - 1)
    except ValueError:
        anniversary = date(today.year - 1, 2, 28)
    start = filters.get('from')
    until = filters.get('until')
    start_date, end_date = anniversary + timedelta(days=1), today
    unsupported = False
    try:
        start = start.astimezone(VIETNAM) if start else None
        until = until.astimezone(VIETNAM) if until else None
        start_date = start.date() if start else start_date
        end_date = min(today, (until - timedelta(microseconds=1)).date()) if until else today
        unsupported = any(value and value.time() != time.min for value in (start, until))
    except (OverflowError, ValueError):
        unsupported = True
    # Historical selectable dates start in 2000. Vietnam is UTC+07 throughout
    # this period. SQL arithmetic avoids relying on installed MySQL tz tables.
    eligible = submissions.filter(
        date__gte=datetime(2000, 1, 1, tzinfo=VIETNAM),
        date__lt=datetime.combine(today + timedelta(days=1), time.min, VIETNAM),
    ).order_by()
    local_date = Cast(F('date') + timedelta(hours=7), DateField())
    years = eligible.annotate(activity_year=ExtractYear(local_date)).values_list('activity_year', flat=True).distinct()
    result = {
        'metric': 'submission_count', 'timezone': 'Asia/Ho_Chi_Minh',
        'start_date': start_date.isoformat(), 'end_date': end_date.isoformat(),
        'status': 'unavailable', 'available_years': sorted({today.year, *years}),
        'days': [], 'total_submissions': None, 'active_days': None,
    }
    length = (end_date - start_date).days + 1
    # Preserve old timestamp filters for summary totals. Partial local days
    # cannot be represented as complete calendar days, so omit only activity.
    if start_date.year < 2000 or not 1 <= length <= 366 or unsupported:
        # Keep even unavailable metadata valid for the Portal calendar validator.
        result['start_date'] = (anniversary + timedelta(days=1)).isoformat()
        result['end_date'] = today.isoformat()
        return result
    result['status'] = 'limited' if limited else 'available'
    counts = {}
    if not limited:
        rows = eligible.filter(
            date__gte=datetime.combine(start_date, time.min, VIETNAM),
            date__lt=datetime.combine(end_date + timedelta(days=1), time.min, VIETNAM),
        ).annotate(activity_date=local_date).values('activity_date').annotate(count=Count('pk', distinct=True))
        counts = {row['activity_date']: row['count'] for row in rows}
    # Withhold the entire window, never mark individual secret submission dates.
    for offset in range(length):
        day = start_date + timedelta(days=offset)
        result['days'].append({'date': day.isoformat(),
                               'submission_count': None if limited else counts.get(day, 0)})
    if not limited:
        result['total_submissions'] = sum(row['submission_count'] for row in result['days'])
        result['active_days'] = sum(row['submission_count'] > 0 for row in result['days'])
    return result
