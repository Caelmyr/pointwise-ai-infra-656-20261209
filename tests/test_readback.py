import io
import unittest

from couponbench.allocation.contracts import WorkOrder
from couponbench.catalog.contracts import CatalogError
from couponbench.catalog.service import catalog_from_rows, read_catalog, write_catalog
from couponbench.distance.contracts import DistanceError, MAX_DISTANCE, Match, Observation, distances_within_limit, reference_distance
from couponbench.wire.contracts import MessageError, ReadInventory, ReadOrder
from couponbench.wire.readback import readback


class ThrottledFile(io.BytesIO):
    def read(self, count=-1):
        return super().read(3 if count == -1 else min(3, count))

    def write(self, buffer):
        return super().write(buffer[:3])


class TestCatalogChannels(unittest.TestCase):
    def test_read_catalog_accepts_short_chunks_until_declared_length(self):
        encoded = io.BytesIO()
        expected = catalog_from_rows(3, [(11, 13, 19), (50, -23, 17), (45, 26, 11)])
        write_catalog(encoded, expected)
        source = ThrottledFile(encoded.getvalue())
        self.assertEqual(read_catalog(source), expected)

    def test_write_catalog_keeps_every_sample_in_partial_writes(self):
        buffer = ThrottledFile()
        catalog = catalog_from_rows(1, [(1,), (-32768,), (32767,), (0,)])
        write_catalog(buffer, catalog)
        buffer.seek(0)
        observed = read_catalog(buffer)
        self.assertEqual(observed.shape, catalog.shape)
        self.assertEqual(observed.payload, catalog.payload)

    def test_partial_catalog_keeps_the_original_error_at_eof(self):
        source = io.BytesIO()
        write_catalog(source, catalog_from_rows(1, [(1,), (2,), (3,)]))
        with self.assertRaisesRegex(CatalogError, 'before its last declared sample'):
            read_catalog(ThrottledFile(source.getvalue()[:-1]))

    def test_writer_reports_an_interrupted_storage_channel(self):
        class FailedFile:
            def write(self, buffer):
                return 0

        with self.assertRaisesRegex(OSError, 'output stopped'):
            write_catalog(FailedFile(), catalog_from_rows(1, [(3,)]))


class TestReceiptValidation(unittest.TestCase):
    def test_valid_receipt_preserves_large_integer_and_order(self):
        request = ReadOrder('cal-12')
        response = {'id': 'cal-12', 'allocations': {'drift': {'distance': MAX_DISTANCE, 'coupon': 55}}}
        self.assertEqual(readback(request, response), response)
        for other in ('cal-13', 12, False):
            with self.subTest(id=other):
                with self.assertRaisesRegex(MessageError, 'requested order'):
                    readback(request, {**response, 'id': other})

    def test_rejects_repeated_coupon_without_rejecting_equal_distances(self):
        order = WorkOrder('t-7', Observation((0,), 1), Observation((0,), 1))
        valid = {'id': 't-7', 'allocations': {'survey': {'coupon': 1, 'distance': 1},
                                               'drift': {'coupon': 0, 'distance': 1}}}
        self.assertIs(readback(order, valid), valid)
        valid['allocations']['drift']['coupon'] = 1
        with self.assertRaisesRegex(MessageError, 'same coupon'):
            readback(order, valid)

    def test_client_rejects_unbalanced_inventory_or_non_integer_counts(self):
        valid = {'capacity': 7, 'consumed': 4, 'remaining': 3, 'orders': 5}
        self.assertEqual(readback(ReadInventory(), valid), valid)
        for patch, explanation in (({'consumed': 2}, 'do not balance'), ({'remaining': True}, 'remaining'),
                                   ({'orders': -3}, 'orders')):
            with self.subTest(patch=patch):
                with self.assertRaisesRegex(MessageError, explanation):
                    readback(ReadInventory(), {**valid, **patch})

    def test_error_response_reaches_the_caller_and_can_be_followed_by_a_read(self):
        request = ReadOrder('missing')
        rejected = {'error': 'order_error', 'message': 'order is unknown in this session', 'line': 7}
        self.assertEqual(readback(request, rejected), rejected)
        for key, replacement in (('line', 0), ('error', 'unknown'), ('message', '')):
            with self.subTest(key=key):
                with self.assertRaises(MessageError):
                    readback(request, {**rejected, key: replacement})

    def test_independent_distance_is_exact_and_checks_width_before_pairing(self):
        request = Observation((-32768, 32767, 0), MAX_DISTANCE)
        self.assertEqual(reference_distance((32767, -32768, 14), request), 2 * 65535 ** 2 + 196)
        for mismatch, cause in (((4, 5), 'width'), ((1, '2', 3), 'out-of-range')):
            with self.subTest(mismatch=mismatch):
                with self.assertRaisesRegex(DistanceError, cause):
                    reference_distance(mismatch, request)

    def test_checks_selected_coupon_numbers_and_their_independent_distances(self):
        catalog = catalog_from_rows(1, [(0,), (2,), (3,), (-2,)])
        measured = Observation((0,), 4)
        self.assertEqual(tuple(distances_within_limit(catalog, measured, (1, 2, 3))),
                         (Match(4, 1), Match(4, 3)))
        self.assertEqual(list(catalog.rows(1, 3)), [(2,), (3,)])
        self.assertEqual(list(catalog.rows(4)), [])
        with self.assertRaises(CatalogError):
            list(catalog.rows(4, 1))
