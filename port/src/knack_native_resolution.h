/* SPDX-License-Identifier: GPL-2.0-or-later
 * Native Knack II framebuffer presets, CUSA08014 01.00/01.01 and CUSA07670 01.01.
 * Keep base-console ABI/memory layout. Raise the existing dimension bounds to
 * the selected preset; never modify the dump or bypass an unknown signature. */
#ifndef KNACK_NATIVE_RESOLUTION_H
#define KNACK_NATIVE_RESOLUTION_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef struct KnackNativeSites {
    uint64_t width_limit, height_limit, preset_load, preset;
    unsigned char load_signature[8];
    uint64_t pool_load, pool_defaults;
    unsigned char pool_signature[8];
} KnackNativeSites;
static const KnackNativeSites knack_native_us = {
    0x14e467, 0x14e472, 0x158f75, 0xc92130,
    {0xc5,0xf8,0x10,0x05,0xb3,0x91,0xb3,0x00},
    0x14e348,0xc91f30,{0xc5,0xf8,0x10,0x05,0xe0,0x3b,0xb4,0x00}};
static const KnackNativeSites knack_native_eu = {
    0x14e417, 0x14e422, 0x158e55, 0xc91bf0,
    {0xc5,0xf8,0x10,0x05,0x93,0x8d,0xb3,0x00},
    0x14e2f8,0xc919f0,{0xc5,0xf8,0x10,0x05,0xf0,0x36,0xb4,0x00}};
static inline const KnackNativeSites* knack_native_profile(const char* serial, const char* version) {
    if (!serial || !version) return NULL;
    /* USA 01.00 has the same allowlisted executable bytes as USA 01.01. */
    if (!strcmp(serial,"CUSA08014") && (!strcmp(version,"01.00") || !strcmp(version,"01.01")))
        return &knack_native_us;
    if (!strcmp(serial,"CUSA07670") && !strcmp(version,"01.01")) return &knack_native_eu;
    return NULL;
}
static inline int knack_native_size(uint32_t width, uint32_t height) {
    return (width==2560 && height==1440) || (width==3840 && height==2160);
}
/* Keep the graphics pool below 4 GiB, including the game's 59 MiB adjustment.
 * The direct-memory backing grows by the same amount; other pools are unchanged. */
static inline uint32_t knack_native_extra_mb(uint32_t width, uint32_t height) {
    if (width==2560 && height==1440) return 768;
    if (width==3840 && height==2160) return 1536;
    return 0;
}
static inline uint32_t knack_native_direct_mb(uint32_t width, uint32_t height) {
    return 5056+knack_native_extra_mb(width,height);
}
static inline int knack_native_range(uint64_t at, uint64_t count, uint64_t size) {
    return at<=size && count<=size-at;
}
static inline int knack_native_matches(const unsigned char* image, uint64_t size,
                                       const KnackNativeSites* sites) {
    static const unsigned char width[] = {0x3d,0x80,0x07,0x00,0x00,0x7f,0x0b};
    static const unsigned char height[] = {0x3d,0x39,0x04,0x00,0x00,0x7c,0x1d};
    static const uint32_t preset[] = {3840,2160,3840,2160};
    static const uint64_t pools[] = {UINT64_C(0x13400000),UINT64_C(0x87600000)};
    return image && sites &&
        knack_native_range(sites->width_limit,sizeof(width),size) &&
        knack_native_range(sites->height_limit,sizeof(height),size) &&
        knack_native_range(sites->preset_load,sizeof(sites->load_signature),size) &&
        knack_native_range(sites->preset,sizeof(preset),size) &&
        knack_native_range(sites->pool_load,8,size) &&
        knack_native_range(sites->pool_defaults,sizeof(pools),size) &&
        !memcmp(image+sites->width_limit,width,sizeof(width)) &&
        !memcmp(image+sites->height_limit,height,sizeof(height)) &&
        !memcmp(image+sites->preset_load,sites->load_signature,sizeof(sites->load_signature)) &&
        !memcmp(image+sites->preset,preset,sizeof(preset)) &&
        !memcmp(image+sites->pool_load,sites->pool_signature,8) &&
        !memcmp(image+sites->pool_defaults,pools,sizeof(pools));
}
/* Code profile of a dump with unknown hashes, from its signatures; NULL when it is neither. */
static inline const char* knack_native_detect(const unsigned char* image, uint64_t size) {
    if (knack_native_matches(image,size,&knack_native_us)) return "CUSA08014";
    if (knack_native_matches(image,size,&knack_native_eu)) return "CUSA07670";
    return NULL;
}
/* The same sites in a build with other addresses: the dimension check by its bytes, the preset and
 * the pools by the 16-byte loads (vmovups xmm0,[rip+disp32]) that read them. 0 unless each is
 * found and unambiguous. */
