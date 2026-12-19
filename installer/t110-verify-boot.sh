#!/system/bin/sh
# Verify the boot image actually written to KERNEL.
#
# Build 9 audit: boot.img in the ZIP is byte-identical to
# the base beta3 boot image (SHA-256 below), and the
# installer writes it with the exact same Edify call the
# base OTA uses:
#   package_extract_file("boot.img", "/dev/block/by-name/KERNEL")
# whose return value Edify ignores. So the one thing
# never proven on hardware is that the bytes on the
# partition match the bytes in the ZIP. This script reads
# back exactly the image size and compares SHA-256; the
# updater aborts if they differ, instead of rebooting
# into a Download loop with no explanation.
#
# Image: 6,567,936 bytes = 3207 x 2048. Any tail of an
# older, larger image beyond that is ignored by the
# bootloader, which reads the header sizes; the base OTA
# leaves the same tail.
EXPECTED=7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2
SIZE_BLOCKS=3207
PART=/dev/block/by-name/KERNEL
[ -e "$PART" ] || PART=/dev/block/mmcblk0p10

DD=$(command -v dd || echo /system/bin/dd)
SHA=$(command -v sha256sum || echo /system/bin/sha256sum)
[ -x "$DD" ] || DD=/sbin/dd
[ -x "$SHA" ] || SHA=/sbin/sha256sum

GOT=$("$DD" if="$PART" bs=2048 count=$SIZE_BLOCKS 2>/dev/null | "$SHA")
GOT=${GOT%% *}
echo "boot partition readback sha256: $GOT"
echo "boot image expected   sha256: $EXPECTED"
if [ "$GOT" = "$EXPECTED" ]; then
    echo "boot partition verified: byte-identical to base"
    exit 0
fi
echo "boot partition MISMATCH: written bytes differ"
exit 1
