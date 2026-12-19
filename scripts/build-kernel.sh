#!/usr/bin/env bash
# Build the SM-T110 (goyawifi) kernel with ARMv8 division emulation.
#
# What this does:
#   1. Clones (or reuses) the 1Jesper1 kernel tree, branch goyawifi-24.0.
#   2. Installs kernel/armv8-div-emulation.c into arch/arm/kernel/ and
#      wires it up behind CONFIG_T110_ARMV8_EMULATION (Makefile + Kconfig).
#   3. Configures with the goyawifi defconfig found in the tree.
#   4. Builds zImage (and dtbs when the tree provides them) into out/.
#   5. Optionally packs boot.img when mkbootimg and a ramdisk are given.
#
# Verified build method (2026-12-19): clang-r450784d (Android 13
# prebuilt, the compiler the base build uses; newer clang builds a
# kernel that hangs at boot) plus the arm-linux-androideabi-4.9 GCC
# binutils (ld.bfd, as, ar...), LLVM_IAS=0, LT02_XZ=/usr/bin/xz and
# goyawifi_android_defconfig. Host needs bison, flex, bc, m4, xz.
# Set CLANG_BIN to that clang and CROSS_COMPILE to the GCC prefix.
#
# Environment variables:
#   CLANG_BIN       Path to clang-r450784d clang. When set, the build
#                   uses CC=$CLANG_BIN with GCC binutils from
#                   CROSS_COMPILE (ld.bfd etc.), as the base does.
#   KERNEL_DIR      Existing kernel checkout to reuse.
#                   Default: <repo>/../src/android_kernel_samsung_lt02wifi_goyawifi
#                   (cloned there if missing).
#   OUT_DIR         Output directory. Default: <repo>/out
#   CROSS_COMPILE   Toolchain prefix, e.g. arm-linux-androideabi- or
#                   /path/to/toolchain/bin/arm-linux-gnueabihf-.
#                   Required unless TOOLCHAIN_URL is set.
#   TOOLCHAIN_URL   Optional pinned toolchain tarball URL to download.
#   TOOLCHAIN_SHA256  SHA-256 of that tarball. Required with TOOLCHAIN_URL;
#                   the build fails on mismatch. Never fetch "latest".
#   DEFCONFIG       Defconfig name override. Default: auto-detect.
#   JOBS            Parallel jobs. Default: nproc.
#   RAMDISK         Optional ramdisk image; with mkbootimg on PATH this
#                   also produces out/boot.img.
#   MKBOOTIMG_ARGS  Extra mkbootimg arguments (base, pagesize, cmdline...).
#
# Usage:
#   scripts/build-kernel.sh           full build
#   scripts/build-kernel.sh --check   verify prerequisites only, no build
#
# This script never fakes success: any missing prerequisite, failed
# clone, failed patch step, or failed compile exits non-zero with a
# clear message. A built zImage is still UNTESTED until a real SM-T110
# boots it; there is currently no tablet available for testing.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KERNEL_REPO="https://github.com/1Jesper1/android_kernel_samsung_lt02wifi_goyawifi.git"
KERNEL_BRANCH="goyawifi-24.0"
KERNEL_DIR="${KERNEL_DIR:-$REPO_DIR/../src/android_kernel_samsung_lt02wifi_goyawifi}"
OUT_DIR="${OUT_DIR:-$REPO_DIR/out}"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 4)}"
EMU_SRC="$REPO_DIR/kernel/armv8-div-emulation.c"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

die() { echo "error: $*" >&2; exit 1; }
info() { echo "==> $*"; }

# --- prerequisites -----------------------------------------------------
command -v git >/dev/null 2>&1 || die "git not found on PATH"
command -v make >/dev/null 2>&1 || die "make not found on PATH"
[ -f "$EMU_SRC" ] || die "emulation source missing: $EMU_SRC"

