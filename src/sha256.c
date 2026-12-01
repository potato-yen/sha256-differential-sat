#include "sha256.h"

#include <limits.h>
#include <string.h>

_Static_assert(CHAR_BIT == 8, "SHA-256 requires 8-bit bytes");

/* FIPS 180-4 section 5.3.3. */
const sha256_state SHA256_STANDARD_IV = {
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
};

/* FIPS 180-4 section 4.2.2, in step order 0..63. */
static const uint32_t K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
    0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
    0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

/* FIPS 180-4 section 4.1.2. All callers use 0 < n < 32. */
static uint32_t rotr(uint32_t x, unsigned n)
{
    return (x >> n) | (x << (32 - n));
}

static uint32_t Ch(uint32_t x, uint32_t y, uint32_t z)
{
    return (x & y) ^ (~x & z);
}

static uint32_t Maj(uint32_t x, uint32_t y, uint32_t z)
{
    return (x & y) ^ (x & z) ^ (y & z);
}

static uint32_t Sigma0(uint32_t x)
{
    return rotr(x, 2) ^ rotr(x, 13) ^ rotr(x, 22);
}

static uint32_t Sigma1(uint32_t x)
{
    return rotr(x, 6) ^ rotr(x, 11) ^ rotr(x, 25);
}

static uint32_t sigma0(uint32_t x)
{
    return rotr(x, 7) ^ rotr(x, 18) ^ (x >> 3);
}

static uint32_t sigma1(uint32_t x)
{
    return rotr(x, 17) ^ rotr(x, 19) ^ (x >> 10);
}

static uint32_t load_be32(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16)
         | ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

static unsigned get_steps(const sha256_options *options)
{
    return options == NULL ? SHA256_MAX_STEPS : options->steps;
}

static sha256_state get_iv(const sha256_options *options)
{
    return options == NULL || options->iv == NULL
         ? SHA256_STANDARD_IV : *options->iv;
}

int sha256_compress(const uint8_t block[SHA256_BLOCK_SIZE],
                    const sha256_options *options,
                    sha256_result *result, sha256_trace *trace)
{
    const unsigned steps = get_steps(options);
    if (block == NULL || result == NULL || steps < 1 || steps > 64)
        return -1;

    const sha256_state iv = get_iv(options);
    uint32_t W[64];
    /* FIPS 180-4 section 6.2.2, message schedule. W16 and beyond
     * depend on previously expanded W words, not independent inputs.
     */
    for (unsigned i = 0; i < 16; ++i)
        W[i] = load_be32(block + 4 * i);
    for (unsigned i = 16; i < 64; ++i)
        W[i] = sigma1(W[i - 2]) + W[i - 7] + sigma0(W[i - 15]) + W[i - 16];

    if (trace != NULL) {
        *trace = (sha256_trace){0};
        memcpy(trace->w, W, sizeof W);
        trace->initial = iv;
        trace->steps = steps;
    }

    uint32_t a = iv.a, b = iv.b, c = iv.c, d = iv.d;
    uint32_t e = iv.e, f = iv.f, g = iv.g, h = iv.h;
    /* Execute the standard prefix of steps; additions wrap modulo 2^32. */
    for (unsigned i = 0; i < steps; ++i) {
        const uint32_t T1 = h + Sigma1(e) + Ch(e, f, g) + K[i] + W[i];
        const uint32_t T2 = Sigma0(a) + Maj(a, b, c);
        h = g;
        g = f;
        f = e;
        e = d + T1;
        d = c;
        c = b;
        b = a;
        a = T1 + T2;
        if (trace != NULL)
            trace->after_step[i] = (sha256_state){a, b, c, d, e, f, g, h};
    }

    result->working = (sha256_state){a, b, c, d, e, f, g, h};
    result->output = (sha256_state){
        iv.a + a, iv.b + b, iv.c + c, iv.d + d,
        iv.e + e, iv.f + f, iv.g + g, iv.h + h
    };
    return 0;
}

static void store_be32(uint8_t *p, uint32_t word)
{
    p[0] = (uint8_t)(word >> 24);
    p[1] = (uint8_t)(word >> 16);
    p[2] = (uint8_t)(word >> 8);
    p[3] = (uint8_t)word;
}

int sha256_hash(const uint8_t *data, size_t length,
                uint8_t digest[SHA256_DIGEST_SIZE],
                const sha256_options *options)
{
    const unsigned steps = get_steps(options);
    /* FIPS 180-4 requires a message length strictly less than 2^64 bits. */
    if ((data == NULL && length != 0) || digest == NULL
        || steps < 1 || steps > 64 || length > UINT64_MAX / 8)
        return -1;

    sha256_state state = get_iv(options);
    const sha256_options block_options = {steps, &state};
    sha256_result result;
    size_t offset = 0;
    while (length - offset >= SHA256_BLOCK_SIZE) {
        /* Arguments have already been validated; compression cannot fail. */
        (void)sha256_compress(data + offset, &block_options, &result, NULL);
        state = result.output;
        offset += SHA256_BLOCK_SIZE;
    }

    /* FIPS 180-4 section 5.1.1: append one bit, zeros, and the original
     * 64-bit big-endian bit length. At most two additional blocks suffice.
     */
    uint8_t tail[2 * SHA256_BLOCK_SIZE] = {0};
    const size_t remaining = length - offset;
    if (remaining != 0)
        memcpy(tail, data + offset, remaining);
    tail[remaining] = 0x80;
    const size_t padded = remaining < 56 ? 64 : 128;
    const uint64_t bit_length = (uint64_t)length * 8;
    for (unsigned i = 0; i < 8; ++i)
        tail[padded - 1 - i] = (uint8_t)(bit_length >> (8 * i));
    for (size_t i = 0; i < padded; i += SHA256_BLOCK_SIZE) {
        (void)sha256_compress(tail + i, &block_options, &result, NULL);
        state = result.output;
    }

    store_be32(digest,      state.a);
    store_be32(digest + 4,  state.b);
    store_be32(digest + 8,  state.c);
    store_be32(digest + 12, state.d);
    store_be32(digest + 16, state.e);
    store_be32(digest + 20, state.f);
    store_be32(digest + 24, state.g);
    store_be32(digest + 28, state.h);
    return 0;
}
