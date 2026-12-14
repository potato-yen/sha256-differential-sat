/* Bridge from raw message blocks to independent C reference traces and pair checks. */
#include "sha256.h"
#include "literature_pairs.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    STEPS = 18,
    GROUP_A_TOTAL = 18,
    GROUP_B_TOTAL = 36,
    TABLE1_TOTAL = 162,
    GROUP_C_PER_MESSAGE = 32,
    GROUP_C_TOTAL = 64
};

/* Sanadhya & Sarkar (2008), Table 1 (p. 6): XOR differences after step i
 * in column order W, a, b, c, d, e, f, g, h.
 */
static const uint32_t table1_path[STEPS][9] = {
    /* 0 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /* 1 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /* 2 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /* 3 */ {0x80000000, 0x80000000, 0,          0,          0,          0x80000000, 0,          0,          0},
    /* 4 */ {0x22140240, 0,          0x80000000, 0,          0,          0x20040200, 0x80000000, 0,          0},
    /* 5 */ {0x42851098, 0,          0,          0x80000000, 0,          0x80000000, 0x20040200, 0x80000000, 0},
    /* 6 */ {0x22140240, 0,          0,          0,          0x80000000, 0,          0x80000000, 0x20040200, 0x80000000},
    /* 7 */ {0,          0,          0,          0,          0,          0x80000000, 0,          0x80000000, 0x20040200},
    /* 8 */ {0x22140240, 0,          0,          0,          0,          0,          0x80000000, 0,          0x80000000},
    /* 9 */ {0,          0,          0,          0,          0,          0,          0,          0x80000000, 0},
    /*10 */ {0,          0,          0,          0,          0,          0,          0,          0,          0x80000000},
    /*11 */ {0x80000000, 0,          0,          0,          0,          0,          0,          0,          0},
    /*12 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /*13 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /*14 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /*15 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /*16 */ {0,          0,          0,          0,          0,          0,          0,          0,          0},
    /*17 */ {0,          0,          0,          0,          0,          0,          0,          0,          0}
};

static uint32_t rotr32(uint32_t x, unsigned n)
{
    return (x >> n) | (x << (32U - n));
}

static uint32_t big_sigma0(uint32_t x)
{
    return rotr32(x, 2U) ^ rotr32(x, 13U) ^ rotr32(x, 22U);
}

static uint32_t big_sigma1(uint32_t x)
{
    return rotr32(x, 6U) ^ rotr32(x, 11U) ^ rotr32(x, 25U);
}

static unsigned word_bit(uint32_t x, unsigned i)
{
    return (unsigned)((x >> i) & UINT32_C(1));
}

static void state_words(sha256_state s, uint32_t out[8])
{
    out[0] = s.a; out[1] = s.b; out[2] = s.c; out[3] = s.d;
    out[4] = s.e; out[5] = s.f; out[6] = s.g; out[7] = s.h;
}

static int same_state(sha256_state x, sha256_state y)
{
    return x.a == y.a && x.b == y.b && x.c == y.c && x.d == y.d
        && x.e == y.e && x.f == y.f && x.g == y.g && x.h == y.h;
}

static void print_state_inline(sha256_state s)
{
    printf("%08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32
           " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32,
           s.a, s.b, s.c, s.d, s.e, s.f, s.g, s.h);
}

static void print_state(sha256_state s)
{
    print_state_inline(s);
    putchar('\n');
}

