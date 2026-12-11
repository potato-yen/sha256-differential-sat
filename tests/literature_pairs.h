#ifndef LITERATURE_PAIRS_H
#define LITERATURE_PAIRS_H

#include <stdint.h>

/* Sanadhya & Sarkar (2008), Attacking Reduced Round SHA-256,
 * docs/references/2008-142.pdf, Section 6.3, Tables 3 and 4 (p. 9).
 * Each row below is an independently transcribed M1 or M2, words 0..15.
 * Only these 16 words form the raw 512-bit block. W16 and W17 must be
 * computed by sha256_compress's real message expansion, never supplied.
 */
static const struct {
    unsigned table;
    uint32_t message[2][16];
} pairs[] = {
    {3, {
        {0xccea5c17, 0x53ad1a2d, 0x141db23c, 0xb6acfaa8,
         0x5ee7fe4d, 0x53c5b764, 0x2bf20d44, 0x87d63bf6,
         0x63a07869, 0xf305fdea, 0x26ee271f, 0xb973b91c,
         0xd0f87828, 0xb724a487, 0xa295fa2a, 0x0a67c97a},
        {0xccea5c17, 0x53ad1a2d, 0x141db23c, 0x36acfaa8,
         0x7cf3fc0d, 0x1140a7fc, 0x09e60f04, 0x87d63bf6,
         0x41b47a29, 0xf305fdea, 0x26ee271f, 0x3973b91c,
         0xd0f87828, 0xb724a487, 0xa295fa2a, 0x0a67c97a}
    }},
    {4, {
        {0xed919421, 0xaa75e4fe, 0x8548d0e0, 0x9c1888f7,
         0x1da3fc3d, 0xa11f7a02, 0xbb463b64, 0xe9b28365,
         0x323ecf28, 0x8097e497, 0x4343b78b, 0xdc484e91,
         0xbf588b4b, 0x8401140a, 0x42499da1, 0xf88a3e2e},
        {0xed919421, 0xaa75e4fe, 0x8548d0e0, 0x1c1888f7,
         0x3fb7fe7d, 0xe39a6a9a, 0x99523924, 0xe9b28365,
         0x102acd68, 0x8097e497, 0x4343b78b, 0x5c484e91,
         0xbf588b4b, 0x8401140a, 0x42499da1, 0xf88a3e2e}
    }}
};

#endif
