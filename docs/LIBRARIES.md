# Samsung libraries first: measured inventory of the first batch

Integration order (2026-12-18): libraries first, then Samsung
SystemUI, then the rest of the Samsung ecosystem, S4-port style
(see `docs/S4-PORT.md`). This document is the first measured step:
the priority 32-bit Samsung libraries from the S23 donor
(`SM-S911B`, One UI 9.0, `/system/lib`, see `docs/S23-AUDIT.md`)
were inspected locally — ELF class, size, SHA-256 pin, direct
`DT_NEEDED` dependencies, and ARM build attributes. No Samsung
binary is committed to this repository; pins below are for
fetch-at-build verification only. Nothing here is tested on a
real SM-T110 yet.

## Headline result

Every library below is **ELF32 ARM**, so the 32-bit donor material
is real. But every one checked is also compiled for **ARMv8**
(`Tag_CPU_arch: v8`, `Tag_FP_arch: FP for ARMv8`,
`Tag_Advanced_SIMD_arch: NEON for ARMv8.1`). The SM-T110 is
Cortex-A9 (ARMv7). So the S4-port lesson applies directly:
**kernel instruction emulation (hardware division, VFPv4-class
instructions) is a prerequisite, not an optimization.** An exact
per-library instruction census still needs an ARM disassembler;
the build attributes alone already prove these cannot be dropped
in as-is and assumed to run.

## Batch 1 candidates: clean dependency closure

These depend only on standard Android libraries that LineageOS 24
already provides, plus at most each other. They are the first
integration candidates, one at a time, after kernel emulation.

| Library | Size (bytes) | SHA-256 | Direct dependencies |
| --- | ---: | --- | --- |
| `libsecnativefeature.so` | 22,692 | `df71424e05f76df55675ec2b9547c14f19d78ceff42f2375b572a8bae84b7d52` | libexpat, libcutils, libz, liblog, libc++ |
| `libexifa.camera.samsung.so` | 159,288 | `fb694c872c1a0cca949be658f4255d6f8ef5b78291f235b4d15af7c61360534c` | liblog, libcutils |
| `libsecaudiocoreutils.so` | 2,480 | `4e6e4f21806f538debce62021637d4760c6551fdaf624ce432fefb1fed01b31a` | libc++ only |

Combined: 184,460 bytes. Small enough for the 8 GB / 1 GB budget.

## Conditional: usable only with their chain

| Library | Size (bytes) | SHA-256 | Why conditional |
| --- | ---: | --- | --- |
| `libsembitmapcolorspace.so` | 70,880 | `2126ac20b3539f680c7720e1bbb14f2993beb8e7dc1de53fd708770b426d0a96` | Needs `libjnigraphics`, `libnativehelper`, `libutils` — present in a full Android system, verify against the LineageOS 24 base |
| `libsembitmapfactory_jni.so` | 28,540 | `d02815ccc98b95427183cea50f386e4f7328a9a8e181ca56bebe35366e1625e6` | Pulls `libsimba.decoder.media.samsung.so` and `libsembitmapcolorspace.so` |
| `libsimba.decoder.media.samsung.so` | 160,364 | `bee62b4a60dedfb0f7a817f81b33ae85adfc3b618cb8a0c95aba39ced19d85d5` | Pulls Quram/HEIF codec libraries not in `/system/lib` top level; only if it beats LineageOS codecs |
| `libsecrecorder.so` | 102,276 | `cb5626677f3fbdaaf341bcc14ad58049b9b22ebf56b8abc90d21225e25a7c25a` | Needs `libfloatingfeature.so` and media stack; only with a concrete recorder need |

## Excluded despite being 32-bit

Measured dependencies confirm the debloat policy (`docs/DEBLOAT.md`):

- `libsec_sem.so` (148,968 bytes) links `libsec_semRil.so` and
  `lib_native_client.dk.samsung.so` — telephony/RIL territory on a
  Wi-Fi-only tablet. Shim the API surface instead of shipping it.
- `libsemnativecarrierfeature.so` (163,548 bytes) is carrier
  feature code. Excluded; clean dependencies do not save it.
- `libsec_semAidl.so` (7,896 bytes) links
  `vendor.samsung.hardware.security.sem-V1-ndk.so`, a vendor HAL
  interface with no PXA986 implementation behind it. Excluded.

## Framework jars measured

