// SPDX-License-Identifier: GPL-2.0-or-later
#include <cassert>
#include <cstdio>
#include "video_core/renderer_vulkan/readback_hold.h"

int main() {
    using namespace std::chrono_literals;
    Vulkan::ReadbackHold hold;
    assert(hold.Next(5ms, 20ms, 0, 35) == 0ns); // no reads yet
    assert(hold.Next(5ms, 20ms, 1, 35) == 7ms);
    assert(hold.Next(0ms, 20ms, 2, 35) == 0ns);   // the GPU keeps up
    assert(hold.Next(5ms, 900ms, 3, 35) == 10ms); // after a stall
    assert(hold.Next(5ms, 20ms, 3, 35) == 7ms);   // a step may take a few frames
    assert(hold.Next(5ms, 20ms, 3, 35) == 7ms);
    assert(hold.Next(5ms, 20ms, 3, 35) == 0ns); // the reads stopped
    assert(hold.Next(5ms, 20ms, 4, 35) == 7ms);
    assert(hold.Next(5ms, 20ms, 5, 0) == 0ns); // turned off
    std::puts("readback hold: ok");
}
