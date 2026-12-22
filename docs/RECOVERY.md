# TWRP recovery for goyawifi (SM-T110)

Decision: stop fighting the LineageOS Recovery (no backup, no
image flashing, whole-file signature mandatory, AROMA touch axes
rotated) and move to TWRP, delivered as a flashable ZIP from the
current recovery. No PC, no Odin, no Heimdall needed for the
switch itself.

## What ships, honestly

The recovery image is **not compiled here**. It is the unmodified
TWRP 3.7.0 build published by the samsung-goya project, which
maintains a dedicated device tree for this exact tablet:

- Device tree: `samsung-goya/twrp_device_samsung_goyawifi`,
  manifest branch `twrp-11`, device tree commit
  `2e4b6927340710ccf24c11d89da1fef35c7ec4e9`.
- Kernel source: `samsung-goya/android_kernel_samsung_goyawifi`
  (Linux 4.19 LTS port, prebuilt zImage + DTB in the tree).
- Release: `twrp-goyawifi-16` (2026-11-22), asset
  `twrp-goyawifi.img`, 15,675,392 bytes, SHA-256
  `3b78111d9e3e598fdb60122952521156d1b5b495d4b5338198158282bc8aa926`,
  matching the digest published by GitHub.
- Credits: samsung-goya team. Their XDA thread documents the
  build, f2fs support and the sticky recovery flag below.

Rebuilding TWRP from the full `twrp-11` manifest just to rebrand
it was rejected: a multi-gigabyte manifest sync and a long build
to produce a binary that would then be *less* tested than the
upstream one, on the only tablet available. The image therefore
ships byte-identical to upstream, pinned by SHA-256 in
`scripts/pack-twrp.py` and fetched at pack time, never committed.

What this project adds is the delivery vehicle: a small
whole-file signed ZIP (build 6, see `docs/BUILDS.md`) flashable
from the current recovery, in the usual two signature variants
(project key for the re-keyed recovery, public AOSP testkey for
the base LineageOS Recovery). Its edify script checks
`ro.product.device == goyawifi`, writes the image to the
RECOVERY partition and touches nothing else: boot, system and
data are unchanged. It deliberately does not reboot (see the
sticky flag below).

## Verified image facts

Checked locally against the downloaded asset and the device
tree, not taken on faith:

- Android boot image v0, page size 2048, name `goyawifi`,
  kernel load address `0x10008000`, ramdisk `0x11000000` —
  same layout as the base LineageOS 24 boot/recovery images.
- Kernel 5,292,226 bytes (ARM zImage, Linux 4.19), ramdisk
  10,377,280 bytes (XZ cpio). Total 15,675,392 bytes, inside
  the 16 MiB RECOVERY partition (`mmcblk0p9`) with about
  1.1 MB to spare.
- Ramdisk contains the TWRP binary, `twres/portrait.xml`,
  French language file (`twres/languages/fr.xml`), f2fs/exFAT/
  NTFS support, crypto, repack tools, and the goyawifi init
  script creating the legacy by-name symlinks.
- Display/touch configuration from the device tree:
  `TW_THEME := portrait_mdpi`, `TW_ROTATION := 270`,
  `TARGET_RECOVERY_DEFAULT_ROTATION := ROTATION_LEFT`,
  brightness via `/sys/class/backlight/vx5b3d-backlight`.
  The 270-degree rotation matches the portrait panel; this is
  the same rotation the AROMA wizard needed, handled here by
  the recovery itself instead of a launcher hack.
- Default language is English; French is selectable in
  Settings and persists in `/data/media/TWRP/.twrps`.

## Partitions (verified table, mmcblk0)

| Partition | Device | Size | In TWRP |
| --- | --- | --- | --- |
| EFS | `mmcblk0p4` | 20 MiB | backup |
| PARAM | `mmcblk0p8` | 16 MiB | backup |
| RECOVERY | `mmcblk0p9` | 16 MiB | backup, flash image |
| KERNEL (boot) | `mmcblk0p10` | 16 MiB | backup, flash image |
| CACHE | `mmcblk0p14` | 344 MiB | backup, wipe |
| SYSTEM | `mmcblk0p15` | 1485 MiB | backup, wipe, flash image |
| USER (data) | `mmcblk0p16` | 5130 MiB | f2fs, backup, wipe |
| MicroSD | `mmcblk1p1` | card | storage, removable |
| USB OTG | `sda1` | device | storage, removable |

