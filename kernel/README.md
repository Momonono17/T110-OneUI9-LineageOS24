# Kernel instruction emulation (ARMv8 -> Cortex-A9)

Samsung 32-bit libraries are compiled for ARMv8-class CPUs and use
instructions the SM-T110 Cortex-A9 (ARMv7) does not have, notably
hardware division (`sdiv`/`udiv`) and VFPv4. The Galaxy S3 One UI
port solved the same problem with a kernel patch that emulates
those instructions in the undefined-instruction handler
(see `docs/S4-PORT.md`). This directory follows that model.

Provenance: the approach is modeled on the S3 port; the code here
is written for this project, not copied from their patch. Credit
and consult the S3 port authors before reusing any of their code.

## Contents

- `armv8-div-emulation.c` — draft undefined-instruction hooks for
  Thumb-2 and ARM-state `sdiv`/`udiv`, using the standard
  `register_undef_hook()` interface (`arch/arm/include/asm/traps.h`).
  Division by zero returns 0, matching the ARM architecture
  definition of `sdiv`/`udiv`; `INT_MIN / -1` wraps to `INT_MIN`.

## Status

Built and verified in the compiled kernel on 2026-12-19, still
untested on hardware: no SM-T110 is available, so no boot claim.

- Integrated into the 1Jesper1 `goyawifi-24.0` tree (Linux
  4.19.325) under `arch/arm/kernel/`, gated by
  `CONFIG_T110_ARMV8_EMULATION` (default y), built-in with an
  initcall, never a module.
- Built with the base build's own method: clang-r450784d
  (Android 13 prebuilt; newer clang hangs at boot per the device
  tree notes) plus arm-linux-androideabi-4.9 GCC binutils
  (`ld.bfd`, `LLVM_IAS=0`, `LT02_XZ=/usr/bin/xz`),
  `goyawifi_android_defconfig`. Host needs bison, flex, bc, m4, xz.
  `scripts/build-kernel.sh` encodes this (`CLANG_BIN` +
  `CROSS_COMPILE`).
- Result: `zImage` 5,095,224 bytes, SHA-256
  `f63adf8b94905e2dd6955b5e8c8a3a3f573c44aa018edeeddc79fac75ac2f9e0`,
  plus `pxa986-samsung-goyawifi.dtb`. `System.map` confirms the
  emulation is linked in: `t110_armv8_div_emu_init`,
  `arm_sdiv_hook`, `arm_udiv_hook`.
- Boot image packed 2026-12-19 with `scripts/pack-prototype.py
  --kernel <zImage> --dtb <dtb>`: the base boot image carries its
  DTB appended to the zImage (5,094,280-byte zImage + 23,425-byte
  DTB), while the compiled zImage has none attached, so the pack
  appends `pxa986-samsung-goyawifi.dtb` (23,657 bytes, SHA-256
  `666d7fe7289aedbf4153d554079c248955291aba17b1e3f3ef6c2d64a4a617fe`)
  to reproduce that structure. Resulting boot.img: 6,569,984 bytes,
  SHA-256
  `458d9b98f4407fc970fc806b3e2155a0682457087522450a6016b0dba1c4be07`,
  header name, cmdline and load addresses copied from the base boot
  image, Magisk ramdisk preserved byte-identical (1,445,932 bytes,
  SHA-256
  `13ed0667f94a6166239bf72f2c899b94d4e1342af9bf38772945e2cedf1aa000`).
  The prototype ZIP was re-packed with this boot image in both
  signed variants (identical signed region, SHA-256
  `6e61ec7946eb448504a8ce385323f8337b59d8cf53b7a662e82f08b90ddac8bd`).
- Next: a real-device boot test before any release claim. Extend
  coverage (VFPv4 `vrint*`, half-float) only as the instruction
  census demands (`docs/LIBRARIES.md`), and profile: every
  emulated instruction costs an undefined-instruction fault.