# --- toolchain ---------------------------------------------------------
setup_toolchain() {
    if [ -n "${CROSS_COMPILE:-}" ]; then
        if [ -n "${CLANG_BIN:-}" ]; then
            [ -x "$CLANG_BIN" ] || die "CLANG_BIN not executable: $CLANG_BIN"
            [ -x "${CROSS_COMPILE}ld.bfd" ] \
                || die "GCC binutils not found at ${CROSS_COMPILE}ld.bfd"
        else
            command -v "${CROSS_COMPILE}gcc" >/dev/null 2>&1 \
                || die "CROSS_COMPILE set to '$CROSS_COMPILE' but ${CROSS_COMPILE}gcc not found"
        fi
        return
    fi
    if [ -n "${TOOLCHAIN_URL:-}" ]; then
        [ -n "${TOOLCHAIN_SHA256:-}" ] \
            || die "TOOLCHAIN_URL set without TOOLCHAIN_SHA256; downloads must be pinned"
        local tc_dir="$OUT_DIR/toolchain"
        local tarball="$OUT_DIR/toolchain.tarball"
        mkdir -p "$OUT_DIR"
        if [ ! -d "$tc_dir" ]; then
            info "downloading pinned toolchain"
            curl -fL --retry 3 -o "$tarball" "$TOOLCHAIN_URL" \
                || die "toolchain download failed: $TOOLCHAIN_URL"
            echo "$TOOLCHAIN_SHA256  $tarball" | sha256sum -c - \
                || die "toolchain SHA-256 mismatch; refusing to use it"
            mkdir -p "$tc_dir"
            tar -xf "$tarball" -C "$tc_dir" --strip-components=1 \
                || die "toolchain extraction failed"
        fi
        local gcc
        gcc="$(find "$tc_dir" -maxdepth 3 -name '*-gcc' -type f | head -n1)"
        [ -n "$gcc" ] || die "no *-gcc found in downloaded toolchain"
        CROSS_COMPILE="${gcc%gcc}"
        info "using downloaded toolchain: $CROSS_COMPILE"
        return
    fi
    # Last resort: a system ARM cross compiler.
    local cand
    for cand in arm-linux-androideabi- arm-linux-gnueabihf- arm-none-eabi-; do
        if command -v "${cand}gcc" >/dev/null 2>&1; then
            CROSS_COMPILE="$cand"
            info "using system toolchain: $CROSS_COMPILE"
            return
        fi
    done
    die "no ARM 32-bit toolchain found. Set CROSS_COMPILE to your toolchain prefix, or TOOLCHAIN_URL + TOOLCHAIN_SHA256 for a pinned download."
}

# --- kernel tree -------------------------------------------------------
ensure_kernel_tree() {
    if [ -f "$KERNEL_DIR/Makefile" ] && [ -d "$KERNEL_DIR/arch/arm" ]; then
        info "reusing kernel tree: $KERNEL_DIR"
        return
    fi
    if [ -e "$KERNEL_DIR" ] && [ -n "$(ls -A "$KERNEL_DIR" 2>/dev/null)" ]; then
        die "KERNEL_DIR exists but is not a complete kernel tree: $KERNEL_DIR (incomplete clone? remove it or point KERNEL_DIR elsewhere)"
    fi
    info "cloning $KERNEL_REPO (branch $KERNEL_BRANCH)"
    mkdir -p "$(dirname "$KERNEL_DIR")"
    git clone --depth 1 --branch "$KERNEL_BRANCH" "$KERNEL_REPO" "$KERNEL_DIR" \
        || die "kernel clone failed"
    [ -f "$KERNEL_DIR/Makefile" ] || die "clone finished but no Makefile in $KERNEL_DIR"
}

# --- emulation patch ---------------------------------------------------
apply_emulation() {
    local dst="$KERNEL_DIR/arch/arm/kernel/armv8-div-emulation.c"
    local makefile="$KERNEL_DIR/arch/arm/kernel/Makefile"
    local kconfig="$KERNEL_DIR/arch/arm/Kconfig"
    [ -f "$makefile" ] || die "missing $makefile; unexpected kernel tree layout"
    [ -f "$kconfig" ] || die "missing $kconfig; unexpected kernel tree layout"

    cp "$EMU_SRC" "$dst"
    info "installed emulation source: arch/arm/kernel/armv8-div-emulation.c"

    if ! grep -q 'CONFIG_T110_ARMV8_EMULATION' "$makefile"; then
        echo 'obj-$(CONFIG_T110_ARMV8_EMULATION) += armv8-div-emulation.o' >> "$makefile"
        info "Makefile entry added"
    fi
    if ! grep -q 'config T110_ARMV8_EMULATION' "$kconfig"; then
        cat >> "$kconfig" <<'EOF'

config T110_ARMV8_EMULATION
	bool "Emulate ARMv8 sdiv/udiv on Cortex-A9 (SM-T110)"
	default y
	help
	  Samsung 32-bit libraries compiled for ARMv8-class CPUs emit
	  hardware division instructions that fault on the Cortex-A9.
	  This registers undefined-instruction hooks that compute
	  sdiv/udiv in software. Modeled on the Galaxy S3 One UI port;
	  see kernel/README.md in the T110-OneUI9-LineageOS24 repo.
EOF
        info "Kconfig entry added"
    fi
}

# --- defconfig ---------------------------------------------------------
pick_defconfig() {
    if [ -n "${DEFCONFIG:-}" ]; then
        [ -f "$KERNEL_DIR/arch/arm/configs/$DEFCONFIG" ] \
            || die "DEFCONFIG '$DEFCONFIG' not found in arch/arm/configs/"
        echo "$DEFCONFIG"
        return
    fi
    local cand
    for cand in goyawifi_android_defconfig goyawifi_defconfig lt02wifi_defconfig \
                lineageos_goyawifi_defconfig goya_defconfig \
                pxa986_defconfig mmp_defconfig; do
        if [ -f "$KERNEL_DIR/arch/arm/configs/$cand" ]; then
            echo "$cand"
            return
        fi
    done
    # Fall back to any config whose name mentions the device family.
    cand="$(ls "$KERNEL_DIR/arch/arm/configs" 2>/dev/null \
        | grep -iE 'goya|lt02' | head -n1 || true)"
    if [ -n "$cand" ]; then
        echo "$cand"
        return
    fi
    echo "error: no goyawifi defconfig found in arch/arm/configs/." >&2
    echo "Available configs matching goya/lt02/pxa/mmp:" >&2
    ls "$KERNEL_DIR/arch/arm/configs" 2>/dev/null \
        | grep -iE 'goya|lt02|pxa|mmp' >&2 || echo "  (none)" >&2
    echo "Set DEFCONFIG=<name> explicitly once the right one is known." >&2
    exit 1
}