Note: `/system` is declared ext4 in the TWRP fstab while the
LineageOS 24 base mounts it as EROFS. File-level System backup
may therefore fail or be incomplete; use **System Image**
(raw `emmc` entry) for a faithful backup. Data is f2fs, which
this TWRP supports natively (older TWRP builds did not).

## Expected functions

- Backup/restore: Boot, Recovery, System Image, Data, Cache,
  EFS, Param, to internal storage, MicroSD or USB OTG.
- Install ZIPs (signature verification off by default, can be
  re-enabled in Settings) and flash `.img` to Boot/Recovery/
  System Image.
- Wipe: factory reset, advanced wipe, format data.
- Mount: MicroSD, USB OTG, MTP and ADB in recovery.
- AROMA installers run under TWRP's own framebuffer/touch
  handling; the wizard no longer depends on the LineageOS
  Recovery minui stack.

## The sticky recovery flag (Download loops)

Upstream documents a bootloader quirk on this tablet: rebooting
into recovery *from the OS* sets `PM822_REBOOT_RECOVERY` in the
PMIC, and S-BOOT treats it as sticky — the tablet then boots
only into recovery (or falls to Download) until
`PM822_BOOT_BY_RECOVERY_DONE` clears it. Entering recovery with
the hardware keys is not affected.

Rules that follow:

- Always enter recovery with **Volume Up + Home + Power** from
  a powered-off state.
- Never use "Reboot to recovery" (or download) from Android,
  Magisk, T110 Settings or an installer script on this tablet.
- Clearing, verified in the 4.19 kernel source
  (`drivers/mfd/88pm800.c`): a normal reboot writes
  `PM822_BOOT_BY_RECOVERY_DONE` (0x0c) to PMIC register 0xef
  in the reboot notifier. So after installing anything,
  choose **Reboot system now** in recovery once. Power off
  writes 0xa0 instead and does not clear the flag.
- The build 6 ZIP does not reboot at the end, on purpose.
- If trapped in Download: unplug USB, hold Power + Volume Down
  until the screen goes black, then immediately
  Volume Up + Home + Power.

This flag is also a prime suspect for the Download-mode loops
seen after recent builds, alongside the recovery image the
ROM installer used to flash at the end of installation. With
TWRP in place, ROM builds must stop flashing a recovery image
altogether.

Build 14 audit: this is not a TWRP-only parameter. The
build 6 TWRP kernel, base LineageOS Recovery kernel and
base boot kernel are all Linux 4.19.325, all enable
`CONFIG_MFD_88PM800=y`, all contain the 88PM822 reboot
notifier, and all appended DTBs contain
`marvell,88pm822`. Their cmdlines differ in console,
quiet/loglevel, framebuffer cursor, verified-boot state
and build variant, but none carries a PMIC parameter.
Neither recovery ramdisk has a PMIC-specific init action
or property override. The decisive parameter is the
reboot command reaching `pm822_reboot_notifier` in
`drivers/mfd/88pm800.c`: `recovery` writes 0x06,
`recovery_done` and a null command write 0x0c, and
`download`/`bootloader` write 0x1e to register 0xef.
Build 14's wizard therefore sends explicit
`recovery_done` through `LINUX_REBOOT_CMD_RESTART2`,
with `RB_AUTOBOOT` only as a reported fallback, and no
second shell reboot races it. The flag is still not
cleared merely by entering TWRP or starting the wizard:
that reboot must actually run. Power off, force-key
exit, kernel panic/emergency restart, or another
software reboot to recovery can leave or set the sticky
state again.

## Installing build 6 (no PC)

1. Copy the build 6 ZIP matching the currently installed
   recovery to the MicroSD card (project-key variant for the
   re-keyed recovery, `-losrecovery` variant for the base
   LineageOS Recovery).
2. Power off. Enter recovery with Volume Up + Home + Power.
3. Apply update, choose the ZIP from the SD card. Signature
   verification takes about 100 seconds on this hardware;
   the write itself is a few seconds.
