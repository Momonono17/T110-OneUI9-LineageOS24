# The Galaxy S4 / S3 / S5 One UI port method, and what we reuse

Monika's direction (2026-12-18): libraries first, then Samsung
SystemUI, then the whole Samsung ecosystem, the way the One UI port
for the Galaxy S4 was done. This document records how those ports
actually work, what transfers to the SM-T110, and where our case
differs. No boot is promised anywhere in this document.

## How the S4-family ports were done (verified from XDA)

The reference ports are a family of sister projects:

- Galaxy S4 GT-I9505 (`jfltexx`, Snapdragon 600): One UI 2.0 port,
  stable. A separate GT-I9500 (`ja3gxx`, Exynos) One UI 2.0 alpha and
  One UI 1.1 port also exist.
- Galaxy S5 SM-G900F (`klte`, Snapdragon 801): One UI 2.0 port.
- Galaxy S3 GT-I9300 (`m0`, Exynos 4412, **Cortex-A9, 1 GB RAM**):
  One UI 2.0 port, stable 1.0 (2026-12-12). This is the closest
  hardware relative of the SM-T110.
- Galaxy S3 Neo GT-I9301I (`s3ve3g`, Cortex-A7): One UI 2.0 and 1.0
  ports.

The recipe is the same in every case:

1. **32-bit donor system.** The whole Samsung system comes from the
   Galaxy J4 SM-J400F (firmware `J400FXXU9CVF1` for One UI 2.0 /
   Android 10, `J400FXXU6BTD2` for One UI 1.0 / Android 9), one of
   the rare One UI devices with a 32-bit ARMv7 userspace. Framework,
   SystemUI, Samsung apps and Samsung libraries are transplanted
   together, as one coherent set from one firmware. That coherence
   is the point: SystemUI is never ported alone, it arrives with
   the framework and libraries it was built against.
2. **Target kernel, ramdisk and HALs.** Hardware support stays with
   the target device: LineageOS 17.1 kernel and vendor/HALs of the
   S3/S4/S5. The donor contributes no kernel and no HALs.
3. **Kernel instruction emulation (Cortex-A9 targets).** The J4
   libraries are compiled for ARMv8-class CPUs and use instructions
   the Cortex-A9 lacks, notably hardware division (`sdiv`/`udiv`)
   and VFPv4. The S3 port ships a kernel patch
   (`kernel_s3port_Stable1.0.patch`, applied with `git am` on the
   LineageOS 17.1 `smdk4412` kernel) that emulates those
   instructions in the undefined-instruction handler, plus the
   exact defconfig. Apps and framework are precompiled (dexopt)
   for Cortex-A9 to avoid first-boot cost.
4. **SELinux permissive.** All One UI 2.0 ports in the family ship
   SELinux permissive. (One One UI 1.0 S3 Neo port claims enforcing,
   which shows it is possible later, not at bring-up.) System apps
   are re-signed with a test key on the S5 port.
5. **Known limits accepted:** Knox, Secure Folder, Samsung Pay,
   Bixby, VoLTE/IMS and Samsung Health are unavailable; performance
   is below LineageOS on the same hardware; GPS/camera/Bluetooth
   vary per device.

Sources: XDA threads for the S3 (`m0`), S5 (`klte`), S3 Neo
(`s3ve3g`) and S4 (`ja3gxx`) One UI ports, checked 2026-12-18.
The port authors ask to be credited and consulted before reusing
their patches; we will do both if we reuse any.

## What transfers to the SM-T110

The SM-T110 (PXA986, dual Cortex-A9, 1 GB RAM, Vivante GC1000) is
in the same class as the Galaxy S3 port target. Directly reusable:

- **The order of work:** libraries and framework support first,
  SystemUI second, Samsung apps third, launcher after. SystemUI
  depends on Samsung framework APIs and native libraries; bringing
  it before them only produces crashes.
- **Kernel instruction emulation:** our base kernel is the 1Jesper1
  `goyawifi-24.0` tree (see `docs/BASE.md`). The S3 emulation patch
  is the model: undefined-instruction hooks for hardware division
  and VFPv4, adapted to our 4.19-based kernel. This is required
  before any ARMv8-compiled 32-bit Samsung library can run, and it
  has a real performance cost in hot paths, so libraries are
  integrated one by one and measured.
- **Target HALs stay:** Wi-Fi, Bluetooth, audio, camera and GPS
  keep the LineageOS 24 / pxa-common HALs that already work. No
  Samsung HAL from a donor is transplanted; the `vendor.samsung.*`
  interface libraries found in the S23 audit are interface stubs,
  not implementations for PXA986 hardware.
- **SELinux permissive at bring-up**, enforcing as a later goal.
  The LineageOS 24 base already ships permissive, so this matches.
- **Precompile for Cortex-A9** (dexopt profile) and strip
  background services per `docs/DEBLOAT.md`; 1 GB RAM is the hard
  budget, exactly as on the S3 port.

## Where our case differs

