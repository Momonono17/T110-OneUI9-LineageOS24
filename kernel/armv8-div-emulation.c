/*
 * ARMv8 hardware-division emulation for Cortex-A9 (SM-T110).
 *
 * Samsung 32-bit libraries are compiled for ARMv8-class CPUs and
 * emit sdiv/udiv, which fault as undefined instructions on the
 * Cortex-A9. Following the model of the Galaxy S3 One UI port
 * (kernel emulation in the undefined-instruction handler), this
 * draft registers undef hooks that compute the division in
 * software and resume execution.
 *
 * Written for this project; not copied from the S3 port patch.
 * Credit and consult the S3 port authors before reusing their
 * code. Hook interface and instruction presentation verified
 * against the goyawifi-24.0 kernel tree (6cf086533) on
 * 2026-12-19; still not compiled, untested on hardware.
 *
 * Semantics follow the ARM architecture definition:
 *  - division by zero returns 0 (no trap);
 *  - INT_MIN / -1 wraps to INT_MIN.
 */
#include <linux/kernel.h>
#include <linux/init.h>
#include <linux/types.h>
#include <asm/traps.h>
#include <asm/ptrace.h>

/*
 * Thumb-2 encodings (32-bit, two halfwords):
 *   SDIV: 1111 1011 1001 Rn | 1111 Rd 1111 Rm
 *   UDIV: 1111 1011 1011 Rn | 1111 Rd 1111 Rm
 * Verified against the target tree: do_undefinstr() in
 * arch/arm/kernel/traps.c composes a wide Thumb instruction as
 * __opcode_thumb32_compose(first, second), i.e. the first
 * halfword in the high 16 bits (arch/arm/include/asm/opcodes.h).
 * Example: "sdiv r0, r1, r2" assembles to halfwords FB91 F0F2
 * and reaches the hook as 0xFB91F0F2. An earlier draft of this
 * file assumed the opposite order and its masks never matched.
 */
#define THUMB_SDIV_MASK	0xfff0f0f0
#define THUMB_SDIV_VAL	0xfb90f0f0
#define THUMB_UDIV_MASK	0xfff0f0f0
#define THUMB_UDIV_VAL	0xfbb0f0f0

/*
 * ARM-state encodings:
 *   SDIV: cond 0111 0001 Rd 1111 Rm 0001 Rn
 *   UDIV: cond 0111 0011 Rd 1111 Rm 0001 Rn
 * Condition field is masked out; the hook must still honor it
 * (see arm_div_hook: a failed condition is a no-op in hardware,
 * but the fault only fires when the instruction is reached, and
 * conditional execution state is in CPSR -- check cond against
 * regs->ARM_cpsr before emulating in the final version).
 */
#define ARM_SDIV_MASK	0x0ff0f0f0
#define ARM_SDIV_VAL	0x0710f010
#define ARM_UDIV_MASK	0x0ff0f0f0
#define ARM_UDIV_VAL	0x0730f010

static unsigned long *reg_ptr(struct pt_regs *regs, unsigned int reg)
{
	/* r0-r12 map directly; r13/r14/r15 need care and do not
	 * appear as Rd/Rn/Rm in compiler-generated division code.
	 * Reject them so the fault falls through to the normal
	 * undefined-instruction path instead of corrupting state.
	 */
	if (reg > 12)
		return NULL;
	return &regs->uregs[reg];
}

static int do_div_hook(struct pt_regs *regs, unsigned int instr,
		       bool is_signed, bool thumb)
{
	unsigned int rn, rd, rm;
	unsigned long *dst, *src_n, *src_m;

	if (thumb) {
		rn = (instr >> 16) & 0xf;
		rd = (instr >> 8) & 0xf;
		rm = instr & 0xf;
	} else {
		rd = (instr >> 16) & 0xf;
		rm = (instr >> 8) & 0xf;
		rn = instr & 0xf;
	}

	dst = reg_ptr(regs, rd);
	src_n = reg_ptr(regs, rn);
	src_m = reg_ptr(regs, rm);
	if (!dst || !src_n || !src_m)
		return 1; /* not handled: normal undef path */

	if (is_signed) {
		s32 n = (s32)*src_n;
		s32 m = (s32)*src_m;

		if (m == 0)
			*dst = 0;
		else if (n == INT_MIN && m == -1)
			*dst = (unsigned long)(s32)INT_MIN;
		else
			*dst = (unsigned long)(n / m);
	} else {
		u32 n = (u32)*src_n;
		u32 m = (u32)*src_m;

		*dst = m ? (n / m) : 0;
	}

	/* Advance past the emulated instruction: do_undefinstr()
	 * does not pre-advance PC, and existing hooks such as
	 * swp_emulate.c adjust regs->ARM_pc themselves. Both
	 * Thumb-2 and ARM-state division are 4 bytes here.
	 */
	regs->ARM_pc += 4;
	return 0;
}

static int thumb_sdiv_hook(struct pt_regs *regs, unsigned int instr)
{
	return do_div_hook(regs, instr, true, true);
}

static int thumb_udiv_hook(struct pt_regs *regs, unsigned int instr)
{
	return do_div_hook(regs, instr, false, true);
}

static int arm_sdiv_hook(struct pt_regs *regs, unsigned int instr)
{
	return do_div_hook(regs, instr, true, false);
}

static int arm_udiv_hook(struct pt_regs *regs, unsigned int instr)
{
	return do_div_hook(regs, instr, false, false);
}

static struct undef_hook thumb_sdiv = {
	.cpsr_mask	= PSR_T_BIT,
	.cpsr_val	= PSR_T_BIT,
	.instr_mask	= THUMB_SDIV_MASK,
	.instr_val	= THUMB_SDIV_VAL,
	.fn		= thumb_sdiv_hook,
};

static struct undef_hook thumb_udiv = {
	.cpsr_mask	= PSR_T_BIT,
	.cpsr_val	= PSR_T_BIT,
	.instr_mask	= THUMB_UDIV_MASK,
	.instr_val	= THUMB_UDIV_VAL,
	.fn		= thumb_udiv_hook,
};

static struct undef_hook arm_sdiv = {
	.cpsr_mask	= PSR_T_BIT,
	.cpsr_val	= 0,
	.instr_mask	= ARM_SDIV_MASK,
	.instr_val	= ARM_SDIV_VAL,
	.fn		= arm_sdiv_hook,
};

static struct undef_hook arm_udiv = {
	.cpsr_mask	= PSR_T_BIT,
	.cpsr_val	= 0,
	.instr_mask	= ARM_UDIV_MASK,
	.instr_val	= ARM_UDIV_VAL,
	.fn		= arm_udiv_hook,
};

static int __init t110_armv8_div_emu_init(void)
{
	register_undef_hook(&thumb_sdiv);
	register_undef_hook(&thumb_udiv);
	register_undef_hook(&arm_sdiv);
	register_undef_hook(&arm_udiv);
	pr_info("t110: ARMv8 sdiv/udiv emulation registered\n");
	return 0;
}
arch_initcall(t110_armv8_div_emu_init);