| Jar | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `sec_platform_library.jar` | 11,394 | `b729dde5b1c216a2ade9a95929f378def3e46721559a3696819ef74637b08e8b` |
| `com.samsung.device.jar` | 786 | `b1b98dda79c8fa166791e4f5b820bdb1fdcfa3eed76626ec09d7e33c744e9e5d` |
| `secimaging.jar` | 24,229 | `c5e9998a37d68ff921ef119faa7709c76c8651f4d78c4c142508d6feb2fbd79b` |
| `semcontextservice.jar` | 670,530 | `db042fe11a19cc4d431de03bef2e438e7f51e42b7d4eb8b6f1573f82acc74e96` |

The first three are tiny and are natural shim targets. The context
service jar is large and service-shaped; it stays out unless a
kept app proves it needs it.

## Translating ARMv8 code to ARMv7: what the "shim" really is

Idea: a shim that translates ARMv8 code to ARMv7. Two
different layers must not be confused:

- **API shims** translate *calls*: fake Knox, Samsung account stubs,
  framework compatibility. That is our shim layer, in source code.
- **Instruction translation** is about CPU instructions the Cortex-A9
  does not have (hardware division `sdiv`/`udiv`, VFPv4, newer NEON).
  A library shim cannot fix those; the CPU faults before any shim runs.

For instructions, the proven S3/S4-port approach is **kernel
emulation**: the kernel catches the undefined-instruction fault,
computes the result in software, and resumes the program. It is a
translator, just living in the kernel instead of in a library. Cost:
a fault per emulated instruction, fine for occasional division, bad
in a hot NEON loop. That is why the disassembler census matters:
libraries using ARMv8 instructions rarely are fine, libraries built
on them are not.

Alternatives, in order of preference: recompile from source when
source exists (our own code, open components); kernel emulation for
closed Samsung libraries; static binary rewriting of specific
instructions (e.g. replacing `sdiv` with a call to a software divide
routine) as a build-time patch script if emulation proves too slow.
Full binary translation (QEMU-style) is out: far too heavy for
1 GB RAM and a dual Cortex-A9.

## Instruction census (measured 2026-12-18)

Batch 1 was disassembled with Capstone (ARM + Thumb-2, mapping
symbols honored, literal pools skipped as data). Counts are
static instruction sites, not execution frequency; a small number
of sites may be misdecoded literal-pool words, noted where seen.

| Library | Instructions decoded | `sdiv` | `udiv` | VFPv4 rounding (`vrint*`) | Half-float `vcvt.f16` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `libsecnativefeature.so` | 3,688 | 0 | 0 | 0 | 1 |
| `libexifa.camera.samsung.so` | 17,721 | 0 | 4 (one likely literal pool) | 0 | 6 |
| `libsecaudiocoreutils.so` | 32 | 0 | 0 | 0 | 0 |

Reading of the census:

- Hardware division is rare: at most 3 real `udiv` sites, all in
  `libexifa`. Kernel emulation cost is therefore negligible for
  batch 1; no hot division loop exists in these libraries.
- No VFPv4 rounding instructions in batch 1. The NEON/VFP code
  present (`vtbl`, `vst1`, `vcvt.f64`, `vdiv.f64`, ...) is
  ARMv7-class and runs on Cortex-A9 as-is.
- Half-float conversion sites (`vcvt.f16.*`, 7 total) need a
  check against the PXA986 VFP unit: FP16 conversion is an
  optional extension on ARMv7. If absent, these fault too and
  join the emulation list; if present, batch 1 needs division
  emulation only.
- Despite `Tag_CPU_arch: v8`, batch 1 is therefore close to
  Cortex-A9-clean. The ARMv8 build attributes overstate the
  problem for these specific libraries; the census is the
  evidence that matters, per library.

## Kernel emulation status

Draft `sdiv`/`udiv` undefined-instruction hooks are in
`kernel/armv8-div-emulation.c` (see `kernel/README.md`),
modeled on the S3 port approach, written for this project.
Not yet compiled against the 1Jesper1 `goyawifi-24.0` kernel
tree and untested on hardware. The public source trees
(kernel, device, pxa-common, lt02-lineageos build instructions,
see `docs/BASE.md`) still need to be cloned and a stock build
reproduced before the patch can be integrated and verified.

## Next concrete steps

1. Clone the 1Jesper1 source trees, read the lt02-lineageos
   build instructions, reproduce a stock build.
2. Integrate the division-emulation hooks into the kernel tree,
   confirm the undef-hook interface and PC-advance convention
   in that exact tree, and check FP16 conversion support on
   PXA986.
3. Integrate batch 1 into a local test build, one library at a
   time, fetched from the donor and verified against the pins
   above. Untested until a real SM-T110 boots it.
4. Then SystemUI, per `docs/S4-PORT.md`.
