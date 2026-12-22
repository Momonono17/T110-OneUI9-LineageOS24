#!/bin/sh
# Build the home-made graphical recovery: static 32-bit
# ARM ELF, no libc, raw syscalls
# (recovery/t110-recovery.c). Installed in the ramdisk as
# /system/bin/recovery. Build 19 replaces the patched
# third-party recovery of builds 17-18 with this binary:
# no third-party recovery code or branding, English only,
# Note 7 style icon menu, PM822-safe reboot targets.
#
# Usage: build-t110-recovery.sh <clang-bin-dir> <out>
set -eu
BIN_DIR="$1"
OUT="$2"
SRC="$(dirname "$0")/../recovery/t110-recovery.c"
"$BIN_DIR/clang" --target=armv7a-linux-androideabi \
    -marm -Os -nostdlib -static \
    -fno-builtin -fno-stack-protector \
    -fuse-ld="$BIN_DIR/ld.lld" \
    -Wl,-e,_start -o "$OUT" "$SRC"
