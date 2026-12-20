# Architecture audit: no ARM64 core on the ARMv7 tablet

Date: 2026-12-20. Builds audited: 11 (full tree comparison),
12 (fix build). Untested on hardware until flashed.

Question: does the ROM ship any 64-bit (AArch64) core binary
that the 32-bit Marvell PXA986 (Cortex-A9) cannot execute, for
example `init`, `linker` or base libraries taken from a One UI
arm64 dump? A shim translates calls; it cannot make an ARMv7
kernel run AArch64 code, and no user-space binary translator
runs before `init`.

## Method

- Base system image: decoded LineageOS 24 beta3 `system.img`,
  SHA-256
  `7ccb5bcdbf83f85dce88d8ae85347945f6366f063c78397a36bdfc3f6b4e93e9`,
  extracted with `fsck.erofs --extract --preserve`.
- Build 11 system payload: `system.new.dat.br` inside the
  build 11 ZIP hashes to
  `db25becb3c801e827f3cd336e45dcff7f01b29e7e17930db1d792a20d2037c4d`,
  identical to the integrated rebuild output, so the rebuilt
  rootfs tree is exactly what build 11 installs.
- Every file and symlink in both trees was inventoried and
  SHA-256 compared: 7,084 base entries, 7,104 build 11 entries,
  7,072 unchanged, 28 added, 8 removed, 4 changed.
- Every ELF header in both trees was read, including native
  libraries nested inside APK/JAR containers.

## Core binaries: 100 percent base, byte-identical

| File | Base SHA-256 | Build 11 | ELF |
| --- | --- | --- | --- |
| `system/bin/init` | `78cad8d3...6cfeff` | identical | ELF32 ARM |
| `system/bin/linker` | symlink to `/apex/com.android.runtime/bin/linker` | identical symlink | - |
| `system/bin/app_process32` (zygote) | `d0914d83...dff` | identical | ELF32 ARM |
| `system/bin/zygote_next` | `6b296f22...8f0` | identical | ELF32 ARM |
| `system/bin/surfaceflinger` | `0b166fea...628` | identical | ELF32 ARM |
| `system/bin/servicemanager` | `f0780391...968` | identical | ELF32 ARM |

There is no `system/lib64`, no `linker64`, no
`app_process64`. The zygote service is `init.zygote32.rc`
running `/system/bin/app_process` (`app_process32` symlink),
unchanged from the base. `boot.img` is the base boot image
byte-identical (`7e912d57...045b2`), kernel and ramdisk
included. Nothing in `/system/bin`, `/system/lib` or `/vendor`
was replaced: the only changed files in the whole image are
`system/build.prop`, the boot animation, and the Samsung
SystemUI and Settings APKs; the only removals are
LineageSetupWizard and the stale oat directories of the two
replaced apps.

## What was added, and its architecture

Native code added by this project:

- `system/lib/libsecnativefeature.so`,
  `libexifa.camera.samsung.so`, `libsecaudiocoreutils.so`:
  ELF32 ARM (armeabi-v7a), taken from the donor `/system/lib`,
  not `lib64`.
- Framework jars (`t110-samsung-framework-subset.jar`,
  `sprengine.jar`, `semextendedformat.jar`,
  `t110-samsung-shims-dex.jar`): DEX only, no native libraries.
- Samsung SystemUI, Settings, SecSetupWizard, T110 Settings
  APKs: no native libraries at all (pure DEX).
- One UI Home and the Magisk manager APKs: multi-arch. Each
  carries an `armeabi-v7a` set the tablet loads, plus dead
  entries it never loads: One UI Home had 3 `arm64-v8a`
  libraries (21,984 bytes); the Magisk manager had 7
  `arm64-v8a`, 7 `x86` and 7 `x86_64` libraries
  (12,112,444 bytes).

So: no ARM64 core, no ARM64 `init`/`linker`/zygote, and no
ARM64 library is ever loaded. The only AArch64 bytes in the
added payload were inert multi-arch APK entries. The base
itself also carries inert multi-arch entries (Aurora Store,
F-Droid, NewPipe) and 12 eBPF objects (ELF64, machine 247,
kernel bytecode, not CPU code); those are base content,
unchanged.

## Build 12 fix

To make the audit answer a clean zero, build 12 strips every
non-armeabi-v7a native library from the two multi-arch APKs
this project adds (`scripts/strip-apk-abis.py`, zipalign,
re-sign with the testkey, apksigner-verified):

- One UI Home: 38,215,280 -> 38,151,544 bytes, SHA-256
  `17f70a0991392cddf56b0529c9ac7c642b0c16d67bb3c20515e9cd839f516d76`.
  Certificate changes from Samsung to the testkey; Samsung
  signature-level permissions are not defined by the base
  anyway and the HOME role does not depend on the certificate.
- Magisk manager: 10,851,290 -> 4,910,590 bytes, SHA-256
  `b7ba221f1cc68b5397dbeae730874d01f79fdc757046c69f45ee083c6fab591a`.
  Already testkey-signed before stripping.

`scripts/rebuild-system.py` now refuses to integrate any
`.so` that is not ELF32 ARM or any APK/JAR carrying a
non-armeabi-v7a native library, so this cannot regress
silently.

Build 12 also captures the previous-boot kernel log:
`system/bin/t110-bootlog.sh` copies `/proc/last_kmsg` and
`/sys/fs/pstore/console-ramoops` / `dmesg-ramoops-*` (last
2,000 lines each, best effort) to `/sdcard/t110-last-kmsg.txt`
at post-fs-data, readable from shared storage with no PC and
no ADB. That file is where a kernel panic such as "Attempted
to kill init" would be named after a bootloop.

## Conclusion

The Download-mode loop is not an ARM64 core: the kernel,
ramdisk, `init`, linker, zygote, surfaceflinger,
servicemanager and every base native library are the
LineageOS 24 goyawifi ones, byte-identical. The remaining
suspects stay the sticky PMIC reboot flag and the unbooted
integrated system layer (SystemUI/Settings/SetupWizard DEX
against the base framework), which is what the boot log and
the new last-kmsg capture are there to prove or clear.
