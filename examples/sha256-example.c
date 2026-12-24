#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#include "sha256.h"

static void print_state(const char *label, const sha256_state *state)
{
    printf("%s: %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32
           " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %08" PRIx32 "\n",
           label, state->a, state->b, state->c, state->d,
           state->e, state->f, state->g, state->h);
}

int main(void)
{
    /* Complete hash: standard IV, 64 steps, automatic padding. */
    const uint8_t message[] = "abc";
    uint8_t digest[SHA256_DIGEST_SIZE];
    if (sha256_hash(message, sizeof message - 1, digest, NULL) != 0) {
        fputs("SHA-256 hashing failed\n", stderr);
        return EXIT_FAILURE;
    }

    printf("SHA-256(abc): ");
    for (unsigned i = 0; i < SHA256_DIGEST_SIZE; ++i)
        printf("%02x", (unsigned)digest[i]);
    putchar('\n');

    /* Reduced-step compression: exactly 64 zero bytes, without padding.
     * Edit block, options.steps or options.iv to try other inputs.
     */
    uint8_t block[SHA256_BLOCK_SIZE] = {0};
    sha256_options options = SHA256_OPTIONS_INIT;
    sha256_result result;
    sha256_trace trace;
    options.steps = 18;

    if (sha256_compress(block, &options, &result, &trace) != 0) {
        fputs("SHA-256 compression failed\n", stderr);
        return EXIT_FAILURE;
    }

    puts("\n18-step compression of a 64-byte zero block (no padding):");
    printf("W[16]: %08" PRIx32 ", W[17]: %08" PRIx32 "\n",
           trace.w[16], trace.w[17]);
    printf("a after step 17: %08" PRIx32 "\n", trace.after_step[17].a);
    puts("State words below are ordered a, b, c, d, e, f, g, h.");
    print_state("Final working state", &result.working);
    print_state("Feed-forward output", &result.output);

    return EXIT_SUCCESS;
}
