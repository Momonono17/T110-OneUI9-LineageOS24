#!/bin/sh
# Build the AROMA launcher: static 32-bit ARM ELF,
# no libc, raw syscalls (installer/aroma-launcher.c).
# Installed in the ZIP as update-binary; it writes the
# portrait orientation config, extracts the AROMA-Next
# engine from the ZIP itself and execs it. A shell
# script cannot do this job: the base recovery ramdisk
# ships /system/bin/unzip as a symlink to ziptool, which
# is not present, so script extraction fails (status 1,
# real-hardware test 2026-12-19).
#
# Usage: build-aroma-launcher.sh <clang-bin-dir> <out>
#   clang-bin-dir holds clang and ld.lld (the AOSP
#   clang-r450784d used for the kernel build; no sysroot
#   or libc is used).
set -eu
BIN_DIR="$1"
OUT="$2"
SRC="$(dirname "$0")/../installer/aroma-launcher.c"
"$BIN_DIR/clang" --target=armv7a-linux-androideabi \
    -marm -Os -nostdlib -static \
    -fno-builtin -fno-stack-protector \
    -fuse-ld="$BIN_DIR/ld.lld" \
    -Wl,-e,_start -o "$OUT" "$SRC"
