# Catalog and session specification

## Catalog encoding

Files start with two unsigned 32-bit little-endian values giving the number of coupons and then the number of bands. The rest is the packed sequence of signed 16-bit little-endian samples, in coupon order, then in band order. Coupon numbers are zero based and fixed by the file. A catalog supports 0 to 65,536 coupons, 1 to 256 bands, and at most 4,194,304 sample values overall. Its declared shape must match its length. Each observation uses the catalog's band count and the signed 16-bit sample range.

## Orders and receipts

Each request is a UTF-8 JSON object on its own line, up to 8,192 bytes including any line terminator. A final line without a terminator is accepted. Field names are case sensitive. An order ID is 1 to 64 printable characters and cannot be all whitespace. A process stores up to 8,192 different orders. Identical replays with the same ID retrieve the saved receipt. The session replies with an `order_error` on changing a measurement under an existing ID.

| Operation | Fields | Reply |
|---|---|---|
| `allocate` | `id`, `survey`, `drift` | `id` plus an `allocations` object |
| `read` | `id` | The original receipt |
| `inventory` | no further fields | Coupon `capacity`, `consumed`, `remaining`, and number of `orders` |

Each team observation contains a `reading` array and a nonnegative integer `limit`, bounded by `256 * 65535**2`. The coupon distance is the sum of squared integer sample differences. A distance at the limit is acceptable. Each fulfilled team has a `coupon` integer and `distance` integer in the allocation reply. A team absent from `allocations` received no coupon. A coupon stays consumed for the rest of this process.

A catalog or native library startup failure terminates with code 2, writes a diagnostic to stderr and emits no responses. A request error writes a response with `line`, `error`, and `message`, then processing continues. Invalid JSON or field values use `invalid_message`. Inconsistent catalog width uses `invalid_reading`. Session errors such as reading an unknown ID use `order_error`.
