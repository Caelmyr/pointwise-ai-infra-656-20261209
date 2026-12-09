import unittest

from couponbench.allocation.contracts import AllocationError, Inventory, Receipt, WorkOrder
from couponbench.allocation.service import CouponLedger
from couponbench.catalog.service import catalog_from_rows
from couponbench.distance.contracts import DistanceError, Match, Observation
from couponbench.distance.service import NativeDistanceSearch


def order(identifier, survey, drift, survey_limit=0, drift_limit=0):
    return WorkOrder(identifier, Observation((survey,), survey_limit), Observation((drift,), drift_limit))


def ledger_for(samples, order_capacity=8192):
    catalog = catalog_from_rows(1, ((sample,) for sample in samples))
    return CouponLedger(NativeDistanceSearch(catalog), catalog.shape.count, order_capacity=order_capacity)


class TestLedger(unittest.TestCase):
    def test_accepts_distinct_coupons_and_has_stable_readback(self):
        ledger = ledger_for([5, 15, 25])
        receipt = ledger.allocate(order('shift-2246', 25, 5))
        self.assertEqual(receipt, Receipt('shift-2246', Match(0, 2), Match(0, 0)))
        self.assertIs(ledger.read('shift-2246'), receipt)
        self.assertEqual(ledger.inventory, Inventory(3, 2, 1))
        self.assertEqual(ledger.inventory.remaining, 1)

    def test_exact_replay_never_consumes_a_second_coupon(self):
        # TRAP-57: replay must leave later orders' coupons available.
        ledger = ledger_for([0, 0, 9])
        initial = order('run-one', 0, 9)
        first = ledger.allocate(initial)
        self.assertEqual(first.drift, Match(0, 2))
        self.assertEqual(first.survey.distance, 0)
        replay = ledger.allocate(order('run-one', 0, 9))
        self.assertIs(replay, first)
        expected_remaining = 1 - first.survey.coupon
        following = ledger.allocate(order('run-two', 0, 9))
        self.assertEqual(following.matches(), (Match(0, expected_remaining),))
        self.assertEqual(ledger.inventory, Inventory(3, 3, 2))

    def test_conflicting_id_does_not_change_receipt_or_inventory(self):
        ledger = ledger_for([1, 2, 3, 4])
        before = ledger.allocate(order('Α16', 1, 2))
        with self.assertRaisesRegex(AllocationError, 'different measurement'):
            ledger.allocate(order('Α16', 3, 4))
        self.assertIs(ledger.read('Α16'), before)
        self.assertEqual(ledger.inventory.remaining, 2)
        self.assertEqual(ledger.allocate(order('Α17', 3, 4)).matches(), (Match(0, 2), Match(0, 3)))

    def test_no_suitable_coupon_still_has_an_empty_receipt(self):
        ledger = ledger_for([1, 2])
        self.assertEqual(ledger.allocate(order('none', 8, 9)), Receipt('none'))
        self.assertEqual(ledger.read('none').matches(), ())
        self.assertEqual(ledger.inventory, Inventory(2, 0, 1))

    def test_second_invalid_reading_does_not_partially_consume(self):
        ledger = ledger_for([0, 1])
        mixed = WorkOrder('reusable', Observation((0,), 0), Observation((1, 2), 0))
        with self.assertRaisesRegex(DistanceError, 'reading width'):
            ledger.allocate(mixed)
        with self.assertRaisesRegex(AllocationError, 'unknown'):
            ledger.read('reusable')
        self.assertEqual(ledger.inventory, Inventory(2, 0, 0))
        self.assertEqual(len(ledger.allocate(order('reusable', 0, 1)).matches()), 2)

    def test_capacity_limit_allows_identical_replay_and_read(self):
        ledger = ledger_for([0, 1, 2], order_capacity=1)
        request = order('first', 0, 1)
        saved = ledger.allocate(request)
        with self.assertRaisesRegex(AllocationError, 'session order capacity'):
            ledger.allocate(order('second', 2, 3))
        self.assertEqual(ledger.inventory.remaining, 1)
        self.assertIs(ledger.allocate(request), saved)
        self.assertIs(ledger.read('first'), saved)

    def test_a_new_ledger_uses_an_independent_inventory(self):
        initial = ledger_for([1, 2])
        comparison = ledger_for([1, 2])
        allocation = initial.allocate(order('cc-7', 1, 2))
        self.assertEqual(comparison.inventory.remaining, 2)
        self.assertEqual(comparison.allocate(order('cc-7', 1, 2)), allocation)

    def test_reader_requires_printable_order_id_and_existing_order(self):
        ledger = ledger_for([0])
        with self.assertRaisesRegex(AllocationError, 'unknown'):
            ledger.read('known-format')
        for bad in (' ', '', 'shift\nnext', 227, 't' * 65):
            with self.subTest(identifier=bad):
                with self.assertRaisesRegex(AllocationError, 'printable'):
                    ledger.read(bad)
