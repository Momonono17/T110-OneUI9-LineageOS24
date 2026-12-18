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

Draft, not yet applied or compiled against the 1Jesper1
`goyawifi-24.0` kernel tree, and untested: no SM-T110 is available.
Before integration:

1. Confirm the hook interface and `pt_regs` layout in the exact
   kernel tree (4.19-based) and adapt includes/config
   (`CONFIG_ARM_UNWIND` is unrelated; a Kconfig option such as
   `CONFIG_T110_ARMV8_EMULATION` should gate this).
2. Decide placement: built-in under `arch/arm/kernel/` (e.g.
   `armv8-emu.c` + Makefile entry), initialized from an
   `arch_initcall`, never a loadable module — emulation must exist
   before any Samsung library runs.
3. Extend coverage only as the instruction census demands
   (`docs/LIBRARIES.md`): VFPv4 rounding (`vrint*`) and half-float
   conversion are candidates, but each added instruction is a
   correctness and performance liability.
4. Measure: every emulated instruction costs an undefined-
   instruction fault. Occasional division is fine; a hot loop is
   not. Libraries are integrated one by one and profiled.
