#!/bin/sh
# Build the home-made graphical installer: static 32-bit
# ARM ELF, no libc, raw syscalls
# (installer/t110-wizard.c). Installed in the ZIP as
# update-binary. Build 11 replaces the AROMA-Next engine
# with this wizard after builds 1-10 kept rendering
# inverted on goyawifi despite every touch_rot config
# flip; see docs/BUILDS.md and docs/INSTALLER.md.
#
# Usage: build-t110-wizard.sh <clang-bin-dir> <out>
set -eu
BIN_DIR="$1"
OUT="$2"
SRC="$(dirname "$0")/../installer/t110-wizard.c"
"$BIN_DIR/clang" --target=armv7a-linux-androideabi \
    -marm -Os -nostdlib -static \
    -fno-builtin -fno-stack-protector \
    -fuse-ld="$BIN_DIR/ld.lld" \
    -Wl,-e,_start -o "$OUT" "$SRC"
