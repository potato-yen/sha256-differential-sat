#include "sha256.h"
#include "literature_pairs.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Same paper, Table 1 (p. 6): literal XOR differences, in column order
 * W, a, b, c, d, e, f, g, h. Expand the printed ranges 0-2 and 12-17
 * into individual rows. Index i denotes the state AFTER zero-based step i.
 * These expected values come from the paper, not the implementation or
 * its output, and include all eight registers (not just a and e).
 */
static const uint32_t path[18][9] = {
    /* i   W           a           b           c           d           e           f           g           h */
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

static unsigned failures;

static void check_word(unsigned table, int step, const char *check,
                       const char *field, uint32_t expected, uint32_t actual)
{
    if (actual != expected) {
        fprintf(stderr, "Table %u pair, step %d, %s %s: expected 0x%08"
                PRIx32 ", actual 0x%08" PRIx32 "\n",
                table, step, check, field, expected, actual);
        ++failures;
    }
}

static void state_words(sha256_state state, uint32_t words[8])
{
    /* Do not assume struct members form an array or compare padding bytes. */
    words[0] = state.a; words[1] = state.b;
    words[2] = state.c; words[3] = state.d;
    words[4] = state.e; words[5] = state.f;
    words[6] = state.g; words[7] = state.h;
}

static void check_state(unsigned table, int step, const char *check,
                        sha256_state expected, sha256_state actual)
{
    static const char *const names[] = {"a", "b", "c", "d", "e", "f", "g", "h"};
    uint32_t left[8], right[8];
    state_words(expected, left);
    state_words(actual, right);
    for (unsigned r = 0; r < 8; ++r)
        check_word(table, step, check, names[r], left[r], right[r]);
}

int main(void)
{
    const sha256_options options = {18, &SHA256_STANDARD_IV};
    static const char *const names[] = {"W", "a", "b", "c", "d", "e", "f", "g", "h"};

    for (size_t p = 0; p < sizeof pairs / sizeof pairs[0]; ++p) {
        const unsigned table = pairs[p].table;
        const unsigned before = failures;
        uint8_t blocks[2][SHA256_BLOCK_SIZE];
        sha256_result result[2];
        sha256_trace trace[2];

        for (unsigned m = 0; m < 2; ++m) {
            for (unsigned w = 0; w < 16; ++w) {
                /* Explicit big-endian serialization, independent of host order. */
                const uint32_t word = pairs[p].message[m][w];
                blocks[m][4 * w]     = (uint8_t)(word >> 24);
                blocks[m][4 * w + 1] = (uint8_t)(word >> 16);
                blocks[m][4 * w + 2] = (uint8_t)(word >> 8);
                blocks[m][4 * w + 3] = (uint8_t)word;
            }
        }
        check_word(table, -1, "distinct raw blocks", "M1 != M2", 1,
                   (uint32_t)(memcmp(blocks[0], blocks[1], sizeof blocks[0]) != 0));
        for (unsigned m = 0; m < 2; ++m) {
            if (sha256_compress(blocks[m], &options, &result[m], &trace[m]) != 0) {
                fprintf(stderr, "Table %u pair, M%u: compression failed\n", table, m + 1);
                return EXIT_FAILURE;
            }
            const char *const message = m == 0 ? "M1" : "M2";
            check_word(table, 17, message, "trace.steps", 18, trace[m].steps);
            check_state(table, -1, message, SHA256_STANDARD_IV, trace[m].initial);
            for (unsigned w = 0; w < 16; ++w)
                check_word(table, (int)w, message, "W (big-endian input)",
                           pairs[p].message[m][w], trace[m].w[w]);
            check_state(table, 17, message, trace[m].after_step[17], result[m].working);

            uint32_t iv[8], working[8], output[8];
            state_words(SHA256_STANDARD_IV, iv);
            state_words(result[m].working, working);
            state_words(result[m].output, output);
            for (unsigned r = 0; r < 8; ++r)
                check_word(table, 17, m == 0 ? "M1 feed-forward" : "M2 feed-forward",
                           names[r + 1], (uint32_t)(iv[r] + working[r]), output[r]);
        }
        check_state(table, 17, "working collision (expected M1, actual M2)",
                    result[0].working, result[1].working);
        check_state(table, 17, "output collision (expected M1, actual M2)",
                    result[0].output, result[1].output);

        for (unsigned i = 0; i < 18; ++i) {
            uint32_t left[8], right[8];
            state_words(trace[0].after_step[i], left);
            state_words(trace[1].after_step[i], right);
            check_word(table, (int)i, "Table 1 XOR difference", names[0],
                       path[i][0], trace[0].w[i] ^ trace[1].w[i]);
            for (unsigned r = 0; r < 8; ++r)
                check_word(table, (int)i, "Table 1 XOR difference", names[r + 1],
                           path[i][r + 1], left[r] ^ right[r]);
        }
        if (failures == before)
            printf("Table %u pair passed: distinct blocks, 18-step working/output collision, "
                   "Table 1 XOR path (18 steps x 9 words)\n", table);
    }
    if (failures != 0) {
        fprintf(stderr, "%u literature collision checks failed\n", failures);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
