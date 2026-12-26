// SPDX-FileCopyrightText: Copyright 2024 shadPS4 Emulator Project
// SPDX-License-Identifier: GPL-2.0-or-later

#include "common/arch.h"
#include "common/decoder.h"
#include "common/signal_context.h"

#ifdef _WIN32
#include <windows.h>
#elif defined(__FreeBSD__)
#include <machine/npx.h>
#include <sys/ucontext.h>
#else
#include <sys/ucontext.h>
#endif

namespace Common {

void* GetRip(void* ctx) {
#if defined(_WIN32)
    return (void*)((EXCEPTION_POINTERS*)ctx)->ContextRecord->Rip;
#elif defined(__APPLE__) && defined(ARCH_X86_64)
    return (void*)((ucontext_t*)ctx)->uc_mcontext->__ss.__rip;
#elif defined(__APPLE__) && defined(ARCH_ARM64)
    return (void*)((ucontext_t*)ctx)->uc_mcontext->__ss.__pc;
#elif defined(__FreeBSD__)
    return (void*)((ucontext_t*)ctx)->uc_mcontext.mc_rip;
#elif defined(ARCH_X86_64)
    return (void*)((ucontext_t*)ctx)->uc_mcontext.gregs[REG_RIP];
#else
#error "Unsupported architecture"
#endif
}

namespace {
bool DecodePlainLoad(void* ctx, unsigned& size, unsigned& reg, unsigned& length) {
    ZydisDecodedInstruction inst;
    ZydisDecodedOperand operands[ZYDIS_MAX_OPERAND_COUNT];
    if (!ZYAN_SUCCESS(Common::Decoder::Instance()->decodeInstruction(inst, operands, GetRip(ctx))) ||
        inst.mnemonic != ZYDIS_MNEMONIC_MOV || operands[0].type != ZYDIS_OPERAND_TYPE_REGISTER ||
        operands[1].type != ZYDIS_OPERAND_TYPE_MEMORY) {
        return false;
    }
    const auto reg_class = ZydisRegisterGetClass(operands[0].reg.value);
    if (reg_class != ZYDIS_REGCLASS_GPR32 && reg_class != ZYDIS_REGCLASS_GPR64) {
        return false; // narrower loads keep the rest of the register
    }
    size = operands[1].size / 8;
    reg = static_cast<unsigned>(ZydisRegisterGetId(operands[0].reg.value));
    length = inst.length;
    return true;
}
} // namespace

unsigned PlainLoadSize(void* ctx) {
    unsigned size, reg, length;
    return DecodePlainLoad(ctx, size, reg, length) ? size : 0;
}

bool CompletePlainLoad(void* ctx, unsigned long long value) {
    unsigned size, reg, length;
    if (!DecodePlainLoad(ctx, size, reg, length)) {
        return false;
    }
    if (size == 4) {
        value &= 0xffffffffull;
    }
#if defined(_WIN32)
    auto* context = static_cast<EXCEPTION_POINTERS*>(ctx)->ContextRecord;
    (&context->Rax)[reg] = value; // declared in encoding order, Rax to R15
    context->Rip += length;
    return true;
#elif defined(__linux__) && defined(ARCH_X86_64)
    static constexpr int Registers[16] = {REG_RAX, REG_RCX, REG_RDX, REG_RBX, REG_RSP, REG_RBP,
                                          REG_RSI, REG_RDI, REG_R8,  REG_R9,  REG_R10, REG_R11,
                                          REG_R12, REG_R13, REG_R14, REG_R15};
    auto* gregs = static_cast<ucontext_t*>(ctx)->uc_mcontext.gregs;
    gregs[Registers[reg]] = static_cast<greg_t>(value);
    gregs[REG_RIP] += length;
    return true;
#else
    return false;
#endif
}

bool IsWriteError(void* ctx) {
#if defined(_WIN32)
    return ((EXCEPTION_POINTERS*)ctx)->ExceptionRecord->ExceptionInformation[0] == 1;
#elif defined(__APPLE__) && defined(ARCH_X86_64)
    return ((ucontext_t*)ctx)->uc_mcontext->__es.__err & 0x2;
#elif defined(__APPLE__) && defined(ARCH_ARM64)
    return ((ucontext_t*)ctx)->uc_mcontext->__es.__esr & 0x40;
#elif defined(__FreeBSD__) && defined(ARCH_X86_64)
    return ((ucontext_t*)ctx)->uc_mcontext.mc_err & 0x2;
#elif defined(ARCH_X86_64)
    return ((ucontext_t*)ctx)->uc_mcontext.gregs[REG_ERR] & 0x2;
#else
#error "Unsupported architecture"
#endif
}

} // namespace Common
