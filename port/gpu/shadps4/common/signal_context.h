// SPDX-FileCopyrightText: Copyright 2024 shadPS4 Emulator Project
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "common/types.h"

namespace Common {

void* GetXmmPointer(void* ctx, u8 index);

void* GetRip(void* ctx);

void IncrementRip(void* ctx, u64 length);

bool IsWriteError(void* ctx);

/// The instruction at RIP is a plain `mov r32/r64, [mem]`: its operand size, else 0.
unsigned PlainLoadSize(void* ctx);
/// Finishes that instruction with `value` as the loaded one. False when it is another one.
bool CompletePlainLoad(void* ctx, unsigned long long value);

} // namespace Common