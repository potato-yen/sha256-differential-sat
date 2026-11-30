/* Test-only stdin adapter for comparison with Python hashlib. */
#include "sha256.h"

#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    size_t size = 0, capacity = 4096;
    uint8_t *data = malloc(capacity);
    uint8_t digest[SHA256_DIGEST_SIZE];
    if (data == NULL) return EXIT_FAILURE;
    for (;;) {
        size_t count = fread(data + size, 1, capacity - size, stdin);
        size += count;
        if (ferror(stdin)) {
            free(data);
            return EXIT_FAILURE;
        }
        if (feof(stdin)) break;
        if (size == capacity) {
            if (capacity > SIZE_MAX / 2) {
                free(data);
                return EXIT_FAILURE;
            }
            capacity *= 2;
            uint8_t *next = realloc(data, capacity);
            if (next == NULL) {
                free(data);
                return EXIT_FAILURE;
            }
            data = next;
        }
    }
    int status = sha256_hash(data, size, digest, NULL);
    free(data);
    if (status != 0) return EXIT_FAILURE;
    for (unsigned i = 0; i < SHA256_DIGEST_SIZE; ++i)
        printf("%02x", (unsigned)digest[i]);
    putchar('\n');
    return EXIT_SUCCESS;
}