# --- main --------------------------------------------------------------
setup_toolchain
ensure_kernel_tree

if [ "$CHECK_ONLY" = "1" ]; then
    DEFCONFIG="$(pick_defconfig)"
    info "prerequisites OK"
    info "kernel tree : $KERNEL_DIR"
    info "toolchain   : ${CROSS_COMPILE}gcc"
    info "defconfig   : $DEFCONFIG"
    info "emulation   : $EMU_SRC"
    exit 0
fi

apply_emulation
DEFCONFIG="$(pick_defconfig)"
mkdir -p "$OUT_DIR"
BUILD_DIR="$OUT_DIR/kernel-build"
mkdir -p "$BUILD_DIR"

MAKE_FLAGS="ARCH=arm CROSS_COMPILE=$CROSS_COMPILE"
if [ -n "${CLANG_BIN:-}" ]; then
    MAKE_FLAGS="$MAKE_FLAGS CC=$CLANG_BIN LLVM_IAS=0 LD=${CROSS_COMPILE}ld.bfd AR=${CROSS_COMPILE}ar NM=${CROSS_COMPILE}nm OBJCOPY=${CROSS_COMPILE}objcopy OBJDUMP=${CROSS_COMPILE}objdump STRIP=${CROSS_COMPILE}strip LT02_XZ=/usr/bin/xz"
fi
info "configuring: $DEFCONFIG"
# shellcheck disable=SC2086
make -C "$KERNEL_DIR" O="$BUILD_DIR" $MAKE_FLAGS "$DEFCONFIG" \
    || die "defconfig step failed"

# Make sure emulation is actually enabled in the generated config.
if ! grep -q '^CONFIG_T110_ARMV8_EMULATION=y' "$BUILD_DIR/.config"; then
    info "enabling CONFIG_T110_ARMV8_EMULATION"
    "$KERNEL_DIR/scripts/config" --file "$BUILD_DIR/.config" \
        -e T110_ARMV8_EMULATION \
        || die "scripts/config failed to enable emulation"
    # shellcheck disable=SC2086
    make -C "$KERNEL_DIR" O="$BUILD_DIR" $MAKE_FLAGS olddefconfig \
        || die "olddefconfig failed"
    grep -q '^CONFIG_T110_ARMV8_EMULATION=y' "$BUILD_DIR/.config" \
        || die "CONFIG_T110_ARMV8_EMULATION still not enabled; check Kconfig dependencies"
fi

info "building zImage with $JOBS jobs (this takes a while)"
# shellcheck disable=SC2086
make -C "$KERNEL_DIR" O="$BUILD_DIR" $MAKE_FLAGS -j"$JOBS" zImage dtbs \
    || die "kernel build failed"

ZIMAGE="$BUILD_DIR/arch/arm/boot/zImage"
[ -f "$ZIMAGE" ] || die "build reported success but zImage missing: $ZIMAGE"
cp "$ZIMAGE" "$OUT_DIR/zImage"
info "zImage: $OUT_DIR/zImage ($(stat -c%s "$OUT_DIR/zImage") bytes)"

# Device trees, when the tree builds them.
if true; then
    find "$BUILD_DIR/arch/arm/boot/dts" -name '*.dtb' \
        -exec cp {} "$OUT_DIR/" \; 2>/dev/null || true
    info "dtbs copied to $OUT_DIR (if any were built)"
else
    info "no dtbs target result; continuing with zImage only"
fi

# Optional boot.img packing. Never invented: needs a real ramdisk and
# the board parameters of the base build.
if [ -n "${RAMDISK:-}" ]; then
    [ -f "$RAMDISK" ] || die "RAMDISK set but file missing: $RAMDISK"
    command -v mkbootimg >/dev/null 2>&1 \
        || die "RAMDISK set but mkbootimg not found on PATH"
    [ -n "${MKBOOTIMG_ARGS:-}" ] \
        || die "RAMDISK set but MKBOOTIMG_ARGS empty; base/pagesize/cmdline must come from the base build, not be guessed"
    # shellcheck disable=SC2086
    mkbootimg --kernel "$OUT_DIR/zImage" --ramdisk "$RAMDISK" \
        $MKBOOTIMG_ARGS --output "$OUT_DIR/boot.img" \
        || die "mkbootimg failed"
    info "boot.img: $OUT_DIR/boot.img"
else
    info "RAMDISK not set: skipping boot.img (zImage only)"
fi

info "done. Reminder: this kernel is UNTESTED until a real SM-T110 boots it."
