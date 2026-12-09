"""Stream adapter for lab callers using the session subprocess."""
import json
from typing import BinaryIO

from couponbench.allocation.contracts import WorkOrder
from .contracts import MAX_RESPONSE_BYTES, MessageError, ReadInventory, ReadOrder
from .readback import readback
from .service import encode_message


def _team_entry(observation):
    return {'reading': observation.reading, 'limit': observation.limit}


def encode_request(request):
    if isinstance(request, WorkOrder):
        return encode_message({'op': 'allocate', 'id': request.order_id,
                               'survey': _team_entry(request.survey),
                               'drift': _team_entry(request.drift)})
    if isinstance(request, ReadOrder):
        return encode_message({'op': 'read', 'id': request.order_id})
    if isinstance(request, ReadInventory):
        return encode_message({'op': 'inventory'})
    raise TypeError('unsupported lab request')


class SessionClient:
    """Submit one request at a time on an already opened pair of streams."""

    def __init__(self, requests: BinaryIO, responses: BinaryIO):
        self._requests = requests
        self._responses = responses

    def exchange(self, request):
        self._requests.write(encode_request(request))
        self._requests.flush()
        response = self._responses.readline(MAX_RESPONSE_BYTES + 1)
        if len(response) > MAX_RESPONSE_BYTES:
            while response and not response.endswith(b'\n'):
                response = self._responses.readline(MAX_RESPONSE_BYTES + 1)
            raise MessageError('lab session response exceeds its maximum length')
        if response and not response.endswith(b'\n'):
            raise MessageError('lab session returned an incomplete response line')
        if not response:
            raise EOFError('lab session closed before returning a response')
        try:
            document = json.loads(response)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise MessageError('lab session sent an invalid response') from error
        return readback(request, document)

    def allocate(self, work_order):
        if not isinstance(work_order, WorkOrder):
            raise TypeError('allocation requires a work order')
        return self.exchange(work_order)

    def read(self, order_id):
        return self.exchange(ReadOrder(order_id))

    def inventory(self):
        return self.exchange(ReadInventory())

    def allocate_and_read(self, work_order):
        """Return a settled receipt once the server has read it back."""
        receipt = self.allocate(work_order)
        if 'error' in receipt:
            return receipt
        recorded = self.read(work_order.order_id)
        if recorded != receipt:
            raise MessageError('allocation reply does not match the recorded receipt')
        return recorded
