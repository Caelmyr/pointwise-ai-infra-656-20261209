# Coupon Bench

Coupon Bench records which single-use calibration coupons are assigned during a spectroscopy lab shift. An intake order contains readings from the survey and instrument-drift teams. The catalog supplies coupon readings and stable coupon numbers. The CLI handles one session over standard input and writes a reply for every request.

## Run a shift

With Python 3.11, Make and a C11 compiler on Linux:

```sh
make
python3 -B -m couponbench fixtures/coupons.cpn < fixtures/distinct.jsonl
```

The included catalog has two coupons and two bands. `fixtures/distinct.jsonl` assigns a distinct coupon to each team, then reads the receipt back. To inspect the other samples, use the same command with `fixtures/flex.jsonl` or `fixtures/tradeoff.jsonl` as input. A new process starts a fresh inventory.

```sh
make test
docker compose build
docker compose run --rm -T couponbench < fixtures/distinct.jsonl
```

The image builds the scanner with C11 and runs the CLI with Python 3.11. A built image needs no network access.

## Reproduce a full shift

```sh
python3 -B -m couponbench.workload workloads
/usr/bin/time -f 'wall=%e peak_kib=%M' \
  python3 -B -m couponbench workloads/bench.cpn < workloads/bench.jsonl > /tmp/couponbench-shift.jsonl
```

The default fixture builds 24,576 coupons with 24 bands, then makes and reads 64 orders. Different orders use different permitted distances, and the readings have small deviations from the reference coupons. Repeat the time command with the same files and interpreter when comparing runs. Count 128 complete responses before comparing timings.

See [the session specification](docs/SPEC.md) for message and catalog formats, [examples](docs/OPERATIONS.md) for an interactive session, and [project design](docs/PROJECT-DESIGN.md) for module boundaries.
