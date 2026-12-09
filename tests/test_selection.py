import unittest

from couponbench.allocation.contracts import Receipt, WorkOrder
from couponbench.allocation.selection import choose
from couponbench.distance.contracts import Match, Observation


def order(survey_limit=100, drift_limit=100):
    return WorkOrder('shift-1', Observation((0,), survey_limit),
                     Observation((0,), drift_limit))


class TestChoose(unittest.TestCase):
    def test_survey_without_candidates_gives_drift_its_nearest(self):
        receipt = choose(order(), (), (Match(2, 4), Match(9, 1)))
        self.assertEqual(receipt, Receipt('shift-1', None, Match(2, 4)))

    def test_drift_without_candidates_gives_survey_its_nearest(self):
        receipt = choose(order(), (Match(2, 4),), ())
        self.assertEqual(receipt, Receipt('shift-1', Match(2, 4), None))

    def test_distinct_nearest_coupons_are_both_fulfilled(self):
        receipt = choose(order(), (Match(0, 0),), (Match(1, 3),))
        self.assertEqual(receipt,
                         Receipt('shift-1', Match(0, 0), Match(1, 3)))

    def test_shared_nearest_moves_drift_when_its_runner_up_is_cheapest(self):
        # The flex fixture: only coupon 0 satisfies drift, survey also accepts 1.
        receipt = choose(order(), (Match(0, 0), Match(4, 1)), (Match(0, 0),))
        self.assertEqual(receipt,
                         Receipt('shift-1', Match(4, 1), Match(0, 0)))

    def test_shared_nearest_moves_survey_when_its_runner_up_is_cheaper(self):
        # Moving survey loses no distance here, moving drift would cost more.
        receipt = choose(order(),
                         (Match(0, 2), Match(0, 10)),
                         (Match(0, 2), Match(4, 0)))
        self.assertEqual(receipt,
                         Receipt('shift-1', Match(0, 10), Match(0, 2)))

    def test_equal_runner_up_costs_move_survey_for_a_deterministic_tie_break(self):
        receipt = choose(order(),
                         (Match(0, 2), Match(3, 5)),
                         (Match(0, 2), Match(3, 6)))
        self.assertEqual(receipt,
                         Receipt('shift-1', Match(3, 5), Match(0, 2)))

    def test_single_shared_coupon_fulfils_only_one_team(self):
        receipt = choose(order(), (Match(0, 2),), (Match(0, 2),))
        self.assertEqual(receipt, Receipt('shift-1', Match(0, 2), None))

    def test_no_candidates_returns_empty_receipt(self):
        self.assertEqual(choose(order(), (), ()), Receipt('shift-1'))


if __name__ == '__main__':
    unittest.main()
