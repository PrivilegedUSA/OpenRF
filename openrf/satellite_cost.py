"""Offline arithmetic for an operator-supplied USD service scenario.

No tariff lookup, hardware access, spending authorization, or transport.
"""
from .request_errors import RequestValidationError

LIMITS = {
    'fixed_cents': 100_000_000,
    'attempt_cents': 100_000_000,
    'planned_attempts': 10_000,
    'extra_attempts': 10_000,
    'budget_cents': 100_000_000,
}


def preview(body):
    if not isinstance(body, dict) or set(body) != set(LIMITS) | {'assumptions_confirmed'} or body['assumptions_confirmed'] is not True:
        raise RequestValidationError('Confirm the offline cost assumptions; no send authorization accepted')
    for key, maximum in LIMITS.items():
        if type(body[key]) is not int or not 0 <= body[key] <= maximum:
            raise RequestValidationError(f'{key} must be a whole number from 0 to {maximum}')
    attempts = body['planned_attempts'] + body['extra_attempts']
    total = body['fixed_cents'] + attempts * body['attempt_cents']
    return {
        'kind': 'SATELLITE_COST_SCENARIO', 'schema_version': 1, 'currency': 'USD',
        'assumptions': {key: body[key] for key in LIMITS},
        'total_attempts': attempts, 'scenario_total_cents': total,
        'budget_difference_cents': body['budget_cents'] - total,
        'within_assumed_budget': total <= body['budget_cents'],
        'provider_price_verified': False, 'budget_enforced': False,
        'transport_available': False, 'send_authorized': False,
        'contacts_provider': False, 'performs_transmission': False,
        'opens_serial_ports': False, 'persisted': False,
    }
