#include "sha256.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Diagnostic investigation, not a requirement that literature conditions hold.
 * Exit failure is reserved for execution/trace/collision prerequisites and I/O.
 * Source conditions, literal probes, and alternatives are kept separate.
 * Source: Sanadhya & Sarkar (2008), Table 2 and section 6.1 (pp. 7-8).
 * All state indices are AFTER the step.
 */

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

enum { SAMPLE_COUNT = 4 };
enum category { ORIGINAL, LITERAL, ALTERNATIVE, OBSERVATION, CATEGORY_COUNT };
enum status { SATISFIED, VIOLATED, AMBIGUOUS, STATUS_COUNT };
static const char *const status_names[] = {"SATISFIED", "VIOLATED", "AMBIGUOUS"};
static const char *const category_names[] = {
    "Original Table 2 and section 6.1 conditions",
    "Literal probes of ambiguous entries",
    "Alternative interpretations (not corrections)",
    "Observed path and carry probes"
};
static const unsigned P[] = {9, 18, 29};
static const unsigned Q[] = {6, 20, 25};
static const unsigned U[] = {6, 9, 18, 20, 25, 29};
static const unsigned V[] = {3, 4, 7, 12, 16, 18, 23, 25, 30};
static const unsigned P_MSB[] = {9, 18, 29, 31};
static const unsigned S61_9[] = {7, 8};
static const unsigned S61_18[] = {10, 11, 12, 13, 14, 15, 16, 17};
static const unsigned S61_29[] = {26, 27, 28};

static struct sample {
    sha256_trace trace;
    sha256_result result;
    uint32_t r4;
    uint32_t rest_printed;
} samples[SAMPLE_COUNT];
static unsigned counts[CATEGORY_COUNT][STATUS_COUNT];
static enum category category;
static int markdown;

static uint32_t rotr(uint32_t x, unsigned n)
{
    return (x >> n) | (x << (32 - n));
}

static uint32_t Sigma0(uint32_t x)
{
    return rotr(x, 2) ^ rotr(x, 13) ^ rotr(x, 22);
}

static uint32_t Sigma1(uint32_t x)
{
    return rotr(x, 6) ^ rotr(x, 11) ^ rotr(x, 25);
}

static uint32_t Ch(uint32_t x, uint32_t y, uint32_t z)
{
    return (x & y) ^ (~x & z);
}

static unsigned bit(uint32_t x, unsigned i)
{
    return (unsigned)((x >> i) & UINT32_C(1));
}

/* Carry INTO bit i for the specifically grouped, two-input sum x+y.
 * Carries in a different associative grouping need not have these values.
 */
static unsigned carry_in(uint32_t x, uint32_t y, unsigned i)
{
    if (i == 0) return 0;
    const uint64_t low_mask = (UINT64_C(1) << i) - UINT64_C(1);
    return (unsigned)((((uint64_t)x & low_mask) + ((uint64_t)y & low_mask)) >> i);
}

static int same_state(sha256_state x, sha256_state y)
{
    return x.a == y.a && x.b == y.b && x.c == y.c && x.d == y.d
        && x.e == y.e && x.f == y.f && x.g == y.g && x.h == y.h;
}

