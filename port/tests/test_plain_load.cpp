// SPDX-License-Identifier: GPL-2.0-or-later
// The loads the page fault handler may finish by itself (Common::CompletePlainLoad).
#include <cassert>
#include <cstdio>
#include <type_traits>
#include "common/signal_context.h"
#ifdef _WIN32
#include <windows.h>
#else
#include <ucontext.h>
#endif

int main() {
#ifdef _WIN32
    CONTEXT context{};
    EXCEPTION_POINTERS pointers{nullptr, &context};
    void* ctx = &pointers;
    auto& rip = context.Rip;
    auto &rcx = context.Rcx, &r9 = context.R9;
#else
    ucontext_t context{};
    void* ctx = &context;
    auto* gregs = context.uc_mcontext.gregs;
    auto &rip = gregs[REG_RIP], &rcx = gregs[REG_RCX], &r9 = gregs[REG_R9];
#endif
    using Register = std::remove_reference_t<decltype(rip)>;
    const auto at = [&](const unsigned char* code) { rip = reinterpret_cast<Register>(code); };
    constexpr unsigned long long value = 0x1122334455667788ull;

    const unsigned char load64[16] = {0x48, 0x8b, 0x0a}; // mov rcx, [rdx]
    at(load64);
    assert(Common::PlainLoadSize(ctx) == 8 && Common::CompletePlainLoad(ctx, value));
    assert(static_cast<unsigned long long>(rcx) == value);
    assert(rip == reinterpret_cast<Register>(load64 + 3));

    const unsigned char load32[16] = {0x44, 0x8b, 0x4c, 0x24, 0x10}; // mov r9d, [rsp+10h]
    r9 = -1;
    at(load32);
    assert(Common::PlainLoadSize(ctx) == 4 && Common::CompletePlainLoad(ctx, value));
    assert(static_cast<unsigned long long>(r9) == 0x55667788ull);
    assert(rip == reinterpret_cast<Register>(load32 + 5));

    const unsigned char others[][16] = {
        {0x66, 0x8b, 0x0a},       // mov cx, [rdx]: keeps the rest of rcx
        {0x48, 0x03, 0x0a},       // add rcx, [rdx]
        {0x48, 0x89, 0x0a},       // mov [rdx], rcx
        {0x48, 0x8b, 0xca},       // mov rcx, rdx
        {0xc5, 0xfa, 0x10, 0x02}, // vmovss xmm0, [rdx]
    };
    for (const auto& code : others) {
        at(code);
        assert(!Common::PlainLoadSize(ctx) && !Common::CompletePlainLoad(ctx, value));
        assert(rip == reinterpret_cast<Register>(code));
    }
    std::puts("plain load: ok");
}
