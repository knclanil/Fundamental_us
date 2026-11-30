"""Legacy collector helpers retained for compatibility; no network or DB writes.

The active acquisition entry point is fundamentals.collect. This module was
accidentally overwritten with a self-importing unit test in the prior release.
"""
from datetime import datetime, timedelta, timezone


def now():
    return datetime.now(timezone.utc)


def _aware(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def is_due(state, refresh_days):
    if refresh_days < 0:
        raise ValueError('refresh_days must be nonnegative')
    if not state:
        return True
    current = now()
    retry = _aware(state.get('next_retry_at'))
    if retry is not None and retry > current:
        return False
    last = _aware(state.get('last_success_at'))
    return last is None or last <= current - timedelta(days=refresh_days)


def parse_universe(payload):
    fields = payload['fields']
    if len(fields) != len(set(fields)) or not {'cik', 'ticker'} <= set(fields):
        raise ValueError('Invalid SEC universe fields')
    result = []
    for row in payload['data']:
        if len(row) != len(fields):
            raise ValueError('Invalid SEC universe row length')
        result.append(dict(zip(fields, row)))
    return result


def flatten_facts(raw, cik):
    for namespace, concepts in raw['facts'].items():
        for concept, details in concepts.items():
            for unit, observations in details['units'].items():
                yield {'_id': f'{cik}:{namespace}:{concept}:{unit}',
                       'cik': cik, 'namespace': namespace, 'concept': concept,
                       'unit': unit, 'label': details.get('label'),
                       'description': details.get('description'),
                       'observations': observations}
