"""Typed messages used by the line-oriented lab session."""
from dataclasses import dataclass

from couponbench.allocation.contracts import WorkOrder, check_order_id

MAX_LINE_BYTES = 8192
MAX_RESPONSE_BYTES = 65536


class MessageError(ValueError):
    """A line cannot be interpreted as one lab session operation."""


@dataclass(frozen=True, slots=True)
class ReadOrder:
    order_id: str

    def __post_init__(self):
        check_order_id(self.order_id)


@dataclass(frozen=True, slots=True)
class ReadInventory:
    """Request the remaining physical inventory for the current session."""


Message = WorkOrder | ReadOrder | ReadInventory