- **No single 32-bit One UI 9 donor exists.** The S4 family had
  the J4: one firmware, one Android version, everything coherent.
  One UI 9 / Android 17 has no 32-bit donor device. Our Samsung
  pieces necessarily come from different sources (S23 32-bit
  libraries, multi-arch app variants, possibly a 32-bit SystemUI
  build), so coherence must be rebuilt with shims, piece by piece.
  This is the main extra work versus the S4 method, and the main
  risk.
- **Android version gap.** The J4 system matched the LineageOS
  17.1 base (both Android 10). Our base is Android 17; a Samsung
  component built for an older Android (for example a SystemUI
  from Android 13/16) calls framework internals that may have
  changed. Each component needs an API-level compatibility check,
  not just an ABI check.
- **Tablet, Wi-Fi only.** Telephony, RIL and carrier pieces are
  stripped entirely (`docs/DEBLOAT.md`), and the launcher must be
  the tablet layout. The phone ports kept telephony.
- **GPU.** The GC1000 (OpenGL ES 2.0 class) is weaker than the
  Mali-400/Adreno parts in the S3/S4/S5 ports. Blur and heavy
  SystemUI effects stay off by default.

## Samsung SystemUI in 32-bit: state of the art

Checked 2026-12-18:

- **S23 firmware:** SystemUI was not in the inventoried `system`
  or `product` partitions; it is expected in `system_ext`, whose
  extraction stalled (`docs/S23-AUDIT.md`). Its ABI is therefore
  **unverified**. Given every other Samsung system app in that
  firmware is arm64-only, arm64 is the likely outcome, but that
  is an assumption, not a measurement.
- **APKMirror, Samsung Electronics `com.android.systemui`:**
  Samsung's SystemUI is published there by Android version.
  The Android 16 build (version 16, API 36, 51.31 MB,
  53,806,183 bytes, uploaded 2025-10-31) and the Android 15 build
  (version 15, 71.30 MB) are listed as **`noarch`** variants,
  meaning the APK carries no native libraries: it is Java/Kotlin
  only and therefore architecture-neutral in principle. No
  Samsung SystemUI 17 (Android 17 / One UI 9) upload was found;
  the "System UI 17" results are Google's, and the multi-arch
  `arm64-v8a + armeabi-v7a` SystemUI results are Shalltry /
  Transsion builds, not Samsung. Do not use those.
- **Download status:** direct download from APKMirror is blocked
  from this environment (empty reply), the same block the
  launcher hit before it was fetched through a real browser.
  The APK has therefore **not** been inspected yet: `noarch` is
  APKMirror metadata, not our verification. Next step is to fetch
  System UI 16 through the browser, verify the absence of `lib/`
  native code, record size and SHA-256, and inventory its
  Samsung framework dependencies. Even if clean, an Android 16
  SystemUI on an Android 17 base needs framework shims and may
  still refuse to run; that is a test, not a promise.
- **Recent 32-bit donor firmware:** the Galaxy A03 Core
  (SM-A032F/M, Unisoc SC9863A) is a genuine 32-bit-only Samsung
  device, but its ceiling is Android 13 / One UI Core 5. Its
  SystemUI would be truly 32-bit, at the cost of a four-version
  Android gap. It is a fallback donor for libraries/apps, not a
  One UI 9 source. No large firmware was downloaded for this
  check.

## Libraries first: priority list

From the S23 audit (796 libraries in `/system/lib`, 186 MB; local
extracted tree re-counted 2026-12-18: 790 files, 182.9 MB at top
level) and the S4 method, integration order:

1. **Kernel emulation first** (hardware division, VFPv4) — nothing
   ARMv8-compiled runs before this exists.
2. **Samsung framework support libraries** that SystemUI and the
   allowlisted apps link against: `libsec_sem*.so`,
   `libsecnativefeature.so`, `libsemnativecarrierfeature.so`
   (telephony parts stripped), and the `sec_platform_library` /
   `com.samsung.*` framework jars with their permission XMLs,
   replaced by our shims wherever the real service is excluded
   (fake Knox, no Samsung account).
3. **Media libraries** for Gallery/Files thumbnails and playback:
   `libsimba*.media.samsung.so`, `libstagefright_httplive_sec.so`,
   `libsecrecorder*.so` — only if they beat the LineageOS codecs
   already working on GC1000; otherwise skip.
4. **Imaging libraries** only with a concrete app need:
   `libexifa.camera.samsung.so`, `secimaging` — the 7.3 MB
   `libOpenCv.camera.samsung.so` and AI segmentation libraries
   stay out (size, RAM, debloat policy).
5. **Never:** Knox libraries (`libknox*.so`), payment/attestation,
   Bixby/AI, `vendor.samsung.hardware.*` HAL interfaces with no
   PXA986 implementation behind them, S Pen handwriting
   (`libSDKRecognitionText.spensdk.samsung.so`, 3 MB, no pen on
   this tablet).

Every library is allowlisted individually, fetched from the donor
at build time, pinned by SHA-256, and never committed to this
repository. Each one is checked for ARMv8 instructions before
integration; emulation is a safety net, not a plan for hot paths.
