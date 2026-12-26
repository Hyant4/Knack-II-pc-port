// SPDX-License-Identifier: GPL-2.0-or-later
// tlg: the guest's GPU physics asks for a step once per frame and reads the result back. When
// the GPU is the bottleneck, a step queues behind one whole frame and is ready just after the
// game wanted the next one, so that request is lost and the pieces move every other frame.
// Letting the queue drain for a few milliseconds before the next frame starts makes the result
// arrive in time. The GPU still has the rest of the queued frame to work on meanwhile.

#pragma once

#include <algorithm>
#include <chrono>

#include "common/types.h"

namespace Vulkan {

class ReadbackHold {
public:
    using Duration = std::chrono::nanoseconds;

    /// Once per frame, after waiting `waited` for the GPU: how long to hold the next frame.
    /// `period` is the time since the last call, `reads` a count that grows with guest reads
    /// of GPU memory, `percent` the share of the period to hold.
    Duration Next(Duration waited, Duration period, u64 reads, u32 percent) {
        idle_frames = reads == last_reads ? std::min(idle_frames + 1, IdleFrames) : 0;
        last_reads = reads;
        // No reads: nothing waits for the GPU. No wait: the GPU keeps up, a hold would only
        // cost frames.
        if (idle_frames >= IdleFrames || waited < std::chrono::microseconds(500)) {
            return Duration::zero();
        }
        // Bounded: the period after a stall says nothing about the queue.
        return std::min<Duration>(period * percent / 100, std::chrono::milliseconds(10));
    }

private:
    static constexpr u32 IdleFrames = 3; // a late step skips a frame or two
    u64 last_reads = 0;
    u32 idle_frames = IdleFrames;
};

} // namespace Vulkan
