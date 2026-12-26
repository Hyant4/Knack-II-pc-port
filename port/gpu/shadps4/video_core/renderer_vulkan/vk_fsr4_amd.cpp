// SPDX-License-Identifier: GPL-2.0-or-later
#include "video_core/renderer_vulkan/vk_fsr4_amd.h"

#ifdef _WIN32

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <windows.h>

#include "fsr-sdk-api/api/include/vk/ffx_api_vk.h"
#include "fsr-sdk-api/upscalers/include/ffx_upscale.h"

namespace Vulkan {

namespace {

constexpr const wchar_t* LoaderName = L"amd_fidelityfx_loader_vk.dll";
constexpr const wchar_t* UpscalerName = L"amd_fidelityfx_upscaler_vk.dll";

std::filesystem::path Directory() {
    const wchar_t* dir = _wgetenv(L"TLG_FSR4_AMD_DIR");
    std::error_code error;
    return std::filesystem::absolute(dir && dir[0] ? dir : L"fsr4_amd", error);
}

struct Api {
    PfnFfxCreateContext create{};
    PfnFfxDestroyContext destroy{};
    PfnFfxQuery query{};
    PfnFfxDispatch dispatch{};
    explicit operator bool() const { return create && destroy && query && dispatch; }
};

const Api& GetApi() {
    static const Api api = [] {
        Api a;
        // The loader finds the upscaler DLL in its own folder. Never unloaded: the driver may
        // keep references to it.
        const HMODULE module = LoadLibraryExW((Directory() / LoaderName).c_str(), nullptr,
                                              LOAD_WITH_ALTERED_SEARCH_PATH);
        if (module) {
            a.create = reinterpret_cast<PfnFfxCreateContext>(GetProcAddress(module, "ffxCreateContext"));
            a.destroy = reinterpret_cast<PfnFfxDestroyContext>(GetProcAddress(module, "ffxDestroyContext"));
            a.query = reinterpret_cast<PfnFfxQuery>(GetProcAddress(module, "ffxQuery"));
            a.dispatch = reinterpret_cast<PfnFfxDispatch>(GetProcAddress(module, "ffxDispatch"));
        }
        return a;
    }();
    return api;
}

FfxApiResource Describe(const Fsr4Upscaler::Image& image, bool storage, u32 state) {
    VkImageCreateInfo ci{};
    ci.imageType = VK_IMAGE_TYPE_2D;
    ci.format = VkFormat(image.format);
    ci.extent = {image.width, image.height, 1};
    ci.mipLevels = ci.arrayLayers = 1;
    ci.usage = storage ? VK_IMAGE_USAGE_STORAGE_BIT : 0;
    return ffxApiGetResourceVK(reinterpret_cast<void*>(VkImage(image.image)),
                               ffxApiGetImageResourceDescriptionVK(VkImage(image.image), ci, 0), state);
}

} // namespace

bool Fsr4Amd::Present() {
    static const bool present = [] {
        std::error_code error;
        const auto dir = Directory();
        return std::filesystem::is_regular_file(dir / LoaderName, error) &&
               std::filesystem::is_regular_file(dir / UpscalerName, error);
    }();
    return present;
}

std::unique_ptr<Fsr4Amd> Fsr4Amd::Create(vk::PhysicalDevice physical, vk::Device device,
                                         u32 render_width, u32 render_height, u32 out_width,
                                         u32 out_height, std::string& reason) {
    const Api& api = GetApi();
    if (!api) {
        reason = "the AMD DLLs could not be loaded";
        return nullptr;
    }
    ffxCreateBackendVKDesc backend{};
    backend.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK;
    backend.deviceContext = {VkDevice(device), VkPhysicalDevice(physical),
                             VULKAN_HPP_DEFAULT_DISPATCHER.vkGetDeviceProcAddr};
    ffxCreateContextDescUpscaleVersion built{};
    built.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION;
    built.version = FFX_UPSCALER_VERSION;
    backend.header.pNext = &built.header;
    // No version override: the newest one wins, including a newer one from the AMD driver.
    ffxCreateContextDescUpscale desc{};
    desc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
    desc.header.pNext = &backend.header;
    desc.flags = FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE | FFX_UPSCALE_ENABLE_AUTO_EXPOSURE;
    desc.maxRenderSize = {render_width, render_height};
    desc.maxUpscaleSize = {out_width, out_height};
    std::unique_ptr<Fsr4Amd> result{new Fsr4Amd};
    if (const auto code = api.create(&result->context, &desc.header, nullptr);
        code != FFX_API_RETURN_OK) {
        result->context = nullptr;
        reason = "AMD context creation failed (" + std::to_string(code) + ")";
        return nullptr;
    }
    ffxQueryGetProviderVersion provider{};
    provider.header.type = FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION;
    if (api.query(&result->context, &provider.header) == FFX_API_RETURN_OK && provider.versionName) {
        result->version = provider.versionName;
    }
    // On other GPUs the DLL answers with its analytical FSR 3 or 2: that is not this option.
    if (result->version.empty() || result->version[0] < '4') {
        reason = "the AMD DLL offers no FSR 4 for this GPU or driver (got " +
                 (result->version.empty() ? "no version" : result->version) + ")";
        return nullptr;
    }
    result->render_width = render_width;
    result->render_height = render_height;
    return result;
}

Fsr4Amd::~Fsr4Amd() {
    if (context) {
        GetApi().destroy(&context, nullptr);
    }
}

bool Fsr4Amd::Record(const Fsr4Upscaler::Frame& f, std::string& reason) {
    // GENERIC_READ and UNORDERED_ACCESS both mean layout General to the DLL.
    ffxDispatchDescUpscale d{};
    d.header.type = FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
    d.commandList = reinterpret_cast<void*>(VkCommandBuffer(f.cmdbuf));
    d.color = Describe(f.color, false, FFX_API_RESOURCE_STATE_GENERIC_READ);
    d.depth = Describe(f.depth, false, FFX_API_RESOURCE_STATE_GENERIC_READ);
    d.motionVectors = Describe(f.motion, false, FFX_API_RESOURCE_STATE_GENERIC_READ);
    d.output = Describe(f.output, true, FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
    if (d.color.description.format == FFX_API_SURFACE_FORMAT_UNKNOWN ||
        d.depth.description.format == FFX_API_SURFACE_FORMAT_UNKNOWN) {
        reason = "unsupported color or depth format";
        return false;
    }
    d.jitterOffset = {f.jitter[0], f.jitter[1]};
    d.motionVectorScale = {1.0f, 1.0f}; // already in render pixels
    d.renderSize = {f.render_width, f.render_height};
    d.upscaleSize = {f.output.width, f.output.height};
    d.enableSharpening = f.sharpen && f.sharpness > 0.0f;
    d.sharpness = f.sharpness;
    d.frameTimeDelta = f.frame_ms;
    d.preExposure = 1.0f;
    d.reset = f.reset;
    d.cameraNear = f.near_plane;
    d.cameraFar = f.far_plane;
    d.cameraFovAngleVertical = f.vertical_fov;
    d.viewSpaceToMetersFactor = 1.0f;
    if (const auto code = GetApi().dispatch(&context, &d.header); code != FFX_API_RETURN_OK) {
        reason = "AMD dispatch failed (" + std::to_string(code) + ")";
        return false;
    }
    return true;
}

} // namespace Vulkan

#else

namespace Vulkan {

// AMD ships these DLLs for Windows only.
bool Fsr4Amd::Present() { return false; }
std::unique_ptr<Fsr4Amd> Fsr4Amd::Create(vk::PhysicalDevice, vk::Device, u32, u32, u32, u32,
                                         std::string&) {
    return nullptr;
}
Fsr4Amd::~Fsr4Amd() = default;
bool Fsr4Amd::Record(const Fsr4Upscaler::Frame&, std::string&) { return false; }

} // namespace Vulkan

#endif
