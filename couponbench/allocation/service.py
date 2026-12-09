"""In-memory lab ledger bound to one catalog for a complete shift."""
from dataclasses import dataclass

from .contracts import (AllocationError, Inventory, MAX_ORDERS, Receipt,
                        WorkOrder, check_order_id)
from .selection import choose


@dataclass(frozen=True, slots=True)
class RecordedOrder:
    request: WorkOrder
    receipt: Receipt


class CouponLedger:
    def __init__(self, search, capacity, *, order_capacity=MAX_ORDERS):
        if type(capacity) is not int or capacity < 0:
            raise AllocationError('inventory capacity must be non-negative')
        if type(order_capacity) is not int or not 1 <= order_capacity <= MAX_ORDERS:
            raise AllocationError('order capacity out of range')
        self._search = search
        self._occupied = bytearray(capacity)
        self._occupied_count = 0
        self._order_capacity = order_capacity
        self._orders = {}

    @property
    def inventory(self):
        return Inventory(len(self._occupied), self._occupied_count, len(self._orders))

    def read(self, order_id):
        check_order_id(order_id)
        try:
            return self._orders[order_id].receipt
        except KeyError as error:
            raise AllocationError('order is unknown in this session') from error

    def allocate(self, request):
        seen = self._orders.get(request.order_id)
        if seen is not None:
            if seen.request != request:
                raise AllocationError('order id already belongs to a different measurement')
            return seen.receipt
        if len(self._orders) >= self._order_capacity:
            raise AllocationError('session order capacity reached')
        survey = self._search.nearest(request.survey, self._occupied)
        drift = self._search.nearest(request.drift, self._occupied)
        receipt = choose(request, survey, drift)
        self._record(request, receipt)
        return receipt

    def _record(self, request, receipt):
        matches = receipt.matches()
        coupons = {match.coupon for match in matches}
        if len(coupons) != len(matches):
            raise AllocationError('allocation contains a repeated coupon')
        if any(not 0 <= coupon < len(self._occupied) or self._occupied[coupon]
               for coupon in coupons):
            raise AllocationError('allocation contains an unavailable coupon')
        if any(receipt.get(team) is not None and not 0 <= receipt.get(team).distance <= observation.limit
               for team, observation in (('survey', request.survey), ('drift', request.drift))):
            raise AllocationError('allocation contains a distance outside the request limit')
        self._orders[request.order_id] = RecordedOrder(request, receipt)
        for coupon in coupons:
            self._occupied[coupon] = 1
        self._occupied_count += len(coupons)
