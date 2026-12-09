"""Data exchanged between the search and allocation layers."""
from dataclasses import dataclass
from typing import Protocol

from couponbench.catalog.contracts import MAX_WIDTH, SAMPLE_MAX, SAMPLE_MIN

MAX_DIFFERENCE = SAMPLE_MAX - SAMPLE_MIN
MAX_DISTANCE = MAX_WIDTH * MAX_DIFFERENCE ** 2


class DistanceError(ValueError):
    """The reading or selected inventory disagrees with the catalog."""


@dataclass(frozen=True, slots=True)
class Observation:
    reading: tuple[int, ...]
    limit: int

    def __post_init__(self):
        if not isinstance(self.reading, tuple) or not 1 <= len(self.reading) <= MAX_WIDTH:
            raise DistanceError('reading width out of range')
        if any(type(sample) is not int or not SAMPLE_MIN <= sample <= SAMPLE_MAX for sample in self.reading):
            raise DistanceError('reading contains an out-of-range sample')
        if type(self.limit) is not int or not 0 <= self.limit <= MAX_DISTANCE:
            raise DistanceError('distance limit out of range')


@dataclass(frozen=True, order=True, slots=True)
class Match:
    distance: int
    coupon: int


class DistanceSearch(Protocol):
    def nearest(self, observation: Observation, consumed: bytearray) -> tuple[Match, ...]:
        """Return acceptable available matches in ascending distance and ID order."""
        ...


def check_search_shape(observation, consumed, shape):
    if len(observation.reading) != shape.width:
        raise DistanceError('reading width does not match the catalog')
    if not isinstance(consumed, bytearray) or len(consumed) != shape.count:
        raise DistanceError('inventory does not match the catalog')


def reference_distance(samples, observation):
    """Independently compute a coupon distance for diagnostic readback."""
    if len(samples) != len(observation.reading):
        raise DistanceError('sample width does not match the observation')
    total = 0
    for expected, measured in zip(samples, observation.reading):
        if type(expected) is not int or not SAMPLE_MIN <= expected <= SAMPLE_MAX:
            raise DistanceError('coupon contains an out-of-range sample')
        delta = expected - measured
        total += delta ** 2
    return total


def distances_within_limit(catalog, observation, indices):
    """Check supplied coupon numbers independently of the native search."""
    if len(observation.reading) != catalog.shape.width:
        raise DistanceError('reading width does not match the catalog')
    for coupon in indices:
        value = reference_distance(catalog.coupon(coupon), observation)
        if value <= observation.limit:
            yield Match(value, coupon)
