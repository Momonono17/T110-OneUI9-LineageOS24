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

Built and verified in the compiled kernel on 2026-12-19. First
real-device test the same day: kernel panic, see below. The
prototype has been re-packed with the base kernel until the panic
is understood; no boot claim for the compiled kernel.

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
## First real-device test: kernel panic (2026-12-19)

The prototype with the compiled kernel was flashed on a real
SM-T110. It panics about 5.5 s into boot, before userspace:
exception stack through `gic_handle_irq` and
`cpuidle_enter_state` / `cpu_startup_entry`, then
"Rebooting in 10 seconds". The LineageOS splash is still on
screen, so this is a kernel-side failure, not SystemUI or the
Samsung layer. The prototype ZIPs have been re-packed identical
except for the boot image, which again carries the base
LineageOS 24 beta3 kernel and its Magisk ramdisk, to unblock
testing of everything above the kernel.

Ranked hypotheses, none proven yet:

1. **Appended DTB differs from the base.** The base boot image
   carries a 23,425-byte DTB; the pack appended the freshly built
   `pxa986-samsung-goyawifi.dtb` at 23,657 bytes. A panic in IRQ
   handling and cpuidle entry fits a device-tree mismatch in
   interrupt-controller or idle-state nodes. First fix to try:
   pack the compiled zImage with the base DTB extracted from the
   base boot image, changing one variable at a time.
2. **Defconfig drift.** The build used
   `goyawifi_android_defconfig` from the cloned tree; if the base
   beta3 kernel was built with a different config (cpuidle,
   GIC, or PXA power options), the same panic shape is plausible.
   Diff the generated `.config` against the base kernel's config
   if it can be extracted (`/proc/config.gz` on the base build).
3. **Emulation initcall.** `CONFIG_T110_ARMV8_EMULATION` registers
   undefined-instruction hooks at init. Nothing in the trace
   points at the hooks, and no Samsung library has run at 5.5 s,
   but a bad registration could corrupt trap handling. Test by
   building with the option off, everything else identical.
4. **Toolchain.** Least likely: the build deliberately used the
   base build's clang-r450784d plus GCC 4.9 binutils, the method
   the device tree notes prescribe.

Next: boot the re-packed base-kernel prototype to validate the
rest of the stack, then bisect the kernel with the three builds
above (base DTB, emulation off, config diff) before any release
claim. Extend emulation coverage (VFPv4 `vrint*`, half-float)
only as the instruction census demands (`docs/LIBRARIES.md`),
and profile: every emulated instruction costs an
undefined-instruction fault.

## Download-mode bootloop after verbose cmdline (2026-12-19)

After the integrated/verbose/AROMA install, the tablet looped
into Download mode. Byte comparison of the shipped boot image
against the base beta3 boot image: identical size (6,567,936),
identical kernel and Magisk ramdisk hashes, identical header
fields, offsets and image id. The only difference was the
verbose cmdline (`quiet` dropped, `loglevel=7`, cursor on).
No other boot-image difference exists to blame.

Fix: the verbose cmdline is abandoned. All variants are
re-packed with the base boot image byte-identical
(SHA-256 `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`).
Verbose logging stays in the bootlog capture service only.
Whether the cmdline alone caused the Download loop is not
proven; it is the only boot-image variable, so it is removed
first. If the loop persists with the byte-identical base boot,
the cause is elsewhere (recovery image, PARAM boot-mode flag,
or a stuck key) and must be bisected next.
