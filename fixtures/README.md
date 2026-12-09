# Sample catalog

`coupons.cpn` has two coupon signatures, `[0, 0]` and `[2, 0]`. All values are synthetic relative intensities. Try `distinct.jsonl` to allocate one coupon per group and read back the settled receipt. The other files use the same catalog with a different combination of measurements and limits. `python3 -m couponbench.workload workloads` generates a full-shift input with the same format.