static int prepare(void)
{
    const sha256_options options = {18, &SHA256_STANDARD_IV};
    for (unsigned p = 0; p < 2; ++p) {
        if (memcmp(pairs[p].message[0], pairs[p].message[1],
                   sizeof pairs[p].message[0]) == 0) {
            fprintf(stderr, "Table %u: messages are not distinct\n", pairs[p].table);
            return 0;
        }
        for (unsigned m = 0; m < 2; ++m) {
            const unsigned n = 2*p + m;
            uint8_t block[SHA256_BLOCK_SIZE];
            for (unsigned w = 0; w < 16; ++w)
                for (unsigned b = 0; b < 4; ++b)
                    block[4*w+b] = (uint8_t)(pairs[p].message[m][w] >> (24-8*b));
            struct sample *s = &samples[n];
            if (sha256_compress(block, &options, &s->result, &s->trace) != 0
                || s->trace.steps != 18
                || !same_state(s->trace.initial, SHA256_STANDARD_IV)
                || !same_state(s->result.working, s->trace.after_step[17])) {
                fprintf(stderr, "Table %u M%u: compression/trace prerequisite failed\n",
                        pairs[p].table, m+1);
                return 0;
            }
            for (unsigned w = 0; w < 16; ++w) {
                if (s->trace.w[w] != pairs[p].message[m][w]) {
                    fprintf(stderr, "Table %u M%u: input serialization failed\n",
                            pairs[p].table, m+1);
                    return 0;
                }
            }
            const sha256_state t = s->trace.after_step[3];
            /* R4 is OUR explicitly defined full non-W4 sum from equation (1),
             * NOT an assumed repair of the paper's inconsistent `rest` formula.
             */
            s->r4 = t.d + Sigma1(t.e) + Ch(t.e, t.f, t.g) + t.h + UINT32_C(0x3956c25b);
            /* Evaluate the p.8 expression for each message. The literal
             * printed identities below use the unprimed M1 value for BOTH
             * messages; substituting M2's own expression is an alternative.
             */
            s->rest_printed = Sigma1(t.e) + Ch(t.e, t.f, t.g)
                            + s->trace.after_step[4].h + UINT32_C(0x3956c25b);
            if ((uint32_t)(s->r4 + s->trace.w[4]) != s->trace.after_step[4].e) {
                fprintf(stderr, "Table %u M%u: e4=R4+W4 prerequisite failed\n",
                        pairs[p].table, m+1);
                return 0;
            }
        }
        if (!same_state(samples[2*p].result.working, samples[2*p+1].result.working)
            || !same_state(samples[2*p].result.output, samples[2*p+1].result.output)) {
            fprintf(stderr, "Table %u: known collision prerequisite failed\n", pairs[p].table);
            return 0;
        }
    }
    return 1;
}

static void begin(enum category c)
{
    category = c;
    if (markdown) {
        printf("\n## %s\n\n", category_names[c]);
        puts("| Step | 原文條件／明確標示之探針 | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 | 備註 |");
        puts("|---|---|---|---|---|---|---|");
    }
}

static void ambiguous(unsigned step, const char *condition, const char *note)
{
    if (markdown) printf("| %u | %s", step, condition);
    for (unsigned n = 0; n < SAMPLE_COUNT; ++n) {
        ++counts[category][AMBIGUOUS];
        if (markdown) printf(" | AMBIGUOUS");
    }
    if (markdown) printf(" | %s |\n", note);
}

/* lhs/rhs retain complete words; the bit subscript is emitted independently.
 * A truth result is data, never an assertion that this heuristic must hold.
 */
static void bits(unsigned step, const char *condition, const unsigned *indices,
                 size_t length, const uint32_t lhs[SAMPLE_COUNT],
                 const uint32_t rhs[SAMPLE_COUNT], int negate_lhs,
                 const char *note)
{
    for (size_t j = 0; j < length; ++j) {
        const unsigned i = indices[j];
        if (markdown) printf("| %u | %s; i=%u", step, condition, i);
        for (unsigned n = 0; n < SAMPLE_COUNT; ++n) {
            const unsigned left = bit(lhs[n], i) ^ (unsigned)negate_lhs;
            const unsigned right = bit(rhs[n], i);
            const enum status status = left == right ? SATISFIED : VIOLATED;
            ++counts[category][status];
            if (markdown) printf(" | %s (%u=%u)", status_names[status], left, right);
        }
        if (markdown) printf(" | %s |\n", note);
    }
}

static void msb(unsigned step, const char *condition,
                const uint32_t lhs[SAMPLE_COUNT], const uint32_t rhs[SAMPLE_COUNT],
                const char *note)
{
    const unsigned indices[] = {31};
    bits(step, condition, indices, 1, lhs, rhs, 0, note);
}

static void words(unsigned step, const char *condition,
                  const uint32_t lhs[SAMPLE_COUNT], const uint32_t rhs[SAMPLE_COUNT],
                  const char *note)
{
    if (markdown) printf("| %u | %s",step,condition);
    for (unsigned n=0;n<SAMPLE_COUNT;++n) {
        const enum status status=lhs[n]==rhs[n] ? SATISFIED : VIOLATED;
        ++counts[category][status];
        if (markdown) printf(" | %s (%08" PRIx32 "=%08" PRIx32 ")",
                             status_names[status],lhs[n],rhs[n]);
    }
    if (markdown) printf(" | %s |\n",note);
}

