"""Allocation receipts and inventory invariants for a lab session."""
from dataclasses import dataclass
from typing import Literal

from couponbench.distance.contracts import Match, Observation

Team = Literal['survey', 'drift']
TEAMS = ('survey', 'drift')
MAX_ORDER_ID = 64
MAX_ORDERS = 8192


class AllocationError(ValueError):
    """An order cannot be registered with the current session."""


def check_order_id(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= MAX_ORDER_ID
            or not value.isprintable() or value.isspace()):
        raise AllocationError('order id must be 1 to 64 printable characters')
    return value


@dataclass(frozen=True, slots=True)
class WorkOrder:
    order_id: str
    survey: Observation
    drift: Observation

    def __post_init__(self):
        check_order_id(self.order_id)
        if not isinstance(self.survey, Observation) or not isinstance(self.drift, Observation):
            raise AllocationError('both teams require a measurement')


@dataclass(frozen=True, slots=True)
class Receipt:
    order_id: str
    survey: Match | None = None
    drift: Match | None = None

    def matches(self):
        return tuple(match for match in (self.survey, self.drift) if match is not None)

    def get(self, team: Team):
        if team == 'survey':
            return self.survey
        if team == 'drift':
            return self.drift
        raise AllocationError(f'unknown team: {team}')


@dataclass(frozen=True, slots=True)
class Inventory:
    capacity: int
    consumed: int
    orders: int

    @property
    def remaining(self):
        return self.capacity - self.consumed