/* Count how many of the 32 approved Table 2 bit conditions (Group C) hold on trace. */
static unsigned count_group_c_message(const sha256_trace *trace, char checks[GROUP_C_PER_MESSAGE + 1])
{
    static const unsigned idx_9_18_29[] = {9U, 18U, 29U};
    static const unsigned idx_6_20_25[] = {6U, 20U, 25U};
    static const unsigned idx_step5_w5[] = {3U, 4U, 7U, 12U, 16U, 18U, 23U, 25U, 30U};
    static const unsigned idx_step7_e6[] = {9U, 18U, 29U, 31U};
    static const unsigned idx_6_9_18[] = {6U, 9U, 18U};

    const sha256_state *s = trace->after_step;
    const uint32_t *w = trace->w;
    /* One ASCII flag per selected bit, in Table 2 order. */
    unsigned n = 0U;

    /* Table 2, Step 4 (8 conditions) */
    checks[n++] = '0' + (word_bit(s[3].b, 31U) == word_bit(s[3].c, 31U));
    checks[n++] = '0' + (word_bit(s[3].f, 31U) == word_bit(s[3].g, 31U));
    const uint32_t s0_a3 = big_sigma0(s[3].a);
    for (size_t k = 0; k < sizeof idx_9_18_29 / sizeof idx_9_18_29[0]; ++k)
        checks[n++] = '0' + ((word_bit(w[4], idx_9_18_29[k]) ^ 1U) == word_bit(s0_a3, idx_9_18_29[k]));
    const uint32_t s1_e3 = big_sigma1(s[3].e);
    for (size_t k = 0; k < sizeof idx_6_20_25 / sizeof idx_6_20_25[0]; ++k)
        checks[n++] = '0' + ((word_bit(w[4], idx_6_20_25[k]) ^ 1U) == word_bit(s1_e3, idx_6_20_25[k]));

    /* Table 2, Step 5 (14 conditions) */
    checks[n++] = '0' + ((word_bit(s[4].a, 31U) ^ 1U) == word_bit(s[4].c, 31U));
    checks[n++] = '0' + (word_bit(s[4].e, 31U) == 1U);
    for (size_t k = 0; k < sizeof idx_9_18_29 / sizeof idx_9_18_29[0]; ++k)
        checks[n++] = '0' + (word_bit(s[3].e, idx_9_18_29[k]) == word_bit(s[3].f, idx_9_18_29[k]));
    const uint32_t s1_e4 = big_sigma1(s[4].e);
    for (size_t k = 0; k < sizeof idx_step5_w5 / sizeof idx_step5_w5[0]; ++k)
        checks[n++] = '0' + ((word_bit(w[5], idx_step5_w5[k]) ^ 1U) == word_bit(s1_e4, idx_step5_w5[k]));

    /* Table 2, Step 6 (1 condition) */
    checks[n++] = '0' + (word_bit(s[5].a, 31U) == word_bit(s[5].b, 31U));

    /* Table 2, Step 7 (4 conditions) */
    for (size_t k = 0; k < sizeof idx_step7_e6 / sizeof idx_step7_e6[0]; ++k)
        checks[n++] = '0' + (word_bit(s[6].e, idx_step7_e6[k]) == 1U);

    /* Table 2, Step 8 (3 conditions): 32-bit modular sum Sigma1(e7) + h7 */
    const uint32_t sum8 = (uint32_t)(big_sigma1(s[7].e) + s[7].h);
    for (size_t k = 0; k < sizeof idx_6_9_18 / sizeof idx_6_9_18[0]; ++k)
        checks[n++] = '0' + ((word_bit(w[8], idx_6_9_18[k]) ^ 1U) == word_bit(sum8, idx_6_9_18[k]));

    /* Table 2, Steps 9 and 10 (2 conditions) */
    checks[n++] = '0' + (word_bit(s[8].e, 31U) == 1U);
    checks[n++] = '0' + (word_bit(s[9].e, 31U) == 1U);

    checks[n] = '\0';
    unsigned satisfied = 0U;
    for (unsigned i = 0; i < n; ++i)
        satisfied += checks[i] == '1';
    return satisfied;
}