static void original_conditions(void)
{
    uint32_t l[SAMPLE_COUNT], r[SAMPLE_COUNT];
    begin(ORIGINAL);
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[3].b;
        r[n]=samples[n].trace.after_step[3].c;
    }
    msb(4, "b3[i] = c3[i]", l, r, "Table 2 MAJ");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[3].f;
        r[n]=samples[n].trace.after_step[3].g;
    }
    msb(4, "f3[i] = g3[i]", l, r, "Table 2 IF");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.w[4]; r[n]=Sigma0(samples[n].trace.after_step[3].a);
    }
    bits(4, "NOT W4[i] = Sigma0(a3)[i]", P, 3, l, r, 1, "Table 2 a");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n)
        r[n]=Sigma1(samples[n].trace.after_step[3].e);
    bits(4, "NOT W4[i] = Sigma1(e3)[i]", Q, 3, l, r, 1, "Table 2 a");
    ambiguous(4, "bit differences Delta W4[i], i=9,18,29 propagate into e4",
              "Table 2 e is prose; no unique carry predicate. Pair probes below.");
    ambiguous(4, "sec 6.1 (1-2): W4[i] = rest[9]; i=7,8",
              "Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below.");
    ambiguous(4, "sec 6.1 (3-4): W4[i] = rest[18]; i=10..17",
              "Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below.");
    ambiguous(4, "sec 6.1 (5-6): W4[i] = rest[29]; i=26,27,28",
              "Section 6.1 p.8 free-bit heuristic depends on inconsistent printed rest; literal and alternative probes below.");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[4].a; r[n]=~samples[n].trace.after_step[4].c;
    }
    msb(5, "a4[i] = NOT c4[i]", l, r, "Table 2 MAJ");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[4].e; r[n]=UINT32_C(0x80000000);
    }
    msb(5, "e4[i] = 1", l, r, "Table 2 IF");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[3].e; r[n]=samples[n].trace.after_step[3].f;
    }
    bits(5, "e3[i] = f3[i]", P, 3, l, r, 0, "Table 2 IF; printed step-3 indices retained");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.w[5]; r[n]=Sigma1(samples[n].trace.after_step[4].e);
    }
    bits(5, "NOT W5[i] = Sigma1(e4)[i]", V, 9, l, r, 1, "Table 2 a");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[5].a; r[n]=samples[n].trace.after_step[5].b;
    }
    msb(6, "a5[i] = b5[i]", l, r, "Table 2 MAJ");
    ambiguous(6, "e5[31] = 1; followed by i=9,18,29",
              "Conflicting bit indices; literal MSB and alternative P probes below.");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[4].e;
        r[n]=((1U-bit(samples[n].trace.after_step[5].e,31))
              & bit(samples[n].trace.after_step[3].e,31)) << 31;
    }
    msb(6, "e4[31] = (NOT e5[31]) AND e3[31]", l, r,
        "Literal printed product; actual e3/e4/e5 words below");
    ambiguous(6, "NOT W5[i] = (Sigma1(e5)+f5)[i]; i=6,9,18,20,25,29",
              "W5 is printed in step 6; literal W5 and alternative W6 probes below.");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[6].e; r[n]=UINT32_MAX;
    }
    bits(7, "e6[i] = 1", P_MSB, 4, l, r, 0, "Table 2 IF");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[6].e;
        r[n]=((1U-bit(samples[n].trace.after_step[7].e,31))
              & bit(samples[n].trace.after_step[5].e,31)) << 31;
    }
    msb(8, "e6[31] = (NOT e7[31]) AND e5[31]", l, r,
        "Literal printed product; actual e5/e6/e7 words below");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.w[8];
        const sha256_state s=samples[n].trace.after_step[7];
        r[n]=Sigma1(s.e)+s.h;
    }
    bits(8, "NOT W8[i] = (Sigma1(e7)+h7)[i]", U, 6, l, r, 1,
         "Addition is modulo 2^32, then bit extraction");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[8].e; r[n]=UINT32_C(0x80000000);
    }
    msb(9, "e8[i] = 1", l, r, "Table 2 IF");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n)
        l[n]=samples[n].trace.after_step[9].e;
    msb(10, "e9[i] = 1", l, r, "Table 2 IF");
    if (markdown) puts("\nSteps 0-3 and 11-17 have no additional conditions in Table 2. "
                       "Their SHA-256 rounds are still executed.");
}

