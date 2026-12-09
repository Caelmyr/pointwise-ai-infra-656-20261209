import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from couponbench.allocation.contracts import WorkOrder
from couponbench.catalog.service import load_catalog
from couponbench.distance.contracts import Observation
from couponbench.wire.client import SessionClient
from couponbench.wire.service import encode_message
from couponbench.workload import ShiftProfile, generate

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'fixtures' / 'coupons.cpn'


def invoke(catalog, payload, *options):
    return subprocess.run([sys.executable, '-B', '-m', 'couponbench', str(catalog), *options],
                          cwd=ROOT, input=payload, capture_output=True, timeout=15)


class TestCli(unittest.TestCase):
    def test_documented_ordinary_call_returns_two_coupons_and_readback(self):
        sample_bytes = (ROOT / 'fixtures' / 'distinct.jsonl').read_bytes()
        result = invoke(CATALOG, sample_bytes)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b'')
        expected = {'id': '0', 'allocations': {'survey': {'coupon': 1, 'distance': 0},
                                                'drift': {'coupon': 0, 'distance': 0}}}
        self.assertEqual([json.loads(line) for line in result.stdout.splitlines()], [expected, expected])

    def test_flex_fixture_serves_both_teams_from_one_shared_nearest(self):
        payload = (ROOT / 'fixtures' / 'flex.jsonl').read_bytes()
        result = invoke(CATALOG, payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = {'id': '0', 'allocations': {
            'drift': {'coupon': 0, 'distance': 0},
            'survey': {'coupon': 1, 'distance': 4}}}
        self.assertEqual([json.loads(line) for line in result.stdout.splitlines()],
                         [expected, expected])

    def test_streaming_caller_can_read_back_before_closing_stdin(self):
        with subprocess.Popen([sys.executable, '-B', '-m', 'couponbench', str(CATALOG)],
                              cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as process:
            client = SessionClient(process.stdin, process.stdout)
            try:
                self.assertEqual(client.inventory()['remaining'], 2)
                order = WorkOrder('CL-120', Observation((2, 0), 0), Observation((0, 0), 0))
                assigned = client.allocate_and_read(order)
                self.assertEqual(client.read('CL-120'), assigned)
                self.assertEqual(client.inventory(), {'capacity': 2, 'consumed': 2, 'remaining': 0, 'orders': 1})
                process.stdin.close()
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)

    def test_rejects_bad_line_continues_with_normal_input_and_unknown_read(self):
        commands = (b'{"op":"allocate"\n' + encode_message({'op': 'read', 'id': 'missing'})
                    + (ROOT / 'fixtures' / 'distinct.jsonl').read_bytes()
                    + b'{"op":"inventory"}')
        result = invoke(CATALOG, commands)
        self.assertEqual(result.returncode, 0, result.stderr)
        messages = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(messages), 5)
        self.assertEqual((messages[0]['line'], messages[0]['error']), (1, 'invalid_message'))
        self.assertEqual((messages[1]['line'], messages[1]['error']), (2, 'order_error'))
        self.assertEqual(messages[2], messages[3])
        self.assertEqual(messages[4]['remaining'], 0)

    def test_unusable_catalog_and_native_library_fail_before_receiving_orders(self):
        payload = b'{"op":"inventory"}\n'
        with tempfile.TemporaryDirectory() as folder:
            bad_catalog = Path(folder) / 'catalog.cpn'
            bad_catalog.write_bytes(b'head')
            missing_library = Path(folder) / 'scanner.so'
            cases = ((bad_catalog, (), 'catalog header'), (CATALOG, ('--library', str(missing_library)), 'scanner.so'))
            for catalog, options, phrase in cases:
                with self.subTest(phrase=phrase):
                    result = invoke(catalog, payload, *options)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b'')
                    self.assertIn(phrase, result.stderr.decode())

    def test_short_generated_shift_is_reproducible_and_returns_one_reply_per_call(self):
        example = ShiftProfile(count=40, width=13, orders=12, seed=83)
        with tempfile.TemporaryDirectory() as folder:
            catalog, orders = generate(Path(folder) / 'one', example)
            counterpart, other_payload = generate(Path(folder) / 'two', example)
            self.assertEqual(catalog.read_bytes(), counterpart.read_bytes())
            self.assertEqual(orders.read_bytes(), other_payload.read_bytes())
            self.assertEqual(load_catalog(catalog).shape.count, 40)
            result = invoke(catalog, orders.read_bytes())
        self.assertEqual(result.returncode, 0, result.stderr)
        outputs = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(outputs), 24)
        self.assertEqual(outputs[::2], outputs[1::2])
        selected = [assignment['coupon'] for reply in outputs[::2] for assignment in reply['allocations'].values()]
        self.assertEqual(len(selected), 24)
        self.assertEqual(len(set(selected)), 24)

    def test_shift_generator_rejects_inconsistent_sizes(self):
        for opts in ({'count': 3}, {'count': 4, 'orders': 3}, {'orders': 0}, {'width': 0}):
            with self.subTest(options=opts):
                with self.assertRaises(ValueError):
                    ShiftProfile(**opts)
