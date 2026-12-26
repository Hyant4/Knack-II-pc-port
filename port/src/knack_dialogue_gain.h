/* SPDX-License-Identifier: GPL-2.0-or-later
 * Configuration category 2 is Voice (0=SE, 1=BGM), in every edition.
 * Scale the two native category evaluations, not codecs, speaker channels or
 * NGS2 clocks. The group setter's cap is raised only for category-2 calls from
 * these exact evaluators; every other caller retains its original 1.0 cap.
 * Stubs preserve GPRs, RFLAGS and the original scalar AVX load semantics. */
#ifndef KNACK_DIALOGUE_GAIN_H
#define KNACK_DIALOGUE_GAIN_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <limits.h>

#define KNACK_DIALOGUE_GAIN 1.50f
#define KNACK_DIALOGUE_SITES 3u
#define KNACK_DIALOGUE_STUB_STRIDE 128u

static const uint8_t dialogue_lengths[KNACK_DIALOGUE_SITES]={7,6,8};
/* The two evaluators, from the category load to the end of their second setter call. The
 * displacements that differ between builds are masked in dialogue_evaluator_at. */
static const unsigned char dialogue_evaluators[2][79]={{
    0xc4,0xc1,0x7a,0x10,0x54,0x8f,0x68,0xeb,0x08,0xc5,0xfa,0x10,0x15,0x90,0x22,0x72,
    0x00,0xc5,0xf2,0x59,0xca,0xc5,0xfa,0x59,0xc1,0x48,0x8d,0x75,0xd0,0xc5,0xfa,0x11,
    0x45,0xcc,0x0f,0xbe,0x7c,0x18,0x16,0xe8,0xa5,0x86,0x56,0x00,0xc5,0xfa,0x10,0x45,
    0xd4,0xc5,0xfa,0x10,0x4d,0xcc,0xc5,0xf8,0x2e,0xc1,0xc5,0xf8,0x28,0xc1,0x75,0x02,
    0x7b,0x0d,0x49,0x8b,0x07,0x0f,0xbe,0x7c,0x18,0x16,0xe8,0x02,0x84,0x56,0x00},{
    0xc5,0xfa,0x10,0x54,0x8b,0x68,0xc5,0xf2,0x59,0xca,0xc5,0xfa,0x59,0xc1,0x48,0x8d,
    0x75,0xc0,0xc5,0xfa,0x11,0x45,0xb0,0x42,0x0f,0xbe,0x7c,0x20,0x16,0xe8,0xef,0x7e,
    0x56,0x00,0xc5,0xfa,0x10,0x45,0xc4,0xc5,0xfa,0x10,0x4d,0xb0,0xc5,0xd0,0x57,0xed,
    0xc5,0xf8,0x2e,0xc1,0xc5,0xf8,0x28,0xc1,0x75,0x02,0x7b,0x12,0x48,0x8b,0x03,0x42,
    0x0f,0xbe,0x7c,0x20,0x16,0xe8,0x47,0x7c,0x56,0x00}};
static const uint8_t dialogue_evaluator_lengths[2]={79,74};

typedef struct DialogueSites {
    uint64_t site[KNACK_DIALOGUE_SITES]; /* two category loads, then the setter's cap load */
    uint64_t returns[2];                 /* where the two setter calls return */
} DialogueSites;

static inline int64_t dialogue_target(const unsigned char *bytes,uint64_t displacement_at) {
    int32_t relative; memcpy(&relative,bytes+displacement_at,4);
    return (int64_t)displacement_at+4+relative;
}
static inline int dialogue_evaluator_at(const unsigned char *bytes,unsigned which) {
    static const uint8_t masked[2][3]={{13,40,75},{30,30,70}};
    const unsigned char *want=dialogue_evaluators[which];
    unsigned at=0;
    for (unsigned i=0;i<3;++i) {
        if (masked[which][i]>at && memcmp(bytes+at,want+at,masked[which][i]-at)) return 0;
        at=masked[which][i]+4u;
    }
    return !memcmp(bytes+at,want+at,dialogue_evaluator_lengths[which]-at);
}
/* Find the voice code wherever a build has it. 0 unless each evaluator appears exactly once and
 * both call the same setter, with the frame the clamp stub reads and a 1.0 cap. */