static void sec61_w4_probe(const uint32_t ref_words[SAMPLE_COUNT],
                           const char *prefix, const char *ref_name,
                           const char *note)
{
    static const struct {
        const char *items;
        unsigned ref_bit;
        const unsigned *indices;
        size_t length;
    } groups[] = {
        {"1-2", 9,  S61_9,  sizeof S61_9 / sizeof S61_9[0]},
        {"3-4", 18, S61_18, sizeof S61_18 / sizeof S61_18[0]},
        {"5-6", 29, S61_29, sizeof S61_29 / sizeof S61_29[0]}
    };
    uint32_t l[SAMPLE_COUNT], r[SAMPLE_COUNT];
    for (unsigned n = 0; n < SAMPLE_COUNT; ++n) l[n] = samples[n].trace.w[4];
    for (size_t g = 0; g < sizeof groups / sizeof groups[0]; ++g) {
        char label[128];
        snprintf(label, sizeof label, "%s sec 6.1 (%s): W4[i] = %s[%u]",
                 prefix, groups[g].items, ref_name, groups[g].ref_bit);
        for (unsigned n = 0; n < SAMPLE_COUNT; ++n)
            r[n] = bit(ref_words[n], groups[g].ref_bit) ? UINT32_MAX : UINT32_C(0);
        bits(4, label, groups[g].indices, groups[g].length, l, r, 0, note);
    }
}

static void interpretation_probes(void)
{
    uint32_t l[SAMPLE_COUNT], r[SAMPLE_COUNT], ref[SAMPLE_COUNT];
    begin(LITERAL);
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[5].e; r[n]=UINT32_MAX;
    }
    msb(6, "LITERAL: e5[31] = 1", l, r, "Does not resolve the trailing i list");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.w[5];
        const sha256_state s=samples[n].trace.after_step[5];
        r[n]=Sigma1(s.e)+s.f;
    }
    bits(6, "LITERAL: NOT W5[i] = (Sigma1(e5)+f5)[i]", U, 6, l, r, 1,
         "Printed W5 retained, not silently corrected");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) {
        ref[n]=samples[n & ~1U].rest_printed;
        l[n]=ref[n]+samples[n].trace.w[4];
        r[n]=samples[n].trace.after_step[4].e;
    }
    words(4,"LITERAL p.8: shared unprimed rest+W4(or W4') = e4(or e4')",l,r,
          "The printed identities share M1's rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4 for both messages");
    sec61_w4_probe(ref, "LITERAL", "shared_rest_printed",
                   "Uses shared M1 printed rest=Sigma1(e3)+Ch(e3,f3,g3)+h4+K4; W4/W4' checked per message");

    begin(ALTERNATIVE);
    for (unsigned n=0;n<SAMPLE_COUNT;++n) {
        ref[n]=samples[n].rest_printed;
        l[n]=ref[n]+samples[n].trace.w[4];
        r[n]=samples[n].trace.after_step[4].e;
    }
    words(4,"ALTERNATIVE p.8: each message's own rest expression+W4 = e4",l,r,
          "Per-message substitution; differs from the printed shared-unprimed-rest identities; no d3 term restored");
    sec61_w4_probe(ref, "ALTERNATIVE", "per_msg_rest_printed",
                   "Per-message printed rest substitution; no d3 term restored");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) ref[n]=samples[n].r4;
    sec61_w4_probe(ref, "ALTERNATIVE", "R4",
                   "Uses explicitly defined R4 (full non-W4 sum); investigative substitution, not an adopted repair of printed rest");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[5].e; r[n]=UINT32_MAX;
    }
    bits(6, "ALTERNATIVE: e5[i] = 1", P, 3, l, r, 0,
         "Use the printed i list in place of superscript 31; not author-confirmed");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.w[6];
        const sha256_state s=samples[n].trace.after_step[5];
        r[n]=Sigma1(s.e)+s.f;
    }
    bits(6, "ALTERNATIVE: NOT W6[i] = (Sigma1(e5)+f5)[i]", U, 6, l, r, 1,
         "Change only W5 to W6; not an adopted correction");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[4].e;
        r[n]=samples[n].trace.after_step[5].e ^ samples[n].trace.after_step[3].e;
    }
    msb(6, "DERIVED ALTERNATIVE: e4[i] = e5[i] XOR e3[i]", l, r,
        "Under Table 1 MSB toggles of Ch first/third inputs: zero output difference iff y=x XOR z");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        l[n]=samples[n].trace.after_step[6].e;
        r[n]=samples[n].trace.after_step[7].e ^ samples[n].trace.after_step[5].e;
    }
    msb(8, "DERIVED ALTERNATIVE: e6[i] = e7[i] XOR e5[i]", l, r,
        "Path-conditioned derivation only, not a replacement for the printed product");
}

