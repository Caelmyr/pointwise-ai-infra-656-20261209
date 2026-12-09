from random import Random
import unittest

from couponbench.catalog.service import catalog_from_rows
from couponbench.distance.contracts import DistanceError, MAX_DISTANCE, Match, Observation
from couponbench.distance.service import NativeDistanceSearch


def search_for(spectra, width=None):
    return NativeDistanceSearch(catalog_from_rows(width or len(spectra[0]), spectra))


class TestNativeDistance(unittest.TestCase):
    def test_inclusive_limit(self):
        # TRAP-44: a sample exactly at the rejection boundary is admissible.
        source = search_for([(0, 0), (2, 0), (3, 0)])
        self.assertEqual(source.nearest(Observation((0, 0), 4), bytearray(3)),
                         (Match(0, 0), Match(4, 1)))
        self.assertEqual(source.nearest(Observation((0, 0), 3), bytearray(3)), (Match(0, 0),))

    def test_odd_width_and_last_coupon(self):
        # TRAP-59: no loss of a trailing band or a final available coupon.
        source = search_for([(9, 8, 1, 1, 1), (9, 8, 1, 1, 2), (9, 8, 1, 1, 3)])
        measurement = Observation((9, 8, 1, 1, 3), 2)
        self.assertEqual(source.measure(0, measurement), 4)
        self.assertEqual(source.measure(2, measurement), 0)
        self.assertEqual(source.nearest(measurement, bytearray([0, 1, 0])), (Match(0, 2),))

    def test_signed_extremes_are_squared_before_widened_accumulation(self):
        source = search_for([(-32768,) * 256, (32767,) * 256])
        measurement = Observation((32767,) * 256, MAX_DISTANCE)
        exact = 256 * 65535 * 65535
        self.assertGreater(exact, 2 ** 32)
        self.assertEqual(source.measure(0, measurement), exact)
        self.assertEqual(source.nearest(measurement, bytearray(2)), (Match(0, 1), Match(exact, 0)))

    def test_equal_scores_are_repeatable_and_use_stable_coupon_numbers(self):
        source = search_for([(2,), (-2,), (2,), (-2,)])
        desired = Observation((0,), 4)
        self.assertEqual(source.nearest(desired, bytearray(4)), (Match(4, 0), Match(4, 1)))
        self.assertEqual(source.nearest(desired, bytearray([1, 0, 1, 0])), (Match(4, 1), Match(4, 3)))

    def test_empty_catalog_and_full_consumption_are_valid(self):
        obs = Observation((32767,), 0)
        self.assertEqual(search_for([], 1).nearest(obs, bytearray()), ())
        self.assertEqual(search_for([(32767,)]).nearest(obs, bytearray([1])), ())

    def test_invalid_observation_is_rejected_at_construction(self):
        for reading, limit in (((), 2), ((True,), 5), ((32768,), 0), ((1,), -1),
                               ((1,), MAX_DISTANCE + 1), ((1,), 4.25), ((1,), True)):
            with self.subTest(reading=reading, limit=limit):
                with self.assertRaises(DistanceError):
                    Observation(reading, limit)

    def test_catalog_and_measurement_shapes_must_match(self):
        source = search_for([(6, 4)])
        with self.assertRaisesRegex(DistanceError, 'reading width'):
            source.nearest(Observation((6,), 9), bytearray(1))
        with self.assertRaisesRegex(DistanceError, 'inventory'):
            source.nearest(Observation((6, 4), 9), bytearray(2))

    def test_matches_independent_integer_distance_over_real_masks(self):
        rng = Random(829)
        rows = [tuple(rng.randint(-40, 40) for _ in range(13)) for _ in range(83)]
        search = search_for(rows)
        for check in range(24):
            samples = tuple(rng.randint(-40, 40) for _ in range(13))
            limit = rng.randint(2500, 23000)
            mask = bytearray(int(rng.random() < 0.31) for _ in rows)
            expected = []
            for index, row in enumerate(rows):
                total = sum((left - right) ** 2 for left, right in zip(row, samples))
                if not mask[index] and total <= limit:
                    expected.append(Match(total, index))
            with self.subTest(check=check):
                self.assertEqual(search.nearest(Observation(samples, limit), mask), tuple(sorted(expected)[:2]))
