#include "sha256.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
        exit(EXIT_FAILURE); \
    } \
} while (0)

static void check_state(sha256_state got, sha256_state expected)
{
    CHECK(got.a == expected.a); CHECK(got.b == expected.b);
    CHECK(got.c == expected.c); CHECK(got.d == expected.d);
    CHECK(got.e == expected.e); CHECK(got.f == expected.f);
    CHECK(got.g == expected.g); CHECK(got.h == expected.h);
}

static void test_compression(void)
{
    /* NIST SHA-256 worked example: abc, already padded as one block.
     * https://csrc.nist.gov/csrc/media/projects/cryptographic-standards-and-guidelines/documents/examples/sha256.pdf
     * Literal states below are the rows t=0, t=17 and t=63.
     */
    uint8_t block[64] = {0x61, 0x62, 0x63, 0x80};
    sha256_result result, reduced;
    sha256_trace trace, short_trace;
    sha256_options options = SHA256_OPTIONS_INIT;
    const sha256_state zero = {0};
    block[63] = 0x18;
    CHECK(sha256_compress(block, NULL, &result, &trace) == 0);
    CHECK(trace.steps == 64);
    check_state(trace.initial, SHA256_STANDARD_IV);
    check_state(trace.after_step[0], (sha256_state){
        0x5d6aebcd, 0x6a09e667, 0xbb67ae85, 0x3c6ef372,
        0xfa2a4622, 0x510e527f, 0x9b05688c, 0x1f83d9ab});
    check_state(trace.after_step[17], (sha256_state){
        0xc2fbd9d1, 0x21da9a9b, 0xb0fa238e, 0xc0645fde,
        0x846ee454, 0x8034229c, 0x07590dcd, 0x0b92f20c});
    check_state(result.working, (sha256_state){
        0x506e3058, 0xd39a2165, 0x04d24d6c, 0xb85e2ce9,
        0x5ef50f24, 0xfb121210, 0x948d25b6, 0x961f4894});
    check_state(result.output, (sha256_state){
        0xba7816bf, 0x8f01cfea, 0x414140de, 0x5dae2223,
        0xb00361a3, 0x96177a9c, 0xb410ff61, 0xf20015ad});
    CHECK(trace.w[0] == 0x61626380);
    for (unsigned i = 1; i < 15; ++i) CHECK(trace.w[i] == 0);
    CHECK(trace.w[15] == 0x18);
    /* Independently evaluated schedule recurrence for padded abc. */
    CHECK(trace.w[16] == 0x61626380);
    CHECK(trace.w[17] == 0x000f0000);
    CHECK(trace.w[18] == 0x7da86405);
    check_state(trace.after_step[63], result.working);

    for (unsigned n = 1; n <= 64; ++n) {
        options.steps = n;
        memset(&short_trace, 0xff, sizeof short_trace);
        CHECK(sha256_compress(block, &options, &reduced, &short_trace) == 0);
        check_state(reduced.working, trace.after_step[n - 1]);
        CHECK(short_trace.steps == n);
        CHECK(memcmp(short_trace.w, trace.w, sizeof trace.w) == 0);
        for (unsigned i = 0; i < n; ++i)
            check_state(short_trace.after_step[i], trace.after_step[i]);
        for (unsigned i = n; i < 64; ++i)
            check_state(short_trace.after_step[i], zero);
#define CHECK_FEED_FORWARD(field) \
        CHECK(reduced.output.field == (uint32_t)(SHA256_STANDARD_IV.field + reduced.working.field))
        CHECK_FEED_FORWARD(a); CHECK_FEED_FORWARD(b);
        CHECK_FEED_FORWARD(c); CHECK_FEED_FORWARD(d);
        CHECK_FEED_FORWARD(e); CHECK_FEED_FORWARD(f);
        CHECK_FEED_FORWARD(g); CHECK_FEED_FORWARD(h);
#undef CHECK_FEED_FORWARD
    }
    memset(block, 0, sizeof block);
    options.steps = 1;
    options.iv = &zero;
    CHECK(sha256_compress(block, &options, &result, &trace) == 0);
    /* With all-zero IV and block, T1=K0 and T2=0. */
    check_state(result.working, (sha256_state){0x428a2f98, 0, 0, 0, 0x428a2f98, 0, 0, 0});
    check_state(result.output, result.working);
    check_state(trace.initial, zero);
    CHECK(sha256_compress(block, &options, &reduced, NULL) == 0);
    check_state(reduced.working, result.working);

    const sha256_state custom = {0, 1, 2, 3, 4, 5, 6, 7};
    options.iv = &custom;
    CHECK(sha256_compress(block, &options, &result, &trace) == 0);
    /* Sigma1(4)=0x10800200, Ch(4,5,6)=6; T1=0x530a31a5, T2=0.
     * Nonuniform IV words expose swapped registers and wrong feed-forward.
     */
    check_state(trace.initial, custom);
    check_state(result.working, (sha256_state){
        0x530a31a5, 0, 1, 2, 0x530a31a8, 4, 5, 6});
    check_state(result.output, (sha256_state){
        0x530a31a5, 1, 3, 5, 0x530a31ac, 9, 11, 13});
}

