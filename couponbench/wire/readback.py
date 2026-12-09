"""Validate and interpret a response received by a lab client."""
from couponbench.allocation.contracts import MAX_ORDERS, TEAMS, WorkOrder
from couponbench.catalog.contracts import MAX_COUPONS
from couponbench.distance.contracts import MAX_DISTANCE

from .contracts import MessageError, ReadInventory


def _integer(value, label, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise MessageError(f'invalid response {label}')
    return value


def _check_error(response):
    if response.keys() != {'line', 'error', 'message'}:
        raise MessageError('error response fields do not match the session protocol')
    _integer(response['line'], 'line', 1)
    if response['error'] not in ('invalid_message', 'invalid_reading', 'order_error'):
        raise MessageError('unknown response error code')
    if not isinstance(response['message'], str) or not response['message']:
        raise MessageError('session error is missing its message')


def _check_inventory(response):
    fields = {'capacity', 'consumed', 'remaining', 'orders'}
    if response.keys() != fields:
        raise MessageError('inventory response fields do not match the session protocol')
    capacity = _integer(response['capacity'], 'capacity', maximum=MAX_COUPONS)
    consumed = _integer(response['consumed'], 'consumed', maximum=capacity)
    remaining = _integer(response['remaining'], 'remaining', maximum=capacity)
    _integer(response['orders'], 'orders', maximum=MAX_ORDERS)
    if consumed + remaining != capacity:
        raise MessageError('inventory response counts do not balance')


def _check_receipt(response, request):
    if response.keys() != {'id', 'allocations'} or response['id'] != request.order_id:
        raise MessageError('receipt does not match the requested order')
    assignments = response['allocations']
    if not isinstance(assignments, dict) or not set(assignments) <= set(TEAMS):
        raise MessageError('receipt contains an unknown team or invalid allocation')
    coupons = set()
    for team, match in assignments.items():
        if not isinstance(match, dict) or match.keys() != {'coupon', 'distance'}:
            raise MessageError('allocation fields do not match the session protocol')
        coupon = _integer(match['coupon'], 'coupon', maximum=MAX_COUPONS - 1)
        distance = _integer(match['distance'], 'distance', maximum=MAX_DISTANCE)
        if isinstance(request, WorkOrder) and distance > getattr(request, team).limit:
            raise MessageError(f'{team} receipt distance is above the requested limit')
        if coupon in coupons:
            raise MessageError('receipt lists the same coupon for two teams')
        coupons.add(coupon)


def readback(request, payload):
    if not isinstance(payload, dict):
        raise MessageError('lab session response is not an object')
    if 'error' in payload:
        _check_error(payload)
    elif isinstance(request, ReadInventory):
        _check_inventory(payload)
    else:
        _check_receipt(payload, request)
    return payload
