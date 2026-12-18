# Donor firmware: why not the S24, and what instead

Original idea: download the Galaxy S24 firmware (One UI 9, Android 17),
strip telephony (messages, mobile data, calls), then transplant its
libraries, apps and launcher onto the SM-T110's LineageOS 24 base to get
a complete One UI.

## The blocker: architecture

- Galaxy S24: **`arm64-v8a` only** ABI. Its native libraries (`.so`) and
  most of its system apps are 64-bit code.
- SM-T110: Marvell PXA986, **32-bit** Cortex-A9 (`armeabi-v7a`), 1 GB RAM.
- A 32-bit CPU cannot execute 64-bit code. Instruction emulation does not
  fix that: it is not a missing instruction, it is register width.
- Even APKs without native code depend on the Samsung framework
  (modified `framework.jar` / `services.jar`, `com.samsung.*` APIs,
  signature permissions, Knox). Dropping them on LineageOS 24 gives
  crashes, not a complete One UI.
- The S24 firmware is several GB of proprietary Samsung code: it will
  not be redistributed in this repository.

Conclusion: **an S24 → SM-T110 transplant cannot boot.** It is not an
effort problem, it is an architecture problem.

## What works: a 32-bit One UI donor

Successful One UI ports on old 32-bit hardware use a 32-bit donor.
Example: the One UI 2.0 ports for Galaxy S3 / S5 / S3 Neo take the
system from the **Galaxy J4 (SM-J400F)**, one of the rare One UI devices
with a 32-bit ARMv7 userspace, and place it on the target device's
LineageOS kernel + HALs, with emulation of the ARMv8 instructions the
Cortex-A9 lacks (hardware division, VFPv4).

For the SM-T110, two realistic paths:

### Path A — LineageOS 24 + recreated One UI 9 experience (current plan)
- Android 17 base that already boots on `goyawifi`.
- Launcher, quick panel, icons, colors and lightweight apps recreated
  in open code, light enough for 1 GB of RAM.
- Not only the look: the **32-bit Samsung libraries** that grafted apps
  actually depend on are included too, when the audit proves they exist
  in 32-bit form (APK-bundled `lib/armeabi-v7a` and `/system/lib`).
  Only the needed libraries, allowlist-style — never the whole `lib64`,
  never unused blobs. Proprietary libraries are not committed to this
  repository; the build fetches them from the donor firmware locally.
- Not the real Samsung framework, but the One UI 9 look and gestures,
  plus every real 32-bit component that can honestly run.

### Path B — Real complete One UI, but version 2.0 (J4 donor)
- One UI 2.0 (Android 10) system from the Galaxy J4 transplanted onto
  the SM-T110 kernel and HALs, telephony stripped (Wi-Fi tablet).
- Themed toward the One UI 9 look as far as possible.
- We lose Android 17 / LineageOS 24: the donor system is Android 10 and
  does not graft onto the Android 17 framework.
- Work comparable to the S3/S5 ports: instruction emulation,
  RIL/camera/audio shims, permissive SELinux at first.

## What about the S23 and `zygote64_32`? (Monika's idea)

The Galaxy S23 does run One UI 9.0 / Android 17 and reports the ABIs
`arm64-v8a, armeabi, armeabi-v7a`: it can run 32-bit apps. But
`zygote64_32` means: **64-bit primary** zygote (it launches
`system_server`), **32-bit secondary** zygote only for third-party
32-bit apps.

So in the S23 firmware:

- `/system/lib` holds the 32-bit versions of the libraries 32-bit apps
  need, **not** a complete 32-bit system.
- `init`, `servicemanager`, `surfaceflinger`, `system_server` and their
  native libraries stay 64-bit (`lib64`).
- Samsung system apps run in the primary process: many are
  `arm64-v8a` only. Some exist in `arm64-v8a + armeabi-v7a` variants
  (e.g. One UI Home 18.0.02.7), others do not. This is checked APK by
  APK, `lib/` folder included.
- Even a 32-bit Samsung app calls Samsung framework APIs
  (`com.samsung.*`, signature permissions) that LineageOS does not have:
  shims will be needed, app by app.
- The S23's 32-bit code is compiled for ARMv8 (Cortex-A510 and up):
  hardware division, VFPv4, etc. The Cortex-A9 will need the instruction
  emulation already used by the J4 ports.

### Audit before promising anything

1. Extract the S23 firmware (SM-S911B, One UI 9) **locally only** —
   no proprietary Samsung file goes into this repository. Only the AP
   archive is streamed, and only the `system`, `system_ext` and
   `product` partitions are extracted.
2. Inventory every targeted Samsung app (launcher, SystemUI, Settings,
   Gallery, Files...): ABIs present, size, Samsung APIs used,
   background services, Knox/account dependencies.
3. Classify: usable in 32-bit / arm64 only / Knox-dependent.
4. Test candidates one by one on LineageOS 24 with shims.

The tablet launcher donor is the Galaxy Tab A11 Wi-Fi (SM-X130, EUX,
`X130XXU5CZK3`, One UI 9.0, 64-bit + 32-bit apps): its One UI Home has
the landscape grid and taskbar suited to a tablet. It is audited the
same way and compared against the S23 launcher.

Results go in `docs/S23-AUDIT.md` (inventory text only).

If the launcher and SystemUI are arm64-only in the donor firmware,
"complete One UI 9" is definitively impossible on the SM-T110, and only
paths A and B remain. If some apps are multi-arch, a few of them can be
grafted onto path A.

## Decision

Path A (modern, recreated) or path B (real One UI, but old)?
The two do not mix: you cannot have the S24's One UI 9 framework **and**
the SM-T110's Cortex-A9 in the same ROM.
