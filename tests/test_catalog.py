import io
from pathlib import Path
from random import Random
import struct
import tempfile
import unittest

from couponbench.catalog.contracts import (CatalogError, CatalogShape, CouponCatalog,
                                          FORMAT, MAX_COUPONS, MAX_SAMPLES, MAX_WIDTH)
from couponbench.catalog.service import (catalog_from_rows, load_catalog, read_catalog,
                                        save_catalog, write_catalog)


class TestCatalog(unittest.TestCase):
    def test_reads_little_endian_signed_samples(self):
        blob = struct.pack('<II6h', 2, 3, 32767, -32768, -33, 0, 22, -48)
        loaded = read_catalog(io.BytesIO(blob))
        self.assertEqual(loaded.shape, CatalogShape(2, 3))
        self.assertEqual(loaded.coupon(0), (32767, -32768, -33))
        self.assertEqual(loaded.coupon(1), (0, 22, -48))
        self.assertEqual(list(loaded.samples()), [32767, -32768, -33, 0, 22, -48])

    def test_truncated_payload(self):
        # TRAP-16: a complete header does not imply a complete final coupon.
        incomplete = FORMAT.pack(2, 3) + struct.pack('<5h', 1, 2, 3, 4, 5)
        with self.assertRaisesRegex(CatalogError, 'last declared sample'):
            read_catalog(io.BytesIO(incomplete))

    def test_truncated_header(self):
        for length in range(FORMAT.size):
            with self.subTest(length=length):
                with self.assertRaisesRegex(CatalogError, 'header is incomplete'):
                    read_catalog(io.BytesIO(bytes(length)))

    def test_declared_end_rejects_an_extra_sample(self):
        stream = io.BytesIO(struct.pack('<II2h', 1, 1, 5, 6))
        with self.assertRaisesRegex(CatalogError, 'beyond'):
            read_catalog(stream)

    def test_empty_catalog_still_preserves_width(self):
        stream = io.BytesIO()
        write_catalog(stream, catalog_from_rows(24, []))
        self.assertEqual(stream.getvalue(), FORMAT.pack(0, 24))
        stream.seek(0)
        self.assertEqual(read_catalog(stream).samples().tolist(), [])

    def test_catalog_shape_checks_count_width_and_sample_budget(self):
        for count, width, cause in ((MAX_COUPONS + 1, 1, 'coupon count'),
                                    (1, MAX_WIDTH + 1, 'sample width'),
                                    (1, 0, 'sample width'),
                                    (MAX_SAMPLES // MAX_WIDTH + 1, MAX_WIDTH, 'sample count')):
            with self.subTest(count=count, width=width):
                with self.assertRaisesRegex(CatalogError, cause):
                    CatalogShape(count, width)

    def test_rejects_number_outside_catalog(self):
        catalog = catalog_from_rows(3, [(1, 2, 3), (4, 5, 6)])
        for index in (-1, 2, 3, True):
            with self.subTest(index=index):
                with self.assertRaisesRegex(CatalogError, 'number out of range'):
                    catalog.coupon(index)

    def test_payload_is_not_substituted_when_shape_does_not_match(self):
        with self.assertRaisesRegex(CatalogError, 'payload length'):
            CouponCatalog(CatalogShape(3, 2), bytes(10))

    def test_roundtrip_file_preserves_lengths_signs_and_order(self):
        rng = Random(4)
        rows = [tuple(rng.randint(-32768, 32767) for _ in range(11)) for _ in range(18)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'grant.cpn'
            save_catalog(path, catalog_from_rows(11, iter(rows)))
            raw = path.read_bytes()
            self.assertEqual(raw[:8], FORMAT.pack(18, 11))
            self.assertEqual(len(raw), 8 + 18 * 11 * 2)
            decoded = load_catalog(path)
        self.assertEqual([decoded.coupon(i) for i in range(18)], rows)

    def test_writer_rejects_wrong_width_and_out_of_range_amplitude(self):
        with self.assertRaisesRegex(CatalogError, 'coupon 1.*wrong sample width'):
            catalog_from_rows(1, [(1,), (2, 3)])
        for invalid in (-32769, 32768, 4.5, True):
            with self.subTest(sample=invalid):
                with self.assertRaisesRegex(CatalogError, 'coupon 1.*out-of-range'):
                    catalog_from_rows(1, [(1,), (invalid,)])