static inline int dialogue_find(const unsigned char *bytes,uint64_t length,DialogueSites *out) {
    static const unsigned char prologue[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,
                                         0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x28};
    static const unsigned char cap[]={0xc5,0xfa,0x10,0x0d};
    static const unsigned char after_cap[]={0x44,0x89,0xf0,0x44,0x89,0xf1,0x48,0x8d,0x04,0x80,
                                          0xc5,0xf2,0x5d,0xd0};
    const uint64_t cap_offset=0x16e;
    unsigned count[2]={0,0};
    if (!bytes || !out || length<sizeof(dialogue_evaluators[0])) return 0;
    for (uint64_t at=0;at<=length-sizeof(dialogue_evaluators[0]);++at)
        for (unsigned i=0;i<2;++i)
            if (bytes[at]==dialogue_evaluators[i][0] && dialogue_evaluator_at(bytes+at,i)) {
                out->site[i]=at; ++count[i];
            }
    if (count[0]!=1 || count[1]!=1) return 0;
    for (unsigned i=0;i<2;++i) out->returns[i]=out->site[i]+dialogue_evaluator_lengths[i];
    const int64_t setter=dialogue_target(bytes,out->returns[0]-4);
    if (setter<0 || setter!=dialogue_target(bytes,out->returns[1]-4) || (uint64_t)setter>length ||
        length-(uint64_t)setter<cap_offset+8+sizeof(after_cap) ||
        memcmp(bytes+setter,prologue,sizeof(prologue))) return 0;
    out->site[2]=(uint64_t)setter+cap_offset;
    if (memcmp(bytes+out->site[2],cap,sizeof(cap)) ||
        memcmp(bytes+out->site[2]+8,after_cap,sizeof(after_cap))) return 0;
    const int64_t value=dialogue_target(bytes,out->site[2]+4);
    float one;
    if (value<0 || (uint64_t)value>length-4) return 0;
    memcpy(&one,bytes+value,4);
    return one==1.0f;
}
static inline int dialogue_jump_bytes(uintptr_t site,uintptr_t target,unsigned length,
                                      unsigned char out[8]) {
    if (!out || length<5 || length>8 || site>UINTPTR_MAX-5u) return 0;
    uintptr_t next=site+5u;
    int64_t delta;
    if (target>=next) {
        if (target-next>INT32_MAX) return 0;
        delta=(int64_t)(target-next);
    } else {
        if (next-target>(uint64_t)INT32_MAX+1u) return 0;
        delta=-(int64_t)(next-target);
    }
    int32_t relative=(int32_t)delta;
    memset(out,0x90,length); out[0]=0xe9; memcpy(out+1,&relative,4); return 1;
}
static inline size_t dialogue_load_stub(unsigned char *out,size_t capacity,unsigned site,
                                         uintptr_t return_address) {
    if (!out || site>1 || capacity<(size_t)dialogue_lengths[site]+33u) return 0;
    size_t n=dialogue_lengths[site];
    static const unsigned char suffix[]={
        0x9c,                         /* pushfq */
        0x83,0xf9,0x02,               /* cmp ecx,2 */
        0x75,0x08,                    /* jne restore */
        0xc5,0xea,0x59,0x15,0x0f,0,0,0, /* vmulss xmm2,xmm2,[rip+15] */
        0x9d,                         /* popfq */
        0xff,0x25,0,0,0,0             /* jmp [rip] */
    };
    memcpy(out,dialogue_evaluators[site],n); memcpy(out+n,suffix,sizeof(suffix));
    memcpy(out+n+21,&return_address,8);
    float gain=KNACK_DIALOGUE_GAIN; memcpy(out+n+29,&gain,4); return n+33u;
}
static inline size_t dialogue_clamp_stub(unsigned char *out,size_t capacity,
                                          uintptr_t return_address,
                                          uintptr_t evaluator_return,uintptr_t update_return) {
    if (!out || capacity<110) return 0;
    static const unsigned char code[]={
        0xc5,0xfa,0x10,0x0d,0x5e,0,0,0, /* vmovss xmm1,[rip+94] (1.0) */
        0x9c,0x50,0x52,               /* pushfq; push rax; push rdx */
        0x48,0x8b,0x45,0x08,          /* mov rax,[rbp+8] */
        0x48,0x3b,0x05,0x40,0,0,0,    /* cmp rax,[rip+64] (evaluator return) */
        0x74,0x13,                    /* je evaluator */
        0x48,0x3b,0x05,0x3f,0,0,0,    /* cmp rax,[rip+63] (update return) */
        0x75,0x24,                    /* jne restore */
        0x48,0x8b,0x45,0xd8,          /* update: mov rax,[rbp-40] (root RBX) */
        0x48,0x8b,0x55,0xe0,          /* mov rdx,[rbp-32] (offset R12) */
        0xeb,0x08,
        0x48,0x8b,0x45,0xf8,          /* evaluator: mov rax,[rbp-8] (root R15) */
        0x48,0x8b,0x55,0xd8,          /* mov rdx,[rbp-40] (offset RBX) */
        0x48,0x8b,0x00,               /* mov rax,[rax] (group entries) */
        0x80,0x7c,0x10,0x10,0x02,     /* cmp byte ptr [rax+rdx+16],2 */
        0x75,0x08,
        0xc5,0xfa,0x10,0x0d,0x25,0,0,0, /* vmovss xmm1,[rip+37] (1.5) */
        0x5a,0x58,0x9d,               /* restore rdx,rax,RFLAGS */
        0xff,0x25,0,0,0,0             /* jmp [rip] */
    };
    _Static_assert(sizeof(code)==78,"dialogue clamp code layout");
    memcpy(out,code,sizeof(code));
    memcpy(out+78,&return_address,8); memcpy(out+86,&evaluator_return,8);
    memcpy(out+94,&update_return,8);
    float one=1.f,gain=KNACK_DIALOGUE_GAIN;
    memcpy(out+102,&one,4); memcpy(out+106,&gain,4); return 110;
}
#endif
