"""JSONL parsing and rendering for allocation and readback."""
import json

from couponbench.allocation.contracts import AllocationError, TEAMS, WorkOrder
from couponbench.distance.contracts import DistanceError, Observation
from .contracts import MAX_LINE_BYTES, MessageError, ReadInventory, ReadOrder


def _object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise MessageError(f'repeated field: {name}')
        result[name] = value
    return result


def _keys(obj, required, meaning):
    if not isinstance(obj, dict) or obj.keys() != required:
        raise MessageError(f'{meaning} requires fields: {", ".join(sorted(required))}')


def _observation(team, value):
    _keys(value, {'reading', 'limit'}, team)
    if not isinstance(value['reading'], list):
        raise MessageError(f'{team} reading must be an array')
    try:
        return Observation(tuple(value['reading']), value['limit'])
    except DistanceError as error:
        raise MessageError(f'{team}: {error}') from error


def parse_message(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_LINE_BYTES:
        raise MessageError('message exceeds the 8192-byte line limit')
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_object)
    except MessageError:
        raise
    except (ValueError, RecursionError) as error:
        raise MessageError('expected one UTF-8 JSON object') from error
    if not isinstance(data, dict):
        raise MessageError('expected one JSON object')
    operation = data.get('op')
    try:
        if operation == 'allocate':
            _keys(data, {'op', 'id', 'survey', 'drift'}, 'allocate')
            return WorkOrder(data['id'], _observation('survey', data['survey']),
                             _observation('drift', data['drift']))
        if operation == 'read':
            _keys(data, {'op', 'id'}, 'read')
            return ReadOrder(data['id'])
        if operation == 'inventory':
            _keys(data, {'op'}, 'inventory')
            return ReadInventory()
    except AllocationError as error:
        raise MessageError(str(error)) from error
    raise MessageError('operation must be allocate, read, or inventory')


def receipt_object(receipt):
    earmarked = {}
    for team in TEAMS:
        match = receipt.get(team)
        if match is not None:
            earmarked[team] = {'coupon': match.coupon, 'distance': match.distance}
    return {'id': receipt.order_id, 'allocations': earmarked}


def inventory_object(inventory):
    return {'capacity': inventory.capacity, 'consumed': inventory.consumed,
            'remaining': inventory.remaining, 'orders': inventory.orders}


def error_object(line_number, category, message):
    return {'line': line_number, 'error': category, 'message': str(message)}


def encode_message(object_to_send):
    return (json.dumps(object_to_send, sort_keys=True, ensure_ascii=True,
                       separators=(',', ':')) + '\n').encode('ascii')
