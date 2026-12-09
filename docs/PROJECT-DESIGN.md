# Coupon Bench project design

Domain is AI Infra 与底层算法. The application is a pure CLI and uses the Python standard library plus a C11 distance kernel.

## 功能模块

| Module | Responsibility | Public contract | Implementation | Tests |
|---|---|---|---|---|
| M1 Catalog | Validate calibration files and preserve coupon numbering | CatalogShape and CouponCatalog | `couponbench/catalog/contracts.py` `couponbench/catalog/service.py` | `tests/test_catalog.py` |
| M2 Distance | Evaluate observations against available coupons | Observation, Match and NativeDistanceSearch | `couponbench/distance/contracts.py` `couponbench/distance/service.py` `couponbench/distance/scan.c` | `tests/test_distance.py` |
| M3 Allocation | Hold session inventory and return work receipts | WorkOrder, Receipt and CouponLedger | `couponbench/allocation/contracts.py` `couponbench/allocation/service.py` `couponbench/allocation/selection.py` | `tests/test_allocation.py` |
| M4 Session wire | Frame, decode and write complete session messages | ReadOrder, ReadInventory and SessionClient | `couponbench/wire/contracts.py` `couponbench/wire/service.py` `couponbench/wire/stream.py` `couponbench/wire/client.py` | `tests/test_wire.py` |

Catalog samples are decoded independently of work orders. Distance calculation sees sample arrays and the current coupon set. The ledger checks its receipt against the order and atomically records the chosen coupons. It keeps the complete receipt for each previously processed order. The wire layer depends on public types from the application modules, and the root CLI joins their entry points. The catalog never imports work-order or wire types.

## Boundary coverage

| Case | Observation | Handling | Test |
|---|---|---|---|
| TRAP-44 | A coupon has distance exactly at the laboratory's rejection boundary | `couponbench/distance/service.py` | `tests/test_distance.py::TestNativeDistance::test_inclusive_limit` |
| TRAP-57 | An already committed order appears again before another work order | `couponbench/allocation/service.py` | `tests/test_allocation.py::TestLedger::test_exact_replay_never_consumes_a_second_coupon` |
| TRAP-59 | An odd sample width crosses the native integer buffer and scans the last coupon | `couponbench/distance/scan.c` | `tests/test_distance.py::TestNativeDistance::test_odd_width_and_last_coupon` |
| TRAP-16 | The calibrant file ends before its last declared coupon | `couponbench/catalog/service.py` | `tests/test_catalog.py::TestCatalog::test_truncated_payload` |
