"""Build a reproducible full-shift input for the session CLI."""
import argparse
from dataclasses import dataclass
from pathlib import Path
from random import Random

from couponbench.allocation.contracts import MAX_ORDERS
from couponbench.catalog.contracts import CatalogShape
from couponbench.catalog.service import catalog_from_rows, save_catalog
from couponbench.wire.service import encode_message


@dataclass(frozen=True, slots=True)
class ShiftProfile:
    count: int = 24576
    width: int = 24
    orders: int = 64
    seed: int = 592

    def __post_init__(self):
        CatalogShape(self.count, self.width)
        if self.count < 2 or self.count % 2:
            raise ValueError('shift fixtures need an even count of at least two coupons')
        if not 1 <= self.orders <= min(self.count // 2, MAX_ORDERS):
            raise ValueError('shift orders exceed the available pairs')

    @property
    def group_size(self):
        return self.count // 2


def create_spectra(profile):
    rng = Random(profile.seed)
    for center in (-2200, 2200):
        for _ in range(profile.group_size):
            yield tuple(center + rng.randrange(-200, 201) for _ in range(profile.width))


def _sample_profile(catalog, index, order, width):
    source = catalog.coupon(index)
    jitter = tuple((order + band * 3) % 5 - 2 for band in range(width))
    reading = [sample + delta for sample, delta in zip(source, jitter)]
    exact_jitter_cost = sum(delta * delta for delta in jitter)
    if order % 4 == 0:
        limit = exact_jitter_cost
    elif order % 4 == 1:
        limit = width * 80000
    elif order % 4 == 2:
        limit = width * 200
    else:
        limit = width * 45000
    return {'reading': reading, 'limit': limit}


def session_records(profile, catalog):
    if catalog.shape != CatalogShape(profile.count, profile.width):
        raise ValueError('shift profile and catalog do not agree')
    for order in range(profile.orders):
        name = f'shift-{order:04d}'
        survey = _sample_profile(catalog, order, order, profile.width)
        drift = _sample_profile(catalog, profile.group_size + order, order + 1, profile.width)
        yield {'op': 'allocate', 'id': name, 'survey': survey, 'drift': drift}
        yield {'op': 'read', 'id': name}


def generate(folder, profile):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    catalog = catalog_from_rows(profile.width, create_spectra(profile))
    catalog_file = folder / 'bench.cpn'
    work_orders_file = folder / 'bench.jsonl'
    save_catalog(catalog_file, catalog)
    with work_orders_file.open('wb') as stream:
        for message in session_records(profile, catalog):
            stream.write(encode_message(message))
    return catalog_file, work_orders_file


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate a reproducible spectral lab shift')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--count', type=int, default=24576)
    parser.add_argument('--width', type=int, default=24)
    parser.add_argument('--orders', type=int, default=64)
    parser.add_argument('--seed', type=int, default=592)
    args = parser.parse_args(argv)
    try:
        profile = ShiftProfile(args.count, args.width, args.orders, args.seed)
        catalog_file, work_orders_file = generate(args.folder, profile)
    except (OSError, ValueError) as error:
        parser.exit(2, f'couponbench workload: {error}\n')
    print(catalog_file)
    print(work_orders_file)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
