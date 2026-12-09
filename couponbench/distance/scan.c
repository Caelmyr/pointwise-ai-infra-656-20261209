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
