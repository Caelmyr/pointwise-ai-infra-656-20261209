"""Stable coupon identifiers and signed sample representation."""
from array import array
from dataclasses import dataclass
from struct import Struct
from sys import byteorder

SAMPLE_MIN = -32768
SAMPLE_MAX = 32767
FORMAT = Struct('<II')
MAX_COUPONS = 65536
MAX_WIDTH = 256
MAX_SAMPLES = 4_194_304


class CatalogError(ValueError):
    """A calibration catalog cannot be used as declared."""


@dataclass(frozen=True, slots=True)
class CatalogShape:
    count: int
    width: int

    def __post_init__(self):
        if type(self.count) is not int or not 0 <= self.count <= MAX_COUPONS:
            raise CatalogError('catalog coupon count out of range')
        if type(self.width) is not int or not 1 <= self.width <= MAX_WIDTH:
            raise CatalogError('catalog sample width out of range')
        if self.count * self.width > MAX_SAMPLES:
            raise CatalogError('catalog sample count out of range')

    @property
    def payload_bytes(self):
        return 2 * self.count * self.width

    def offset(self, coupon):
        if type(coupon) is not int or not 0 <= coupon < self.count:
            raise CatalogError('coupon number out of range')
        return coupon * self.width


@dataclass(frozen=True, slots=True)
class CouponCatalog:
    shape: CatalogShape
    payload: bytes

    def __post_init__(self):
        if not isinstance(self.payload, bytes) or len(self.payload) != self.shape.payload_bytes:
            raise CatalogError('catalog payload length does not match its shape')

    def samples(self):
        """Return a CPU-native copy with signed 16-bit elements."""
        result = array('h')
        if result.itemsize != 2:
            raise CatalogError('signed 16-bit host samples are unavailable')
        result.frombytes(self.payload)
        if byteorder == 'big':
            result.byteswap()
        return result

    def coupon(self, coupon):
        first = self.shape.offset(coupon)
        schema = Struct(f'<{self.shape.width}h')
        return schema.unpack_from(self.payload, first * 2)

    def rows(self, first=0, stop=None):
        """Iterate a half-open coupon range in physical catalog order."""
        final = self.shape.count if stop is None else stop
        if (type(first) is not int or type(final) is not int
                or not 0 <= first <= final <= self.shape.count):
            raise CatalogError('catalog coupon range out of bounds')
        schema = Struct(f'<{self.shape.width}h')
        stride = 2 * self.shape.width
        window = memoryview(self.payload)[first * stride:final * stride]
        return schema.iter_unpack(window)
