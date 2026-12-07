// D3D12 capability probe for larp: prints every feature field the layer gates on.
//
// Purpose: an unsupported-GPU report usually says "the title does not draw". This says which
// D3D12 capabilities the adapter actually lacks, and which of them the *runtime* fails to expose
// (inbox d3d12.dll vs a shipped Agility D3D12Core.dll) -- two different answers that a game log
// cannot separate. The same card answers SM 6.5 and "OPTIONS12 query failed" against the inbox
// runtime, and SM 6.8 with enhanced barriers once the Agility package is beside the exe.
//
// Build: cl /nologo /EHsc /std:c++17 /O2 probe.cpp /link d3d12.lib dxgi.lib
//
// Run:   probe.exe            inbox d3d12.dll (what a run without Agility sees)
//        probe.exe agility    the Agility runtime: put D3D12\D3D12Core.dll beside probe.exe
//        probe.exe ver        prints the D3D12SDKVersion that D3D12Core.dll exports, which is
//                             the value D3D12SDKVersion below has to hold
//
// `0x887e0003` (DXGI_ERROR_SDK_COMPONENT_MISSING) from D3D12CreateDevice in agility mode means
// that version and the DLL beside the exe disagree. D3D12Core.dll 1.620.2 exports 620.
//
// Output is one `key = value` per line, so two machines can be diffed directly.
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>

// The Agility SDK handshake: Windows reads these data exports when d3d12.dll loads.
extern "C" {
__declspec(dllexport) UINT D3D12SDKVersion = 620;
__declspec(dllexport) const char* D3D12SDKPath = ".\\D3D12\\";
}

typedef HRESULT(WINAPI* PFN_D3D12CreateDevice)(IUnknown*, D3D_FEATURE_LEVEL, REFIID, void**);

// D3D_SHADER_MODEL constants are not in every SDK header; the values are stable.
static const char* sm_name(UINT v) {
    switch (v) {
    case 0x60: return "6.0"; case 0x61: return "6.1"; case 0x62: return "6.2";
    case 0x63: return "6.3"; case 0x64: return "6.4"; case 0x65: return "6.5";
    case 0x66: return "6.6"; case 0x67: return "6.7"; case 0x68: return "6.8";
    case 0x69: return "6.9";
    default: return "unknown";
    }
}

