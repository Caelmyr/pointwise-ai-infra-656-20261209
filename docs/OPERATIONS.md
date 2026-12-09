# Lab client examples

Use the catalog below to interact with a session through a terminal. Finish the session by sending EOF.

```sh
make
python3 -B -m couponbench fixtures/coupons.cpn
```

Send these commands individually:

```jsonl
{"op":"inventory"}
{"op":"allocate","id":"cal-101","survey":{"reading":[2,0],"limit":0},"drift":{"reading":[0,0],"limit":0}}
{"op":"read","id":"cal-101"}
{"op":"inventory"}
```

A fresh catalog has two coupons. The order uses both, the read returns the same response and inventory then reports zero available. Other work orders are allowed after inventory is depleted and can yield empty receipts. Each response is flushed before the next request is read, so a parent process can send an order and wait for its reply before asking for the next one.

The package provides `couponbench.wire.client.SessionClient` for callers with already-open binary request and response streams. Use `allocate` with a `WorkOrder`, `read` with the saved ID, and `inventory` to inspect the shift. The parent is responsible for closing its streams and gathering any startup diagnostics from the subprocess.