static void carry_probe(const unsigned *indices, size_t length, const char *note)
{
    for (size_t j=0; j<length; ++j) {
        const unsigned i=indices[j];
        if (markdown) printf("| 4 | PROBE: carry_in(R4+W4,%u) = R4[%u]",i,i);
        for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
            const unsigned cin=carry_in(samples[n].r4,samples[n].trace.w[4],i);
            const unsigned cout=carry_in(samples[n].r4,samples[n].trace.w[4],i+1);
            const unsigned rbit=bit(samples[n].r4,i);
            const enum status status=cin==rbit ? SATISFIED : VIOLATED;
            ++counts[category][status];
            if (markdown) printf(" | %s (cin=%u,Rbit=%u,cout=%u)",
                                 status_names[status],cin,rbit,cout);
        }
        if (markdown) printf(" | %s |\n",note);
    }
}

static void observations(void)
{
    uint32_t l[SAMPLE_COUNT], r[SAMPLE_COUNT];
    begin(OBSERVATION);
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        const unsigned partner=n ^ 1U;
        l[n]=samples[n].trace.after_step[4].e ^ samples[partner].trace.after_step[4].e;
        r[n]=samples[n].trace.w[4] ^ samples[partner].trace.w[4];
    }
    bits(4, "OBSERVED: Delta e4[i] = Delta W4[i]", P, 3, l, r, 0,
         "Pair-level observation repeated in each pair's two columns; not a carry interpretation");
    if (markdown) printf("| 4 | OBSERVED: full Delta e4 = 0x20040200");
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        const enum status status=l[n]==UINT32_C(0x20040200) ? SATISFIED : VIOLATED;
        ++counts[category][status];
        if (markdown) printf(" | %s (Delta=%08" PRIx32 ")",status_names[status],l[n]);
    }
    if (markdown) puts(" | Table 1 mask, not a formalization of Table 2 prose |");
    carry_probe(P,3,"P positions from surrounding explanation; R4 is explicitly defined below, not original rest");
    carry_probe(Q,3,"Q positions printed in one p.8 sentence; separate probe, not a correction");
    for (unsigned step=6; step<=8; step+=2) {
        for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
            const unsigned partner=n ^ 1U;
            const sha256_state a=samples[n].trace.after_step[step-1];
            const sha256_state b=samples[partner].trace.after_step[step-1];
            l[n]=Ch(a.e,a.f,a.g)^Ch(b.e,b.f,b.g); r[n]=0;
        }
        msb(step,"OBSERVED: Ch input-pair output XOR at MSB = 0",l,r,
            "Pair-level actual Ch observation, not the printed product relation");
    }
    for (unsigned n=0; n<SAMPLE_COUNT; ++n) {
        const unsigned e3=bit(samples[n].trace.after_step[3].e,31);
        const unsigned e4=bit(samples[n].trace.after_step[4].e,31);
        const unsigned e5=bit(samples[n].trace.after_step[5].e,31);
        l[n]=(e4==1 && e5==1 && e4==((1U-e5)&e3)) ? UINT32_C(0x80000000) : 0;
        r[n]=UINT32_C(0x80000000);
    }
    msb(6,"LITERAL CONJUNCTION: e4[31]=1 AND e5[31]=1 AND printed step-6 product",l,r,
        "False is investigation data, not a regression failure; e5[31] source remains ambiguous");
}

