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
- Next: pack a boot.img with this kernel and the Magisk ramdisk,
  then a real-device boot test before any release claim. Extend
  coverage (VFPv4 `vrint*`, half-float) only as the instruction
  census demands (`docs/LIBRARIES.md`), and profile: every
  emulated instruction costs an undefined-instruction fault.
