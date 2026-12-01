#ifndef SHA256_H
#define SHA256_H

#include <stddef.h>
#include <stdint.h>

#define SHA256_BLOCK_SIZE 64
#define SHA256_DIGEST_SIZE 32
#define SHA256_MAX_STEPS 64

typedef struct {
    uint32_t a, b, c, d, e, f, g, h;
} sha256_state;

extern const sha256_state SHA256_STANDARD_IV;

typedef struct {
    unsigned steps;             /* 1..64; zero is invalid. */
    const sha256_state *iv;      /* NULL selects SHA256_STANDARD_IV. */
} sha256_options;

#define SHA256_OPTIONS_INIT { SHA256_MAX_STEPS, NULL }

typedef struct {
    sha256_state working;        /* After the last step, before feed-forward. */
    sha256_state output;         /* Input IV + working, wordwise modulo 2^32. */
} sha256_result;

typedef struct {
    uint32_t w[SHA256_MAX_STEPS]; /* Complete schedule, including unused words. */
    sha256_state initial;        /* a[-1]..h[-1] in the paper's notation. */
    sha256_state after_step[SHA256_MAX_STEPS]; /* Index i is AFTER step i. */
    unsigned steps;             /* Only after_step[0..steps-1] are executed. */
} sha256_trace;

/*
 * Compress exactly 64 bytes without padding. Words are parsed big-endian.
 * NULL options selects 64 steps and the standard IV; trace may be NULL.
 * Unexecuted after_step entries are zeroed, not valid working states.
 * Return 0 on success, -1 on invalid steps or NULL block/result.
 * On failure result and trace remain unchanged.
 * Inputs, result and trace must occupy non-overlapping storage.
 */
int sha256_compress(const uint8_t block[SHA256_BLOCK_SIZE],
                    const sha256_options *options,
                    sha256_result *result, sha256_trace *trace);

/*
 * Hash a byte message with SHA-256 padding and feed-forward chaining.
 * NULL options selects standard SHA-256. Nonstandard steps/IV define an
 * experimental variant; the selected steps apply to EVERY padded block.
 * data may be NULL only when length == 0. digest must hold 32 bytes.
 * Return 0 on success, -1 on invalid arguments or length >= 2^61 bytes.
 * On failure digest remains unchanged. Inputs and digest must not overlap.
 * Use sha256_compress directly for unpadded collision experiments/traces.
 */
int sha256_hash(const uint8_t *data, size_t length,
                uint8_t digest[SHA256_DIGEST_SIZE],
                const sha256_options *options);

#endif
