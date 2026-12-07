# caps-probe

A one-file D3D12 capability probe, for unsupported-GPU reports.

`play.log` can say *that* pipelines were refused. It cannot say whether the adapter lacks a
capability, or whether the runtime failed to expose one it has. This prints the feature fields
`crates/larp-gpu/src/host.rs` gates on, once against the inbox `d3d12.dll` and once through the
Agility runtime that ships in `bin\D3D12\`.

## Build

```bat
cl /nologo /EHsc /std:c++17 /O2 probe.cpp /link d3d12.lib dxgi.lib
```

Any recent Visual Studio / Build Tools prompt. No crate, no workspace member.

## Run

```bat
probe.exe            :: inbox d3d12.dll
probe.exe agility    :: needs D3D12\D3D12Core.dll beside probe.exe
probe.exe ver        :: the D3D12SDKVersion that D3D12Core.dll exports
```

For `agility`, copy `D3D12Core.dll` into `D3D12\` next to the exe and make sure
`D3D12SDKVersion` in the source holds the value `probe.exe ver` prints. A mismatch comes back as
`0x887e0003` (`DXGI_ERROR_SDK_COMPONENT_MISSING`) from `D3D12CreateDevice`.

## Reading it

The keys map to the order `host.rs` checks them:

| key | gate | where |
|---|---|---|
| `HighestShaderModel` | must be ≥ 6.6 | `emit/host.rs:108` |
| `EnhancedBarriersSupported` | must be 1 | `host.rs:3281` |
| `BarycentricsSupported` | refusable, 101 pixel PSOs when 0 | `host.rs:2493` |
| `MeshShaderTier` | refusable, whole scene when 0 | `host.rs:2509` |
| `RaytracingTier` | refusable, 45 compute PSOs below 1.1 | `host.rs:2776` |
| `WaveLaneCount*` | codegen only | `host.rs:3115` |
| `DepthBoundsTestSupported`, `RelaxedFormatCastingSupported` | behaviour only | `host.rs:7648`, `7618` |

`(query failed)` on `EnhancedBarriersSupported` means the runtime is older than the struct, not
that the adapter lacks it — the inbox runtime on Windows 10 does this.

## What it printed on an "unsupported" card

RX 5700 XT 8 GB (RDNA 1, `0x731f`), Windows 10 19045, driver `32.0.21045.29003`:

| | inbox `d3d12.dll` | Agility `1.620.2` |
|---|---|---|
| `HighestShaderModel` | `0x65 (6.5)` | `0x68 (6.8)` |
| `EnhancedBarriersSupported` | query failed | 1 |
| `BarycentricsSupported` | 0 | 0 |
| `RaytracingTier` | 0.0 | 0.0 |
| `MeshShaderTier` | 0 | 0 |

The two columns are the point: the runtime changes, the three hardware zeros do not. A report
that only quotes `play.log` cannot tell those apart.

## Licence

GPL-3.0-or-later, like the rest of the repository. Source only, no binaries.