static inline int knack_native_find(const unsigned char* image, uint64_t size, KnackNativeSites* out) {
    static const unsigned char width[] = {0x3d,0x80,0x07,0x00,0x00,0x7f,0x0b};
    static const unsigned char height[] = {0x3d,0x39,0x04,0x00,0x00,0x7c,0x1d};
    static const unsigned char load[] = {0xc5,0xf8,0x10,0x05};
    static const uint32_t preset[] = {3840,2160,3840,2160};
    static const uint64_t pools[] = {UINT64_C(0x13400000),UINT64_C(0x87600000)};
    KnackNativeSites found;
    memset(&found,0,sizeof(found));
    if (!image || !out || size<32) return 0;
    for (uint64_t at=0;at<=size-18;++at) {
        if (image[at]==0x3d && !memcmp(image+at,width,sizeof(width)) &&
            !memcmp(image+at+11,height,sizeof(height))) {
            if (found.width_limit) return 0;
            found.width_limit=at; found.height_limit=at+11;
        } else if (image[at]==0xc5 && !memcmp(image+at,load,sizeof(load))) {
            int32_t displacement; memcpy(&displacement,image+at+4,4);
            const int64_t data=(int64_t)at+8+displacement;
            if (data<0 || !knack_native_range((uint64_t)data,16,size)) continue;
            if (!memcmp(image+data,preset,sizeof(preset))) {
                if (found.preset && found.preset!=(uint64_t)data) return 0;
                found.preset=(uint64_t)data; found.preset_load=at;
                memcpy(found.load_signature,image+at,8);
            } else if (!memcmp(image+data,pools,sizeof(pools))) {
                if (found.pool_defaults && found.pool_defaults!=(uint64_t)data) return 0;
                found.pool_defaults=(uint64_t)data; found.pool_load=at;
                memcpy(found.pool_signature,image+at,8);
            }
        }
    }
    if (!found.width_limit || !found.preset || !found.pool_defaults) return 0;
    *out=found;
    return 1;
}
static inline int knack_native_apply(unsigned char* image, uint64_t size,
                                     const KnackNativeSites* sites, uint32_t width, uint32_t height) {
    if (!knack_native_size(width,height) || !knack_native_matches(image,size,sites)) return 0;
    /* Preserve both conditional branches and the native 1080p fallback. Validate
     * all sites before writing; the height comparison uses an exclusive bound. */
    const uint32_t height_bound=height+1, preset[]={width,height,width,height};
    const uint64_t gpu_pool=UINT64_C(0x87600000)+(uint64_t)knack_native_extra_mb(width,height)*1024*1024;
    memcpy(image+sites->width_limit+1,&width,sizeof(width));
    memcpy(image+sites->height_limit+1,&height_bound,sizeof(height_bound));
    memcpy(image+sites->preset,preset,sizeof(preset));
    memcpy(image+sites->pool_defaults+8,&gpu_pool,sizeof(gpu_pool));
    return 1;
}
#endif
