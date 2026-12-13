#include "sha256.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Alamgir, Nejati & Bright (2024), docs/references/paper5.pdf, Tables 4 and 5.
 * Table 4 omits a leading zero in the lower 128 bits of h0 and shifts the
 * printed word breaks. Table 5 gives the four 32-bit E words explicitly.
 */
static const sha256_state chaining_value = {
    0xafea2566, 0x1e0a73e2, 0xda747de7, 0x34381a7f,
    0x06f4c0d9, 0x8897dd98, 0xc592ba6a, 0xd2aa5e80
};

/* Literal Table 4 words, with the short final word zero-extended. */
static const sha256_state printed_chaining_value = {
    0xafea2566, 0x1e0a73e2, 0xda747de7, 0x34381a7f,
    0x6f4c0d98, 0x897dd98c, 0x592ba6ad, 0x02aa5e80
};

static const uint32_t messages[2][16] = {
    {0x5b5058d2, 0x901f87fb, 0x254bcfa2, 0x5f8d7dc1,
     0xfb1053be, 0x0622e1f8, 0xda8801c2, 0xa951cfbb,
     0x5db42ffd, 0x683b4391, 0xf87eabbd, 0xe928b976,
     0x3675cc55, 0x6ebe78be, 0xe3031536, 0xc2de906f},
    {0x5b5058d2, 0x901f87fb, 0x254bcfa2, 0x5f8d7dc1,
     0xfb1053be, 0x0622e1f8, 0xda8801c2, 0x9737d17b,
     0x5db43001, 0x683b4391, 0xf8812bbd, 0xe928b976,
     0x3675cc55, 0x6ebe78be, 0xe3031536, 0xc2de906b}
};

static const sha256_state expected_output = {
    0xd0e019f7, 0x408269d3, 0x24296a7b, 0x30df8e7f,
    0x95d2bff8, 0x34e2bca6, 0x6c50a294, 0xddb4254a
};

static int states_equal(sha256_state left, sha256_state right)
{
    return left.a == right.a && left.b == right.b &&
           left.c == right.c && left.d == right.d &&
           left.e == right.e && left.f == right.f &&
           left.g == right.g && left.h == right.h;
}

int main(void)
{
    uint8_t blocks[2][SHA256_BLOCK_SIZE];
    for (size_t m = 0; m < 2; ++m) {
        for (size_t w = 0; w < 16; ++w) {
            const uint32_t word = messages[m][w];
            blocks[m][4 * w]     = (uint8_t)(word >> 24);
            blocks[m][4 * w + 1] = (uint8_t)(word >> 16);
            blocks[m][4 * w + 2] = (uint8_t)(word >> 8);
            blocks[m][4 * w + 3] = (uint8_t)word;
        }
    }
    if (memcmp(blocks[0], blocks[1], sizeof blocks[0]) == 0) {
        fputs("Alamgir Table 4: expected distinct blocks\n", stderr);
        return EXIT_FAILURE;
    }

    const sha256_options options = {38, &chaining_value};
    sha256_result result[2];
    for (size_t m = 0; m < 2; ++m) {
        if (sha256_compress(blocks[m], &options, &result[m], NULL) != 0 ||
            !states_equal(result[m].output, expected_output)) {
            fprintf(stderr, "Alamgir Table 4: message %zu did not produce h1\n", m + 1);
            return EXIT_FAILURE;
        }
    }
    if (!states_equal(result[0].working, result[1].working)) {
        fputs("Alamgir Table 4: final working states differ\n", stderr);
        return EXIT_FAILURE;
    }

    const sha256_state output = result[0].output;
    printf("Alamgir Table 4 passed: distinct blocks, 38-step SFS collision\n"
           "h1: %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32
           " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 "\n",
           output.a, output.b, output.c, output.d,
           output.e, output.f, output.g, output.h);

    const struct {
        sha256_options options;
        const char *name;
    } controls[] = {
        {{38, &printed_chaining_value}, "38 steps with literal Table 4 words"},
        {{38, &SHA256_STANDARD_IV}, "38 steps with standard IV"},
        {{64, &chaining_value}, "64 steps with the Table 5 chaining value"}
    };
    for (size_t i = 0; i < sizeof controls / sizeof controls[0]; ++i) {
        if (sha256_compress(blocks[0], &controls[i].options, &result[0], NULL) != 0 ||
            sha256_compress(blocks[1], &controls[i].options, &result[1], NULL) != 0 ||
            states_equal(result[0].output, result[1].output)) {
            fprintf(stderr, "Alamgir Table 4: expected unequal outputs for %s\n", controls[i].name);
            return EXIT_FAILURE;
        }
        printf("Control passed: unequal outputs for %s\n", controls[i].name);
    }
    return EXIT_SUCCESS;
}
