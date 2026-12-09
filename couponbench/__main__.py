"""Run a coupon allocation session over standard input and output."""
import argparse
from pathlib import Path
import sys

from couponbench.allocation.contracts import AllocationError, WorkOrder
from couponbench.allocation.service import CouponLedger
from couponbench.catalog.contracts import CatalogError
from couponbench.catalog.service import load_catalog
from couponbench.distance.contracts import DistanceError
from couponbench.distance.service import LIBRARY, NativeDistanceSearch
from couponbench.wire.contracts import MessageError, ReadInventory, ReadOrder
from couponbench.wire.service import (encode_message, error_object, inventory_object,
                                     parse_message, receipt_object)
from couponbench.wire.stream import bounded_lines


def dispatch(ledger, request):
    if isinstance(request, WorkOrder):
        return receipt_object(ledger.allocate(request))
    if isinstance(request, ReadOrder):
        return receipt_object(ledger.read(request.order_id))
    if isinstance(request, ReadInventory):
        return inventory_object(ledger.inventory)
    raise TypeError(f'unknown session message type: {type(request).__name__}')


def serve(source, output, ledger):
    for line in bounded_lines(source):
        try:
            if line.too_long:
                raise MessageError('message exceeds the 8192-byte line limit')
            response = dispatch(ledger, parse_message(line.raw))
        except MessageError as error:
            response = error_object(line.number, 'invalid_message', error)
        except DistanceError as error:
            response = error_object(line.number, 'invalid_reading', error)
        except AllocationError as error:
            response = error_object(line.number, 'order_error', error)
        output.write(encode_message(response))
        output.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description='Assign single-use spectral calibration coupons')
    parser.add_argument('catalog', metavar='CATALOG', type=Path)
    parser.add_argument('--library', metavar='PATH', type=Path, default=LIBRARY)
    args = parser.parse_args(argv)
    try:
        catalog = load_catalog(args.catalog)
        search = NativeDistanceSearch(catalog, args.library)
        ledger = CouponLedger(search, catalog.shape.count)
    except (OSError, CatalogError, AttributeError) as error:
        parser.exit(2, f'couponbench: {error}\n')
    serve(sys.stdin.buffer, sys.stdout.buffer, ledger)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