int main(int argc, char** argv) {
    if (argc > 1 && _stricmp(argv[1], "ver") == 0) {
        HMODULE core = LoadLibraryW(L".\\D3D12\\D3D12Core.dll");
        if (!core) { printf("ERROR = cannot load D3D12Core.dll\n"); return 1; }
        auto p = (UINT*)GetProcAddress(core, "D3D12SDKVersion");
        if (!p) { printf("ERROR = no D3D12SDKVersion export\n"); return 1; }
        printf("D3D12Core_exported_D3D12SDKVersion = %u\n", *p);
        return 0;
    }

    bool agility = (argc > 1 && _stricmp(argv[1], "agility") == 0);
    if (!agility) D3D12SDKVersion = 0;  // 0 = do not hand over to an Agility runtime

    printf("mode = %s\n", agility ? "agility (D3D12Core.dll beside exe)" : "system d3d12.dll");

    // Loaded by hand rather than linked: the handshake value has to be set before d3d12.dll is
    // loaded, and a static import would load it during process start-up.
    HMODULE d3d12 = LoadLibraryW(L"d3d12.dll");
    if (!d3d12) { printf("ERROR = cannot load d3d12.dll\n"); return 1; }
    auto create = (PFN_D3D12CreateDevice)GetProcAddress(d3d12, "D3D12CreateDevice");
    if (!create) { printf("ERROR = no D3D12CreateDevice\n"); return 1; }

    IDXGIFactory4* factory = nullptr;
    if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory)))) { printf("ERROR = no DXGI factory\n"); return 1; }
    IDXGIAdapter1* adapter = nullptr;
    if (FAILED(factory->EnumAdapters1(0, &adapter))) { printf("ERROR = no adapter\n"); return 1; }

    DXGI_ADAPTER_DESC1 ad = {};
    adapter->GetDesc1(&ad);
    printf("adapter = %ls\n", ad.Description);
    printf("vendor_id = 0x%04x\n", ad.VendorId);
    printf("device_id = 0x%04x\n", ad.DeviceId);
    printf("dedicated_vram_mb = %llu\n", (unsigned long long)(ad.DedicatedVideoMemory >> 20));

    ID3D12Device* device = nullptr;
    HRESULT hr = create(adapter, D3D_FEATURE_LEVEL_12_1, IID_PPV_ARGS(&device));
    if (FAILED(hr)) {
        hr = create(adapter, D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device));
        if (FAILED(hr)) { printf("ERROR = D3D12CreateDevice 0x%08lx\n", hr); return 1; }
        printf("device_feature_level = 11_0\n");
    } else {
        printf("device_feature_level = 12_1\n");
    }

    auto ask = [&](D3D12_FEATURE f, void* p, UINT n) { return device->CheckFeatureSupport(f, p, n); };

    // D3D12_FEATURE_SHADER_MODEL answers with the highest model the runtime *and* the adapter
    // support, so it has to be asked high and read back: the same card answers 6.5 without an
    // Agility runtime and 6.8 with one.
    UINT best = 0;
    for (UINT m = 0x69; m > 0x60; --m) {
        D3D12_FEATURE_DATA_SHADER_MODEL q = { (D3D_SHADER_MODEL)m };
        if (SUCCEEDED(ask(D3D12_FEATURE_SHADER_MODEL, &q, sizeof(q))) && q.HighestShaderModel >= m) {
            best = q.HighestShaderModel;
            break;
        }
    }
    printf("HighestShaderModel = 0x%02x (%s)\n", best, sm_name(best));

    // Hard requirements, in the order `crates/larp-gpu/src/host.rs` checks them.
    D3D12_FEATURE_DATA_D3D12_OPTIONS3 o3 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS3, &o3, sizeof(o3)))) {
        printf("BarycentricsSupported = %d\n", (int)o3.BarycentricsSupported);
        printf("ViewInstancingTier = %d\n", (int)o3.ViewInstancingTier);
        printf("CopyQueueTimestampQueriesSupported = %d\n", (int)o3.CopyQueueTimestampQueriesSupported);
    } else {
        printf("BarycentricsSupported = (query failed)\n");
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS7 o7 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS7, &o7, sizeof(o7)))) {
        printf("MeshShaderTier = %d\n", (int)o7.MeshShaderTier);
        printf("SamplerFeedbackTier = %d\n", (int)o7.SamplerFeedbackTier);
    } else {
        printf("MeshShaderTier = (query failed)\n");
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS5 o5 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS5, &o5, sizeof(o5)))) {
        printf("RaytracingTier = %d.%d\n", o5.RaytracingTier / 10, o5.RaytracingTier % 10);
        printf("RenderPassesTier = %d\n", (int)o5.RenderPassesTier);
        printf("SRVOnlyTiledResourceTier3 = %d\n", (int)o5.SRVOnlyTiledResourceTier3);
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS12 o12 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS12, &o12, sizeof(o12)))) {
        printf("EnhancedBarriersSupported = %d\n", (int)o12.EnhancedBarriersSupported);
        printf("RelaxedFormatCastingSupported = %d\n", (int)o12.RelaxedFormatCastingSupported);
    } else {
        printf("EnhancedBarriersSupported = (query failed)\n");
    }

    // Probes that change behaviour rather than decide support.
    D3D12_FEATURE_DATA_D3D12_OPTIONS o = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS, &o, sizeof(o)))) {
        printf("ResourceBindingTier = %d\n", (int)o.ResourceBindingTier);
        printf("ResourceHeapTier = %d\n", (int)o.ResourceHeapTier);
        printf("TiledResourcesTier = %d\n", (int)o.TiledResourcesTier);
        printf("ConservativeRasterizationTier = %d\n", (int)o.ConservativeRasterizationTier);
        printf("MaxGPUVirtualAddressBitsPerResource = %u\n", o.MaxGPUVirtualAddressBitsPerResource);
        printf("TypedUAVLoadAdditionalFormats = %d\n", (int)o.TypedUAVLoadAdditionalFormats);
        printf("ROVsSupported = %d\n", (int)o.ROVsSupported);
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS1 o1 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS1, &o1, sizeof(o1)))) {
        printf("WaveLaneCountMin = %u\n", o1.WaveLaneCountMin);
        printf("WaveLaneCountMax = %u\n", o1.WaveLaneCountMax);
        printf("TotalLaneCount = %u\n", o1.TotalLaneCount);
        printf("Int64ShaderOps = %d\n", (int)o1.Int64ShaderOps);
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS2 o2 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS2, &o2, sizeof(o2)))) {
        printf("DepthBoundsTestSupported = %d\n", (int)o2.DepthBoundsTestSupported);
        printf("ProgrammableSamplePositionsTier = %d\n", (int)o2.ProgrammableSamplePositionsTier);
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS6 o6 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS6, &o6, sizeof(o6)))) {
        printf("VariableShadingRateTier = %d\n", (int)o6.VariableShadingRateTier);
    }

    D3D12_FEATURE_DATA_D3D12_OPTIONS9 o9 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS9, &o9, sizeof(o9)))) {
        printf("AtomicInt64OnTypedResourceSupported = %d\n", (int)o9.AtomicInt64OnTypedResourceSupported);
        printf("WaveMMATier = %d\n", (int)o9.WaveMMATier);
    }

#ifdef D3D12_FEATURE_D3D12_OPTIONS16
    D3D12_FEATURE_DATA_D3D12_OPTIONS16 o16 = {};
    if (SUCCEEDED(ask(D3D12_FEATURE_D3D12_OPTIONS16, &o16, sizeof(o16)))) {
        printf("GPUUploadHeapSupported = %d\n", (int)o16.GPUUploadHeapSupported);
    }
#endif

    printf("done = 1\n");
    return 0;
}