static int verify_pair(void)
{
    uint8_t blocks[2][SHA256_BLOCK_SIZE];
    const sha256_options options = {STEPS, &SHA256_STANDARD_IV};
    sha256_result result[2];
    sha256_trace trace[2];

    if (fread(blocks, 1, sizeof blocks, stdin) != sizeof blocks
        || fgetc(stdin) != EOF || ferror(stdin))
        return EXIT_FAILURE;
    for (unsigned m = 0; m < 2U; ++m) {
        if (sha256_compress(blocks[m], &options, &result[m], &trace[m]) != 0
            || trace[m].steps != STEPS
            || !same_state(trace[m].initial, SHA256_STANDARD_IV)
            || !same_state(trace[m].after_step[STEPS - 1], result[m].working))
            return EXIT_FAILURE;
    }

    const int distinct = memcmp(blocks[0], blocks[1], SHA256_BLOCK_SIZE) != 0;
    const int working_equal = same_state(result[0].working, result[1].working);
    const int output_equal = same_state(result[0].output, result[1].output);

    unsigned group_a_words = 0U;
    unsigned group_b_words = 0U;
    unsigned table1_words = 0U;
    for (unsigned t = 0; t < STEPS; ++t) {
        if ((trace[0].w[t] ^ trace[1].w[t]) == table1_path[t][0]) {
            ++group_a_words;
            ++table1_words;
        }
        uint32_t left[8], right[8];
        state_words(trace[0].after_step[t], left);
        state_words(trace[1].after_step[t], right);
        for (unsigned r = 0; r < 8U; ++r) {
            if ((left[r] ^ right[r]) == table1_path[t][r + 1U]) {
                ++table1_words;
                if (r == 0U || r == 4U)
                    ++group_b_words;
            }
        }
    }

    char checks[GROUP_C_PER_MESSAGE + 1];
    const unsigned c_m1 = count_group_c_message(&trace[0], checks);
    const unsigned c_m2 = count_group_c_message(&trace[1], checks);
    const unsigned c_total = c_m1 + c_m2;

    printf("{\n"
           "  \"distinct\": %s,\n"
           "  \"working_equal\": %s,\n"
           "  \"output_equal\": %s,\n"
           "  \"group_a_words\": %u,\n"
           "  \"group_a_total\": %u,\n"
           "  \"group_a_match\": %s,\n"
           "  \"group_b_words\": %u,\n"
           "  \"group_b_total\": %u,\n"
           "  \"group_b_match\": %s,\n"
           "  \"table1_words\": %u,\n"
           "  \"table1_total\": %u,\n"
           "  \"table1_match\": %s,\n"
           "  \"group_c_m1_satisfied\": %u,\n"
           "  \"group_c_m2_satisfied\": %u,\n"
           "  \"group_c_satisfied\": %u,\n"
           "  \"group_c_total\": %u,\n"
           "  \"group_c_match\": %s,\n"
           "  \"m1_working\": \"",
           distinct ? "true" : "false",
           working_equal ? "true" : "false",
           output_equal ? "true" : "false",
           group_a_words, (unsigned)GROUP_A_TOTAL, group_a_words == GROUP_A_TOTAL ? "true" : "false",
           group_b_words, (unsigned)GROUP_B_TOTAL, group_b_words == GROUP_B_TOTAL ? "true" : "false",
           table1_words, (unsigned)TABLE1_TOTAL, table1_words == TABLE1_TOTAL ? "true" : "false",
           c_m1, c_m2, c_total, (unsigned)GROUP_C_TOTAL, c_total == GROUP_C_TOTAL ? "true" : "false");
    print_state_inline(result[0].working);
    printf("\",\n  \"m2_working\": \"");
    print_state_inline(result[1].working);
    printf("\",\n  \"m1_output\": \"");
    print_state_inline(result[0].output);
    printf("\",\n  \"m2_output\": \"");
    print_state_inline(result[1].output);
    printf("\"\n}\n");
    return EXIT_SUCCESS;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--pairs") == 0) {
        for (size_t p = 0; p < sizeof pairs / sizeof pairs[0]; ++p)
            for (unsigned m = 0; m < 2; ++m) {
                for (unsigned w = 0; w < 16; ++w)
                    printf("%08" PRIx32, pairs[p].message[m][w]);
                putchar('\n');
            }
        return EXIT_SUCCESS;
    }
    if (argc == 2 && strcmp(argv[1], "--verify-pair") == 0)
        return verify_pair();

    if (argc == 2 && strcmp(argv[1], "--table1") == 0) {
        for (unsigned i = 0; i < STEPS; ++i)
            for (unsigned j = 0; j < 9; ++j)
                printf("%08" PRIx32 "%c", table1_path[i][j], j == 8 ? '\n' : ' ');
        return EXIT_SUCCESS;
    }
    const int dashboard = argc == 2 && strcmp(argv[1], "--dashboard") == 0;
    uint8_t block[SHA256_BLOCK_SIZE];
    const sha256_options options = {STEPS, NULL};
    sha256_result result;
    sha256_trace trace;
    if ((!dashboard && argc != 1) || fread(block, 1, sizeof block, stdin) != sizeof block
        || fgetc(stdin) != EOF || ferror(stdin)
        || sha256_compress(block, &options, &result, &trace) != 0)
        return EXIT_FAILURE;

    for (unsigned t = 0; t < STEPS; ++t)
        printf("%08" PRIx32 "%c", trace.w[t], t + 1 == STEPS ? '\n' : ' ');
    print_state(trace.initial);
    for (unsigned t = 0; t < STEPS; ++t)
        print_state(trace.after_step[t]);
    print_state(result.output);
    if (dashboard) {
        char checks[GROUP_C_PER_MESSAGE + 1];
        count_group_c_message(&trace, checks);
        puts(checks);
    }
    return EXIT_SUCCESS;
}
