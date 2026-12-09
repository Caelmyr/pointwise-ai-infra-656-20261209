"""Native distance scanner for calibration sheets."""
import ctypes as ct
from pathlib import Path

from .contracts import DistanceError, Match, check_search_shape

LIBRARY = Path(__file__).with_name('scan.so')
TOP_MATCHES = 2


class NativeDistanceSearch:
    def __init__(self, catalog, library=LIBRARY):
        self.shape = catalog.shape
        self._samples = catalog.samples()
        self._buffer = (ct.c_int16 * len(self._samples)).from_buffer(self._samples)
        self._base = ct.addressof(self._buffer)
        self._reading_type = ct.c_int16 * self.shape.width
        self._entries = (ct.c_uint64 * (TOP_MATCHES * 2))()
        self._occupied = None
        self._occupied_view = None
        self._lib = ct.CDLL(str(Path(library).resolve()))
        self._scan = self._lib.coupon_scan
        self._scan.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.c_size_t,
                               ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_size_t)
        self._scan.restype = ct.c_size_t
        self._distance = self._lib.coupon_distance
        self._distance.argtypes = (ct.c_void_p, ct.c_void_p, ct.c_size_t)
        self._distance.restype = ct.c_uint64

    def nearest(self, observation, consumed):
        check_search_shape(observation, consumed, self.shape)
        reading = self._reading_type(*observation.reading)
        if self._occupied is not consumed:
            occupied = (ct.c_uint8 * len(consumed)).from_buffer(consumed)
            self._occupied = consumed
            self._occupied_view = ct.cast(occupied, ct.c_void_p)
        entries = self._entries
        kept = self._scan(self._occupied_view, self._base, self.shape.count,
                          self.shape.width, reading, observation.limit,
                          entries, TOP_MATCHES)
        return tuple(Match(entries[2 * slot], entries[2 * slot + 1])
                     for slot in range(kept))

    def measure(self, coupon, observation):
        """Independently measure a specific coupon, including a consumed one."""
        first_sample = self.shape.offset(coupon)
        if len(observation.reading) != self.shape.width:
            raise DistanceError('reading width does not match the catalog')
        reading = self._reading_type(*observation.reading)
        ptr = self._base + first_sample * ct.sizeof(ct.c_int16)
        return self._distance(ptr, reading, self.shape.width)
