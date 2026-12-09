#include <stddef.h>
#include <stdint.h>

uint64_t coupon_distance(const int16_t *samples, const int16_t *reading,
                         size_t width) {
    uint64_t sum = 0;
    for (size_t i = 0; i < width; i++) {
        int64_t delta = (int64_t)samples[i] - reading[i];
        sum += (uint64_t)(delta * delta);
    }
    return sum;
}

/*
 * Scan every available coupon and keep the two smallest distances at or
 * below the limit. Entries are compared by (distance, coupon) so ties fall
 * back to the stable coupon number. Each entry packs the uint64 distance in
 * its first slot and the uint64 coupon number in its second.
 */
size_t coupon_scan(const uint8_t *occupied, const int16_t *samples,
                   size_t coupon_count, size_t width,
                   const int16_t *reading, uint64_t limit,
                   uint64_t *entries, size_t entry_limit) {
    if (entry_limit == 0) {
        return 0;
    }
    size_t kept = 0;
    for (size_t coupon = 0; coupon < coupon_count; coupon++) {
        if (occupied[coupon]) {
            continue;
        }
        uint64_t distance = coupon_distance(samples + coupon * width, reading, width);
        if (distance > limit) {
            continue;
        }
        size_t slot = kept < entry_limit ? kept : entry_limit;
        while (slot > 0 && entries[2 * (slot - 1)] > distance) {
            slot--;
        }
        if (slot == entry_limit) {
            continue;
        }
        if (kept < entry_limit) {
            kept++;
        }
        for (size_t move = kept - 1; move > slot; move--) {
            entries[2 * move] = entries[2 * (move - 1)];
            entries[2 * move + 1] = entries[2 * (move - 1) + 1];
        }
        entries[2 * slot] = distance;
        entries[2 * slot + 1] = (uint64_t)coupon;
    }
    return kept;
}
