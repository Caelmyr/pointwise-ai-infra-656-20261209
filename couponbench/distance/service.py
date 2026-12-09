"""Native distance scanner for calibration sheets."""
import ctypes as ct
from heapq import nsmallest
from pathlib import Path

from .contracts import DistanceError, Match, check_search_shape

LIBRARY = Path(__file__).with_name('scan.so')


class NativeDistanceSearch:
    def __init__(self, catalog, library=LIBRARY):
        self.shape = catalog.shape
        self._samples = catalog.samples()
        self._buffer = (ct.c_int16 * len(self._samples)).from_buffer(self._samples)
        self._base = ct.addressof(self._buffer)
        self._row_bytes = self.shape.width * ct.sizeof(ct.c_int16)
        self._reading_type = ct.c_int16 * self.shape.width
        self._lib = ct.CDLL(str(Path(library).resolve()))
        self._distance = self._lib.coupon_distance
        self._distance.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_size_t)
        self._distance.restype = ct.c_uint64

    def nearest(self, observation, consumed):
        check_search_shape(observation, consumed, self.shape)
        reading = self._reading_type(*observation.reading)
        limit = observation.limit
        return tuple(nsmallest(2, self._eligible(reading, limit, consumed)))

    def _eligible(self, reading, limit, consumed):
        base = self._base
        stride = self._row_bytes
        width = self.shape.width
        distance = self._distance
        for coupon, unavailable in enumerate(consumed):
            if unavailable:
                continue
            value = distance(base + coupon * stride, reading, width)
            if value <= limit:
                yield Match(value, coupon)

    def measure(self, coupon, observation):
        """Independently measure a specific coupon, including a consumed one."""
        first_sample = self.shape.offset(coupon)
        if len(observation.reading) != self.shape.width:
            raise DistanceError('reading width does not match the catalog')
        reading = self._reading_type(*observation.reading)
        ptr = self._base + first_sample * ct.sizeof(ct.c_int16)
        return self._distance(ptr, reading, self.shape.width)
