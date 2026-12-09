from io import BytesIO
import json
import unittest

from couponbench.allocation.contracts import Inventory, Receipt, WorkOrder
from couponbench.distance.contracts import Match, Observation
from couponbench.wire.client import SessionClient, encode_request
from couponbench.wire.contracts import MessageError, ReadInventory, ReadOrder
from couponbench.wire.service import (encode_message, error_object, inventory_object,
                                     parse_message, receipt_object)
from couponbench.wire.stream import bounded_lines


class TestMessage(unittest.TestCase):
    def test_allocate_messages_roundtrip_to_typed_work_order(self):
        order = WorkOrder('badges-051', Observation((5, -5), 88), Observation((7, 19), 150))
        composed = encode_request(order)
        self.assertTrue(composed.endswith(b'\n'))
        self.assertEqual(parse_message(composed), order)
        self.assertEqual(json.loads(composed)['survey']['reading'], [5, -5])

    def test_read_and_inventory_use_different_replies(self):
        self.assertEqual(parse_message(b'{"op":"read","id":"6"}'), ReadOrder('6'))
        self.assertEqual(parse_message(b'{"op":"inventory"}\n'), ReadInventory())
        inventory = inventory_object(Inventory(10, 2, 4))
        self.assertEqual(inventory, {'capacity': 10, 'consumed': 2, 'remaining': 8, 'orders': 4})

    def test_repeated_fields_are_rejected_in_nested_objects(self):
        sample = (b'{"op":"allocate","id":"4",'
                  b'"survey":{"reading":[0],"limit":0,"limit":1},'
                  b'"drift":{"reading":[1],"limit":2}}')
        with self.assertRaisesRegex(MessageError, 'repeated field: limit'):
            parse_message(sample)

    def test_fails_missing_and_additional_fields(self):
        for raw in (b'{"op":"read"}', b'{"op":"read","id":"1","drift":2}',
                    b'{"op":"inventory","id":"extra"}'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(MessageError, 'requires fields'):
                    parse_message(raw)

    def test_observation_array_and_amplitude_errors_have_team_context(self):
        case = {'op': 'allocate', 'id': 'err', 'survey': {'reading': 3, 'limit': 8},
                'drift': {'reading': [4], 'limit': 7}}
        with self.assertRaisesRegex(MessageError, 'survey reading must be an array'):
            parse_message(encode_message(case))
        case['survey']['reading'] = [False]
        with self.assertRaisesRegex(MessageError, 'survey: reading.*out-of-range'):
            parse_message(encode_message(case))

    def test_receipt_keeps_nonascii_id_and_omits_unassigned_team(self):
        receipt = Receipt('藍-13', drift=Match(48, 9))
        data = encode_message(receipt_object(receipt))
        self.assertEqual(json.loads(data), {'id': '藍-13', 'allocations': {'drift': {'coupon': 9, 'distance': 48}}})
        self.assertNotIn(b'\xe8', data)
        self.assertEqual(error_object(3, 'order_error', ValueError('missing')),
                         {'line': 3, 'error': 'order_error', 'message': 'missing'})

    def test_overlong_line_is_consumed_before_following_request(self):
        lines = list(bounded_lines(BytesIO(b'abcd\n1234567890\nxy\ny'), limit=5))
        self.assertEqual([(line.number, line.raw, line.too_long) for line in lines],
                         [(1, b'abcd\n', False), (2, b'', True), (3, b'xy\n', False), (4, b'y', False)])

    def test_line_limit_counts_exact_number_of_bytes(self):
        exact = b'   \n'
        self.assertFalse(next(bounded_lines(BytesIO(exact), limit=4)).too_long)
        self.assertTrue(next(bounded_lines(BytesIO(exact), limit=3)).too_long)
        self.assertTrue(next(bounded_lines(BytesIO(b'hello'), limit=4)).too_long)

    def test_stream_client_uses_writes_and_returns_responses_in_order(self):
        requests = BytesIO()
        responses = BytesIO(b'{"id":"order13","allocations":{}}\n{"capacity":10,"consumed":0,"remaining":10,"orders":0}\n')
        client = SessionClient(requests, responses)
        self.assertEqual(client.read('order13'), {'id': 'order13', 'allocations': {}})
        self.assertEqual(client.inventory(), {'capacity': 10, 'consumed': 0, 'remaining': 10, 'orders': 0})
        self.assertEqual([parse_message(line) for line in requests.getvalue().splitlines()],
                         [ReadOrder('order13'), ReadInventory()])
        with self.assertRaises(EOFError):
            client.read('other')

    def test_stream_client_rejects_non_object_response(self):
        for response, cause in ((b'no json\n', 'invalid response'), (b'[]\n', 'not an object')):
            with self.subTest(response=response):
                with self.assertRaisesRegex(MessageError, cause):
                    SessionClient(BytesIO(), BytesIO(response)).inventory()
