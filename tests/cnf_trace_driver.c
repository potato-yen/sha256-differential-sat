/* Test-only bridge from raw blocks to the independent C reference trace. */
#include "sha256.h"
#include "literature_pairs.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void print_state(sha256_state s)
{
    printf("%08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32
           " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 "\n",
           s.a, s.b, s.c, s.d, s.e, s.f, s.g, s.h);
}

int main(int argc, char **argv)
{
    enum { STEPS = 18 };
    if (argc == 2 && strcmp(argv[1], "--pairs") == 0) {
        for (size_t p = 0; p < sizeof pairs / sizeof pairs[0]; ++p)
            for (unsigned m = 0; m < 2; ++m) {
                for (unsigned w = 0; w < 16; ++w)
                    printf("%08" PRIx32, pairs[p].message[m][w]);
                putchar('\n');
            }
        return EXIT_SUCCESS;
    }

    uint8_t block[SHA256_BLOCK_SIZE];
    const sha256_options options = {STEPS, NULL};
    sha256_result result;
    sha256_trace trace;
    if (argc != 1 || fread(block, 1, sizeof block, stdin) != sizeof block
        || fgetc(stdin) != EOF || ferror(stdin)
        || sha256_compress(block, &options, &result, &trace) != 0)
        return EXIT_FAILURE;

    for (unsigned t = 0; t < STEPS; ++t)
        printf("%08" PRIx32 "%c", trace.w[t], t + 1 == STEPS ? '\n' : ' ');
    print_state(trace.initial);
    for (unsigned t = 0; t < STEPS; ++t)
        print_state(trace.after_step[t]);
    print_state(result.output);
    return EXIT_SUCCESS;
}