static void test_invalid_compression(void)
{
    uint8_t block[64] = {0};
    sha256_options options = SHA256_OPTIONS_INIT;
    sha256_result result, saved;
    sha256_trace trace, saved_trace;
    memset(&result, 0xa5, sizeof result);
    memset(&trace, 0xa5, sizeof trace);
    memcpy(&saved, &result, sizeof saved);
    memcpy(&saved_trace, &trace, sizeof saved_trace);
    options.steps = 0;
    CHECK(sha256_compress(block, &options, &result, &trace) == -1);
    options.steps = 65;
    CHECK(sha256_compress(block, &options, &result, &trace) == -1);
    CHECK(sha256_compress(NULL, NULL, &result, &trace) == -1);
    CHECK(sha256_compress(block, NULL, NULL, &trace) == -1);
    CHECK(memcmp(&result, &saved, sizeof result) == 0);
    CHECK(memcmp(&trace, &saved_trace, sizeof trace) == 0);
}

static void check_digest(const uint8_t *data, size_t length, const char *expected,
                         const sha256_options *options)
{
    static const char hex[] = "0123456789abcdef";
    uint8_t digest[32];
    char actual[65];
    CHECK(sha256_hash(data, length, digest, options) == 0);
    for (unsigned i = 0; i < 32; ++i) {
        actual[2 * i] = hex[digest[i] >> 4];
        actual[2 * i + 1] = hex[digest[i] & 15];
    }
    actual[64] = '\0';
    if (strcmp(actual, expected) != 0) {
        fprintf(stderr, "digest for %zu bytes: expected %s, got %s\n", length, expected, actual);
        exit(EXIT_FAILURE);
    }
}

static void test_hash(void)
{
    /* Standard vectors: NIST worked examples and NSRL test data.
     * https://www.nist.gov/itl/ai/ai-standards-and-guidelines-group/nsrl-test-data
     */
    static const uint8_t abc[] = "abc";
    static const uint8_t two_blocks[] =
        "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    check_digest(NULL, 0,
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", NULL);
    check_digest(abc, 3,
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", NULL);
    check_digest(two_blocks, sizeof two_blocks - 1,
        "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1", NULL);
    uint8_t *million_a = malloc(1000000);
    CHECK(million_a != NULL);
    memset(million_a, 'a', 1000000);
    check_digest(million_a, 1000000,
        "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0", NULL);
    free(million_a);

    sha256_options options = SHA256_OPTIONS_INIT;
    check_digest(abc, 3,
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", &options);
    const sha256_state zero = {0};
    options.steps = 1;
    options.iv = &zero;
    /* Padded abc, zero IV: T1=K0+W0=0xa3ec9318, T2=0. */
    check_digest(abc, 3,
        "a3ec9318000000000000000000000000a3ec9318000000000000000000000000", &options);

    const uint8_t full_block[64] = {0};
    /* One step per block, starting from zero IV. First block yields
     * a=e=K0. Padding block starts with W0=0x80000000. For x=K0,
     * Sigma0(x)=0x44defebd, Sigma1(x)=0xd715b5da; second T1=0x999fe572.
     * These literals check reduced-step chaining independently of the wrapper.
     */
    check_digest(full_block, sizeof full_block,
        "210913c7428a2f980000000000000000dc2a150a428a2f980000000000000000", &options);
}

static void test_invalid_hash(void)
{
    const uint8_t data = 0;
    uint8_t digest[32], saved[32];
    sha256_options options = SHA256_OPTIONS_INIT;
    memset(digest, 0xa5, sizeof digest);
    memcpy(saved, digest, sizeof saved);
    options.steps = 0;
    CHECK(sha256_hash(&data, 1, digest, &options) == -1);
    options.steps = 65;
    CHECK(sha256_hash(&data, 1, digest, &options) == -1);
    CHECK(sha256_hash(NULL, 1, digest, NULL) == -1);
    CHECK(sha256_hash(&data, 1, NULL, NULL) == -1);
#if SIZE_MAX > UINT64_MAX / 8
    CHECK(sha256_hash(&data, (size_t)(UINT64_MAX / 8) + 1, digest, NULL) == -1);
#endif
    CHECK(memcmp(digest, saved, sizeof digest) == 0);
}

int main(void)
{
    test_compression();
    test_invalid_compression();
    test_hash();
    test_invalid_hash();
    puts("C SHA-256 tests passed (compression, traces, IV, vectors, invalid inputs)");
    return EXIT_SUCCESS;
}
