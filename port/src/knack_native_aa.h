/* SPDX-License-Identifier: GPL-2.0-or-later
 * Native jitter producer, USA 01.00/01.01 and Europe 01.01 images only.
 * Validate the complete context before modifying four bytes in the private image. */
#ifndef KNACK_NATIVE_AA_H
#define KNACK_NATIVE_AA_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef struct KnackAaSite {
    uint64_t instruction;
    unsigned char context[80];
} KnackAaSite;
static const KnackAaSite knack_aa_us = {0x1db9ac, {
    0x00,0x8d,0x40,0x01,0xc5,0xfa,0x7e,0xc0,0xc5,0xf8,0x58,0x05,0xe4,0x99,0xab,0x00,
    0xc5,0xf0,0x59,0xd8,0xc5,0xe2,0x58,0xc3,0xc4,0xc1,0x7a,0x2a,0x8e,0x0c,0x02,0x00,
    0x00,0xc5,0xfa,0x5e,0xc1,0xc5,0xfa,0x16,0xcb,0xc5,0xf2,0x58,0xc9,0xc4,0xc1,0x7a,
    0x2a,0x96,0x10,0x02,0x00,0x00,0x41,0x89,0x47,0x5c,0x49,0x8b,0x46,0x38,0x0f,0xae,
    0xf0,0x8b,0x80,0x60,0x01,0x00,0x00,0xc5,0xf8,0x29,0x5c,0x24,0x20,0xc5,0xf2,0x5e}};
static const KnackAaSite knack_aa_eu = {0x1dadac, {
    0x00,0x8d,0x40,0x01,0xc5,0xfa,0x7e,0xc0,0xc5,0xf8,0x58,0x05,0x84,0xa0,0xab,0x00,
    0xc5,0xf0,0x59,0xd8,0xc5,0xe2,0x58,0xc3,0xc4,0xc1,0x7a,0x2a,0x8e,0x0c,0x02,0x00,
    0x00,0xc5,0xfa,0x5e,0xc1,0xc5,0xfa,0x16,0xcb,0xc5,0xf2,0x58,0xc9,0xc4,0xc1,0x7a,
    0x2a,0x96,0x10,0x02,0x00,0x00,0x41,0x89,0x47,0x5c,0x49,0x8b,0x46,0x38,0x0f,0xae,
    0xf0,0x8b,0x80,0x60,0x01,0x00,0x00,0xc5,0xf8,0x29,0x5c,0x24,0x20,0xc5,0xf2,0x5e}};
static inline const KnackAaSite* knack_aa_profile(const char* serial, const char* version) {
    if (!serial || !version) return NULL;
    /* USA 01.00 has the same allowlisted executable bytes as USA 01.01. */
    if (!strcmp(serial,"CUSA08014") && (!strcmp(version,"01.00") || !strcmp(version,"01.01")))
        return &knack_aa_us;
    if (!strcmp(serial,"CUSA07670") && !strcmp(version,"01.01")) return &knack_aa_eu;
    return NULL;
}
static inline int knack_aa_matches(const unsigned char* image, uint64_t size,
                                   const KnackAaSite* site) {
    if (!image || !site || site->instruction<16) return 0;
    const uint64_t start=site->instruction-16;
    return start<=size && sizeof(site->context)<=size-start &&
        !memcmp(image+start,site->context,sizeof(site->context));
}
/* The same code at another address: the whole context except the disp32 of its table load
 * (context bytes 12-15). 0 unless it appears exactly once. */
static inline int knack_aa_find(const unsigned char* image, uint64_t size, KnackAaSite* out) {
    const unsigned char* want=knack_aa_us.context;
    const uint64_t length=sizeof(knack_aa_us.context);
    uint64_t found=UINT64_MAX;
    if (!image || !out || size<length) return 0;
    for (uint64_t at=0;at<=size-length;++at) {
        if (memcmp(image+at,want,12) || memcmp(image+at+16,want+16,length-16)) continue;
        if (found!=UINT64_MAX) return 0;
        found=at;
    }
    if (found==UINT64_MAX) return 0;
    out->instruction=found+16;
    memcpy(out->context,image+found,length);
    return 1;
}
static inline int knack_aa_apply(unsigned char* image, uint64_t size, const KnackAaSite* site) {
    /* vxorps xmm3,xmm3,xmm3 replaces vmulps xmm3,xmm1,xmm0; length and ABI unchanged.
     * The counter and all downstream projection/history consumers retain their native flow. */
    static const unsigned char zero_jitter[4]={0xc5,0xe0,0x57,0xdb};
    if (!knack_aa_matches(image,size,site)) return 0;
    memcpy(image+site->instruction,zero_jitter,sizeof(zero_jitter));
    return 1;
}
#endif