static void intermediates(void)
{
    if (!markdown) return;
    puts("\n## Intermediate values and scope\n");
    puts("All words below are eight-digit hexadecimal, computed from the real trace. "
         "Step i denotes state after step i; NOT is bit negation; + is addition modulo 2^32.");
    puts("\n| Quantity | Table 3 M1 | Table 3 M2 | Table 4 M1 | Table 4 M2 |");
    puts("|---|---|---|---|---|");
    for (unsigned i=3; i<=7; ++i) {
        printf("| e%u",i);
        for (unsigned n=0;n<SAMPLE_COUNT;++n) printf(" | `%08" PRIx32 "`",samples[n].trace.after_step[i].e);
        puts(" |");
    }
    for (unsigned i=4;i<=8;++i) {
        if (i==7) continue;
        printf("| W%u",i);
        for (unsigned n=0;n<SAMPLE_COUNT;++n) printf(" | `%08" PRIx32 "`",samples[n].trace.w[i]);
        puts(" |");
    }
    printf("| Sigma1(e5)+f5");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) {
        const sha256_state s=samples[n].trace.after_step[5];
        printf(" | `%08" PRIx32 "`",(uint32_t)(Sigma1(s.e)+s.f));
    }
    puts(" |");
    printf("| Sigma1(e7)+h7");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) {
        const sha256_state s=samples[n].trace.after_step[7];
        printf(" | `%08" PRIx32 "`",(uint32_t)(Sigma1(s.e)+s.h));
    }
    puts(" |");
    printf("| R4 (full non-W4 sum)");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) printf(" | `%08" PRIx32 "`",samples[n].r4);
    puts(" |");
    printf("| Printed rest expression evaluated per message (alternative substitution)");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) printf(" | `%08" PRIx32 "`",samples[n].rest_printed);
    puts(" |");
    printf("| Shared unprimed rest in literal p.8 identities");
    for (unsigned n=0;n<SAMPLE_COUNT;++n) printf(" | `%08" PRIx32 "`",samples[n & ~1U].rest_printed);
    puts(" |");
    for (unsigned step=6;step<=8;step+=2) {
        printf("| Ch(e,f,g) output used in step %u",step);
        for (unsigned n=0;n<SAMPLE_COUNT;++n) {
            const sha256_state s=samples[n].trace.after_step[step-1];
            printf(" | `%08" PRIx32 "`",Ch(s.e,s.f,s.g));
        }
        puts(" |");
    }
    puts("\nR4 := d3 + Sigma1(e3) + Ch(e3,f3,g3) + h3 + K4, with K4=0x3956c25b. "
         "The program checks e4=R4+W4 for each message. Carry probes use only this explicit grouping. "
         "The printed p.8 rest omits d3, uses h4, and is reused between messages despite differing Sigma1(e3); "
         "the literal identity probe uses the shared M1/unprimed value. The per-message substitution is a separate alternative. "
         "We do not identify either expression with R4 or adopt a repair.");
    puts("\nSATISFIED/VIOLATED cells show actual (lhs=rhs) bits. AMBIGUOUS is a source classification, "
         "not an unknown execution result. Ambiguous originals stay ambiguous even when a literal probe can run. "
         "A pair-level result is intentionally repeated in M1/M2 columns. "
         "The program evaluates every value condition separately for each message without deciding which copy a future C group should constrain.");
    unsigned solutions=0;
    for (unsigned e3=0;e3<2;++e3) for (unsigned e4=0;e4<2;++e4) for (unsigned e5=0;e5<2;++e5)
        if (e4==1 && e5==1 && e4==((1U-e5)&e3)) ++solutions;
    printf("\nExhaustive three-bit check of the literal conjunction: %u of 8 assignments satisfy it. "
           "This does not determine the author's intended correction.\n",solutions);
}

static void summary(void)
{
    if (markdown) puts("\n## Counts\n\nCounts are per-message evaluations, including each expanded bit; categories must not be merged into a conformity score.\n");
    for (unsigned c=0;c<CATEGORY_COUNT;++c)
        printf("%s%s: SATISFIED=%u, VIOLATED=%u, AMBIGUOUS=%u%s\n",
               markdown ? "- " : "",category_names[c],counts[c][SATISFIED],
               counts[c][VIOLATED],counts[c][AMBIGUOUS],markdown ? "." : "");
    puts(markdown ? "\nBoth distinct standard-IV 18-step working/output collision prerequisites passed. "
                    "Auxiliary violations and ambiguities do not invalidate those collisions."
                  : "Both known collisions verified; condition violations/ambiguities are diagnostic, not regression failures. Use --report for per-bit Markdown.");
}

int main(int argc, char **argv)
{
    if (argc==2 && strcmp(argv[1],"--report")==0) markdown=1;
    else if (argc!=1) {
        fprintf(stderr,"Usage: %s [--report]\n",argv[0]);
        return EXIT_FAILURE;
    }
    if (!prepare()) return EXIT_FAILURE;
    if (markdown) {
        puts("# Table 2 and section 6.1 auxiliary-condition diagnostic output\n");
        puts("Source: Sanadhya & Sarkar (2008), docs/references/2008-142.pdf, "
             "Table 2 (p.7) and section 6.1 (pp.7-8); vectors from Tables 3/4 (p.9). "
             "No condition has been silently corrected. No final Group C definition or CNF encoding is selected.");
        puts("\nReproduce: `make build/test_auxiliary_conditions` then "
             "`build/test_auxiliary_conditions --report`. Default invocation prints only counts for make test.");
    }
    original_conditions();
    interpretation_probes();
    observations();
    intermediates();
    summary();
    if (fflush(stdout)==EOF || ferror(stdout)) {
        fputs("Auxiliary report output failed\n",stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
