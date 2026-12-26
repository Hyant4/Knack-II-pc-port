// SPDX-License-Identifier: GPL-2.0-or-later
// AMD's official FSR 4 for Vulkan (FSR SDK 2.4+), loaded at run time from the signed DLLs the
// player provides: amd_fidelityfx_loader_vk.dll and amd_fidelityfx_upscaler_vk.dll in
// TLG_FSR4_AMD_DIR or fsr4_amd. Without them Fsr4Upscaler keeps its v07 provider.
// Kept in its own translation unit: the v07 provider declares older structs of the same names.

#pragma once

#include <memory>
#include <string>
#include "video_core/renderer_vulkan/vk_fsr4.h"

namespace Vulkan {

class Fsr4Amd {
public:
    /// Frames whose views and descriptors the DLL keeps alive.
    static constexpr u32 FramesInFlight = 3;

    /// Both DLLs exist (Windows only). Device creation enables what they need.
    static bool Present();

    /// Null when no FSR 4 provider runs on this device; `reason` says why.
    static std::unique_ptr<Fsr4Amd> Create(vk::PhysicalDevice physical, vk::Device device,
                                           u32 render_width, u32 render_height, u32 out_width,
                                           u32 out_height, std::string& reason);
    ~Fsr4Amd(); ///< The GPU must be done with every recorded frame.

    /// Images are in General before and after. False: `reason` says why.
    bool Record(const Fsr4Upscaler::Frame& frame, std::string& reason);

    [[nodiscard]] const std::string& Version() const noexcept { return version; }
    [[nodiscard]] bool Matches(u32 width, u32 height) const noexcept {
        return width == render_width && height == render_height;
    }

private:
    Fsr4Amd() = default;
    void* context = nullptr;
    std::string version;
    u32 render_width = 0, render_height = 0;
};

} // namespace Vulkan