4. When it finishes, choose Reboot system now once (normal
   reboot; this writes `PM822_BOOT_BY_RECOVERY_DONE` and
   clears any sticky flag). Do not power off first, and do
   not reboot to recovery from any software menu.
5. Power off, then enter recovery again with
   Volume Up + Home + Power: TWRP should appear, portrait,
   touch aligned.
6. First thing in TWRP: Backup Boot + Recovery + System Image
   + Data + EFS to the MicroSD card, before flashing anything
   else. That backup is the rescue path that never existed
   under LineageOS Recovery.

If TWRP does not appear and the tablet falls back to Download,
nothing is lost: boot, system and data were not touched, and
the previous recovery ZIP or a stock firmware via Odin/Heimdall
remains the fallback. That fallback does need a PC.

## Risks, honestly

- This exact image has not yet booted on the test tablet in
  this project; upstream reports it working on SM-T110 and
  users confirm Odin installs, but first launch here is still
  a first launch.
- The ZIP write path (`package_extract_file` to
  `/dev/block/mmcblk0p9` from LineageOS Recovery) is the same
  mechanism the ROM installer already used for the re-keyed
  recovery, but with a larger image (15.7 MB vs 12.5 MB).
- TWRP does not verify ZIP signatures by default: convenience
  and risk in one. Keep the SD card trusted.
- Encrypted data: crypto support is compiled in, but the
  LineageOS 24 base data setup has not been tested against
  TWRP decryption. If Data cannot be decrypted/mounted, back
  up what is reachable and report before wiping anything.

## Build 17: PM822-fixed recovery, Note 7 style menu

Build 17 (2026-12-21, recovery only, untested on hardware)
is the project recovery: the pinned upstream samsung-goya
TWRP 3.7.0 image with a patched ramdisk, packed by
`scripts/pack-recovery.py`. Recompiling TWRP from the full
twrp-11 manifest was rejected again: a multi-gigabyte sync
and a long build for a binary less tested than upstream on
the only tablet available, while the fix fits TWRP's own
reboot hooks. The kernel, TWRP binary, init and fstab are
byte-identical to upstream; the image is 15,720,448 bytes
(SHA-256
`75621de8054f324ca106c2c90ecb44d9330408e7e164574b0a42627faafb2cf7`),
name `goyawifi`, inside the 16 MiB RECOVERY partition with
1,056,768 bytes to spare.

How the PM822 fix works, verified in the upstream binary:
`TWFunc::tw_reboot` runs `/system/bin/reboot<target>.sh`
(and `poweroff.sh`) through `check_and_run_script` before
setting `sys.powerctl` itself. Build 17 installs
`recovery/reboot-guard.sh` under every reboot hook name
(system, recovery, bootloader, download, edl). The guard
syncs, requests `sys.powerctl reboot,recovery_done` — the
explicit command whose kernel notifier writes 0x0c to PMIC
register 0xef and clears the sticky flag — then holds the
caller while init shuts down, so TWRP's own later
`sys.powerctl` value arrives after shutdown has begun and
is ignored. A programmatic reboot to recovery/download
(OpenRecoveryScript, adb, theme action) is therefore
redirected to the system instead of setting the flag
(0x06/0x1e). `poweroff.sh` only syncs: Power Off keeps its
plain meaning and still does not clear the flag, so leaving
recovery through Reboot > System stays the rule.
`/system/bin/reboot` is replaced by
`recovery/reboot-command.sh`: a plain reboot goes to the
system with `recovery_done`; software reboot to recovery,
download, bootloader, fastboot or edl is refused with an
explanation. Recovery entry remains hardware keys only.

Menu design, Galaxy Note 7 style: deep navy background,
iris accent, one rounded tile per option with its own
colored icon badge — Install, Wipe, Backup, Restore, Mount,
Settings, Advanced, Reboot on the main page, System first
(the default) and Power Off on the reboot page, which no
longer offers Recovery, Bootloader, Download, Fastboot or
EDL. Backup, restore, ZIP install, image flashing and the
portrait theme are kept. The recovery is English only:
every non-English language file is removed from the
ramdisk, so no other language can be selected and a saved
non-English setting falls back to English. Every icon
glyph is Material Icons by
Google under the Apache License 2.0, fetched from the
Internet at pack time from a pinned commit and verified by
SHA-256; the tiles are drawn by the pack script. No Samsung
asset and no generated image is used. Sources, license and
credits are in `recovery/README.md`.

