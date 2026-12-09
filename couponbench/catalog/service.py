"""Loading and writing complete calibration catalogs."""
from array import array
from pathlib import Path
from sys import byteorder

from .contracts import (CatalogError, CatalogShape, CouponCatalog, FORMAT,
                        MAX_COUPONS, MAX_SAMPLES, SAMPLE_MAX, SAMPLE_MIN)


def _read_exact(stream, length):
    first = stream.read(length)
    if len(first) == length or not first:
        return first
    chunks = bytearray(first)
    while len(chunks) < length:
        chunk = stream.read(length - len(chunks))
        if not chunk:
            break
        chunks.extend(chunk)
    return bytes(chunks)


def read_catalog(stream):
    header = _read_exact(stream, FORMAT.size)
    if len(header) != FORMAT.size:
        raise CatalogError('catalog header is incomplete')
    shape = CatalogShape(*FORMAT.unpack(header))
    payload = _read_exact(stream, shape.payload_bytes)
    if len(payload) != shape.payload_bytes:
        raise CatalogError('catalog ended before its last declared sample')
    if stream.read(1):
        raise CatalogError('catalog contains bytes beyond its declared samples')
    return CouponCatalog(shape, payload)


def load_catalog(path):
    with Path(path).open('rb') as source:
        return read_catalog(source)


def catalog_from_rows(width, spectra):
    CatalogShape(0, width)
    samples = array('h')
    count = 0
    for row in spectra:
        count += 1
        if count > MAX_COUPONS or count * width > MAX_SAMPLES:
            raise CatalogError('catalog sample count out of range')
        values = tuple(row)
        if len(values) != width:
            raise CatalogError(f'coupon {count - 1} has the wrong sample width')
        if any(type(value) is not int or not SAMPLE_MIN <= value <= SAMPLE_MAX for value in values):
            raise CatalogError(f'coupon {count - 1} has an out-of-range sample')
        samples.extend(values)
    if byteorder == 'big':
        samples.byteswap()
    return CouponCatalog(CatalogShape(count, width), samples.tobytes())


def _write_all(stream, data):
    remaining = memoryview(data)
    while remaining:
        written = stream.write(remaining)
        if written is None or written <= 0:
            raise OSError('catalog output stopped before the last sample')
        remaining = remaining[written:]


def write_catalog(stream, catalog):
    header = FORMAT.pack(catalog.shape.count, catalog.shape.width)
    _write_all(stream, header)
    _write_all(stream, catalog.payload)


def save_catalog(path, catalog):
    with Path(path).open('wb') as target:
        write_catalog(target, catalog)