Installing build 18 (no PC): copy the ZIP to the MicroSD
card, enter the current recovery with Volume Up + Home +
Power, install the ZIP (it writes only the RECOVERY
partition), then choose Reboot, then System, once — do not
power off first, that reboot clears the sticky flag.
Afterwards enter recovery with the hardware keys: first
expected sign is the navy Note 7 style menu with one icon
per option, and a Reboot page offering System and Power
Off only. Keep the tablet plugged in while testing.

Risks, honestly: build 18 has not booted on hardware yet.
The hook mechanism and the theme syntax are upstream TWRP
features and the ramdisk diff against upstream is limited
to the documented entries, but the first launch is still a
first launch. If the menu does not appear, boot, system and
data were not touched; the build 6 TWRP ZIP or a stock
firmware via Odin/Heimdall remains the fallback, and that
fallback needs a PC. The redirect also means any script
asking this recovery to reboot to recovery or download
lands in the system instead — intended here, surprising
anywhere else.

## Build 19: home-made recovery, no third-party recovery

Build 18 is superseded. Build 19 is a home-made graphical
recovery written for this project
(`recovery/t110-recovery.c`, static ARM32, no libc, raw
syscalls), installed as `/system/bin/recovery` in the base
LineageOS 24 recovery ramdisk. The ramdisk base only
provides init, toybox and filesystem tools; the recovery
binary, splash and menu are project code. No third-party
recovery binary or branding is included: the pack script
sweeps every ramdisk entry, the finished image and the ZIP
for third-party recovery names and fails on any hit, and
the base splash artwork (`res/images/*`, 46 files) is
removed. English only, no French UI string in any file
this project authors.

- Splash: deep navy, iris icon badge, "T110 RECOVERY"
  from the first frame. Portrait 600x1024 logical canvas
  rotated into the 1024x600 framebuffer, every virtual
  page drawn, waiting screens redrawn every 400 ms,
  exclusive input grab, touch plus Volume/Power/Home,
  orientation check first, log at
  `/tmp/t110-recovery.log`, text fallback with a
  Volume-down reboot exit if the framebuffer fails.
- Menu: Note 7 style deep navy tiles, one Material Icons
  glyph per option (Install, Wipe, Backup, Restore,
  Mount, Settings, Advanced, Reboot). Icons: Material
  Icons by Google, Apache License 2.0, pinned commit and
  font SHA-256 in `recovery/README.md`, rendered by
  `scripts/make-recovery-icons.py`. No Samsung asset, no
  generated image.
- Install: ZIP from SD card or internal storage. The
  signer certificate inside the ZIP must pin to the
  project key or the public AOSP testkey, the whole-ZIP
  SHA-256 is shown, and confirmation is required.
  Honest limit: this is certificate pinning plus
  fingerprint confirmation, not a full PKCS7 whole-file
  verification. The ZIP `update-binary` must be a stored
  entry, as in this project's packages.
- Wipe: cache format, data wipe keeping internal
  storage, full data format. Backup/restore: raw images
  of KERNEL, RECOVERY, SYSTEM, EFS and CACHE on the SD
  card (`t110-backup/`, with SHA256SUMS on backup).
  Mount toggles for SD, data and cache. Settings:
  orientation flip, brightness, about. Advanced: log
  view, ADB start, orientation flip.
- PM822 guard: reboot targets are System and Power Off
  only. System is sent as `recovery_done`, clearing the
  sticky flag; `/system/bin/reboot` refuses every other
  target. Recovery entry stays hardware keys only.
- Image 12,107,776 bytes, SHA-256
  `c8da599f3a676fb395dfc61f5caf672e2de7be02bc3094ca14cc0aec76266321`,
  name `goyawifi`, kernel byte-identical to the pinned
  base recovery image, 475,136 bytes spare in the
  12 MiB RECOVERY partition. Packed by
  `scripts/pack-home-recovery.py`, binary built by
  `scripts/build-t110-recovery.sh`. Untested on hardware:
  first boot risk is a black screen or dead touch, with
  ADB and the Volume-down text-fallback exit as rescue,
  and boot/system/data untouched by the ZIP.
