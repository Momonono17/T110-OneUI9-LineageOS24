# Graphical installer (AROMA)

Request: a touch graphical installer in recovery, AROMA style,
asking for Wi-Fi SSID and password during installation so the
first boot and the early ADB-over-Wi-Fi debug come up online.

## Built: AROMA variant, text variant kept as rescue

The AROMA variant is now built by `scripts/pack-aroma.py` on
top of the integrated-system text-installer ZIP (base kernel,
verbose boot log, no Magisk module). Only the installer
front-end changes; the text variants stay untouched as the
fallback if the graphical engine shows nothing.

Classic AROMA structure, exactly:

- `META-INF/com/google/android/update-binary` — static
  32-bit ARM ELF launcher (`installer/aroma-launcher.c`,
  built by `scripts/build-aroma-launcher.sh`, no libc, raw
  syscalls): fixes the wizard orientation to portrait,
  extracts the engine below from the ZIP itself and execs
  it. No shell, no external tools.
- `META-INF/com/google/android/update-binary-engine` —
  AROMA-Next engine, armeabi-v7a static binary, fetched at
  build time from the official
  `Miustone/AROMA-Next-Installer` release (V26.12-RC7) and
  pinned by SHA-256 in the pack script. Never committed to
  this repository.
- `META-INF/com/google/android/update-binary-installer` — the
  real ROM update-binary (Edify interpreter) from the
  text-installer ZIP. The engine runs it from `install()`
  with the same arguments recovery passed in, so adb sideload
  and SD-card installs both keep working.
- `META-INF/com/google/android/updater-script` — Edify script
  reading the choices in `/tmp/aroma/*.prop`, applying them
  through `install/bin/t110-aroma-apply.sh` (data wipe keeping
  internal storage, Wi-Fi provisioning config), then flashing
  system and boot. Build 7 ships no `recovery.img` and does
  not write RECOVERY, PARAM, /misc or BCB; the installed
  recovery is kept. ROM builds must not flash a recovery
  image again (recovery switch is build 6 TWRP,
  `docs/RECOVERY.md`).
- `META-INF/com/google/android/aroma-config` — the wizard
  (`installer/aroma-config` in this repository): language
  French/English, welcome, install mode, data wipe choice,
  Wi-Fi SSID and password input, wipe confirmation, review
  (SSID only, never the password), install progress, done.
  Validated with the official ANI config linter.
- `META-INF/com/google/android/aroma/...` — Note 7 theme
  (`installer/themes/note7/theme.prop`, plain colours, no
  artwork), Roboto font and fr/en language files from the
  official ANI template ZIP, pinned by SHA-256, Apache 2.0.

Two whole-file signed variants with byte-identical signed
regions, as before: our key for our re-keyed recovery, public
AOSP testkey for the base LineageOS Recovery (no authenticity
guarantee). LineageOS Recovery verifies the whole-file
signature before executing `update-binary`, whichever engine
that is.

Real-hardware test, 2026-12-19: **the installer screen
works** on goyawifi in LineageOS Recovery, French Note 7
wizard rendered in landscape, but **touch worked badly**:
scrolling and changing options in the long choices form was
not usable. The panel is natively 1024x600 landscape while
the touch axes report in the panel's portrait frame, so taps
and drags land rotated against the drawn UI. The classic
AROMA `calibrate()` / `calibrate_matrix()` calls are no-ops
in the ANI engine (commented out in `aui_props.c`) and the
engine's `touch_swap_xy` flag is never set, so there is no
config-side calibration to apply. What the engine does
support is full display+touch rotation, cycled live by
holding **Volume+ and Volume- together for 3 seconds**
(persisted in `.aroma-next.conf`), plus hardware-key
navigation in every screen: **Volume up/down move,
Power or Home confirms**.

Fixes applied after that test:

- The choices form is split into one group per screen
  (mode, data, extras), each fitting the panel without
  scrolling. Choices land in
  `/tmp/aroma/install-mode.prop`, `install-wipe.prop` and
  `install-extra.prop`.
- Data wipe is now the default selection, matching the
  intended clean install.
- **Orientation is fixed by default, no button combo.**
  The wizard stayed in landscape: ANI has no aroma-config
  key for the initial rotation, the compiled-in default
  is 0 degrees (native 1024x600 landscape), and only the
  persisted `.aroma-next.conf` or the Volume+ + Volume-
  combo changes it, and the compiled-in default lives in
  BSS so there is no clean byte patch. Instead
  `update-binary` is now a small launcher: before starting
  the engine it writes `touch_rot=270` into the first
  `.aroma-next.conf` candidate the engine loads
  (`/sdcard/`, then `/data/media/0/`, then `/data/adb/`),
  preserving other preferences and dropping any stale
  `touch_rot` line, then extracts and execs the pinned
  official engine shipped as `update-binary-engine`
  (official SHA-256 unchanged). The wizard therefore
  starts upright in logical 600x1024 portrait with the
  home button at the bottom, display and touch rotated
  together by the engine, no button combo. If engine
  extraction fails, the launcher falls back to the text
  installer. The welcome screen no longer asks for any
  rotation manipulation.
  This fixed-orientation build still needs its first
  real-hardware launch to confirm the portrait direction
  on the panel.
- **Status 1 after signature verification, fixed.**
  Real-hardware test, 2026-12-19: the fixed-orientation
  ZIP installed from SD card verified fine ("Update
  package verification took 102.4 s (result 0)"), then
  "Installing update..." immediately failed with "Error
  in /sideload/package.zip (status 1)", installation
  aborted, no wizard. The launcher was then a
  `/system/bin/sh` script extracting the engine with
  `unzip`. The shebang was not the problem: the base
  recovery ramdisk does ship `/system/bin/sh`. The
  extraction tool was: the ramdisk's `/system/bin/unzip`
  is a symlink to `ziptool`, and `ziptool` is not shipped
  in the ramdisk (verified by listing the ramdisk cpio),
  so engine and fallback extraction both failed and the
  script exited 1. The launcher is now a static 32-bit
  ARM ELF with no libc (`installer/aroma-launcher.c`,
  raw syscalls, built by
  `scripts/build-aroma-launcher.sh`): it writes the
  orientation config, parses the ZIP central directory
  itself, extracts the stored `update-binary-engine`
  entry to `/tmp/aroma-engine`, and execs it with the
  exact arguments recovery passed. On any failure it
  extracts and execs `update-binary-installer` instead,
  so the text installer is now a real in-ZIP fallback,
  and it reports each failure on the recovery output fd
  before exiting.
- **Status 1 then status 3, no wizard, no message,
  fixed in build 5.** Real-hardware test, 2026-12-19:
  data wipe complete, signature verified (result 0),
  "Installing update...", then status 1 and a final
  "Install completed with status 3", installation
  aborted, no wizard and no reason on screen. Cause,
  proven by disassembling the shipped launcher: its C
  `_start` read argc/argv through a register variable
  bound to `sp`, and the compiler emitted no load at
  all, so `launcher_main` was called with the zeroed
  r0/r1 of Linux ARM process entry, saw argc < 4 and
  returned 1 before any report. Neither the launcher
  (returns 1) nor the engine (returns 0, 1, 2 or 77)
  ever emits 3; the final status 3 is recovery's own
  aborted-install result, not a launcher or engine
  code. The ZIP extraction logic itself was simulated
  against the real archive and is sound (central
  directory 2,455 bytes, engine and installer stored,
  hashes match). Build 5 fixes the entry point:
  `_start` is naked assembly loading argc/argv from
  the initial stack (verified in the disassembly),
  every stage is reported on the recovery output fd,
  stderr and `/tmp/aroma-launcher.log`, the engine runs
  as a waited child whose exit status is reported
  before the launcher returns it, the recovery
  environment is preserved, and the text-installer
  fallback now triggers only on extraction or exec
  failure. Build numbering and hashes: docs/BUILDS.md.
  Build 5 still needs its first real-hardware launch;
  the expected first sign is a recovery log line
  "AROMA launcher starting" before the wizard.

Rescue remains the text variant ZIP, kept unchanged, plus
the volume-key navigation above.

## Build 7: Download-loop audit, no recovery flash, touch

Repeated Download-mode loops after new ZIPs forced a full
audit of what the installer writes, in order:

1. `install/` extracted to `/tmp/install` (RAM only);
   backuptool backup reads SYSTEM.
2. `block_image_update` writes SYSTEM.
3. Backuptool restore may write addon files back to SYSTEM.
4. `boot.img` written to KERNEL. In the fixed builds this
   is the base boot image byte-identical, SHA-256
   `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`.
5. USER (`/data`) mounted: optional AROMA data wipe keeping
   `/data/media`, Wi-Fi provisioning config mode 0600,
   Note 7 wallpapers, mandatory-root scripts.
6. Previously, last of all: `recovery.img` written to
   RECOVERY. The base LineageOS OTA does not do this.
7. No final reboot is requested by the wizard or the Edify
   script. No PARAM, /misc or BCB write exists anywhere in
   the installer; this tablet has no /misc partition, which
   is why recovery logs "failed to find /misc partition"
   for BCB/update-in-progress messages.

The re-keyed recovery image itself is structurally sound:
Android boot image v0, page 2048, kernel byte-identical to
the base recovery kernel, cmdline identical, ramdisk XZ
stream and cpio valid, and the only ramdisk content change
is `system/etc/security/otacerts.zip`. Two gratuitous
differences were found: the header name had been changed
from `goyawifi` to the packer default `t110-oneui9`, and
the image was smaller than base because the ramdisk was
recompressed. The packers now preserve the base header
name. Recovery did boot again after those flashes, so the
image is not proven invalid; but flashing the running
recovery at the end of every ROM install is still the one
write the base OTA never makes, and it is removed.

The stronger suspect is the sticky PMIC flag documented
in `docs/RECOVERY.md`: software reboot into recovery sets
`PM822_REBOOT_RECOVERY`, S-BOOT treats it as sticky, and
the tablet can then boot only into recovery or fall to
Download until `PM822_BOOT_BY_RECOVERY_DONE` clears it.
Hardware-key entry is not affected. Rules from build 7 on:

- ROM builds ship no recovery image and never write
  RECOVERY, PARAM, /misc or BCB.
- Recovery entry is hardware keys only: Volume Up + Home
  + Power from a powered-off state.
- Never use software "reboot to recovery" from Android,
  Magisk or an installer on this tablet.
- Exit from Download: unplug USB, hold Power + Volume Down
  until the screen goes black, release Volume Down, then
  immediately Volume Up + Home + Power for recovery. If a
  warning screen offers "Volume down: Cancel", press
  Volume Down to cancel, power off, then use the hardware
  recovery combo.

Touch audit for build 7: the Zinitix sensor reports
portrait coordinates, `touchscreen-size-x = 600`,
`touchscreen-size-y = 1024`, with no swap/invert property
in the device tree, while the framebuffer is landscape
1024x600. The device configuration sets
`ro.surface_flinger.primary_display_orientation=ORIENTATION_270`,
`ro.sf.hwrotation=270` and
`ro.minui.default_rotation=ROTATION_LEFT`; TWRP likewise
uses `TW_ROTATION := 270`. Therefore `touch_rot=270` is
the upright portrait direction and 90 would be upside-down
portrait, so build 7 keeps 270. The remaining problem is
inside the stock ANI engine: it scales raw touch
independently to the landscape framebuffer dimensions and
only then applies the rotation transform, which transposes
the axes for a portrait sensor on a landscape framebuffer.
Its persisted `.aroma-next.conf` exposes `touch_rot` only;
there is no persisted swap/flip key, the classic
`calibrate()` and `calibrate_matrix()` aroma-config calls
are no-ops in this engine, and the internal
`touch_swap_xy`/`touch_flip_x`/`touch_flip_y` flags have no
setter. Build 7 therefore does not claim touch is proven
fixed: display orientation is correct at 270, touch may
still be transposed under the stock engine, and volume
keys plus Power/Home remain the reliable navigation until
a patched engine or a hardware coordinate test proves the
mapping. Under TWRP, TWRP's own UI touch is handled by
TWRP at rotation 270; the AROMA engine still reads evdev
itself once launched.

## What exists

- Classic AROMA Installer (amarullz): an `update-binary`
  replacement with a touch wizard, unmaintained since the
  early 2010s, framebuffer-era. It predates EROFS,
  block_image_update payloads and current recovery display
  stacks.
- AROMA-Next-Installer (ANI): a modern revival, Apache 2.0,
  armeabi-v7a builds, Android 10-17, touch keyboard
  (`inputbox()`), aimed at TWRP / OrangeFox / PitchBlack /
  AERA recoveries with a DRM/KMS display engine.

## Risk on this device, honestly

Our recoveries are LineageOS Recovery (base, and our re-keyed
build of it): minui framebuffer UI, no TWRP. goyawifi is a
4.19 kernel with a Vivante GC1000 and a 1024x600 panel; ANI's
display engine targets modern DRM/KMS stacks and its tested
recoveries do not include LineageOS Recovery. It has now run
on goyawifi: display fine, but the wizard started in
native landscape with touch to match, sideways in portrait
use; the default orientation is now fixed to portrait in
the pack (see above), pending its first launch test. That is why
the AROMA ZIPs live in their own
output directory next to the text variants, never replacing
them: if the graphical installer shows a black screen, force
stop, return to recovery and flash the text variant instead.
The data-wipe choice in the wizard is a factory-reset style
wipe of /data keeping /data/media, applied by
`t110-aroma-apply.sh` while /data is mounted; it is not a
recovery format and is equally untested on hardware.

## Wi-Fi provisioning flow, ready either way

The flow does not depend on AROMA; any installer front-end
(graphical later, or a small pre-flash ZIP) only has to write
one file, and the ROM does the rest:

1. Installer asks SSID and password (touch keyboard in ANI,
   or the same fields in a future front-end). Skip is allowed.
2. Installer writes `/data/adb/t110-wifi.conf`, mode 0600,
   root-owned, two lines: `SSID=...` and `PSK=...`. The
   password is never written to the repository, the ZIP, the
   installer log, or the boot log.
3. At first boot, `t110-bootlog` waits for boot completion,
   reads the file, runs `cmd wifi connect-network` with the
   credentials, then deletes the file whether it worked or
   not. The password never reaches logcat: only the SSID and
   the resulting IP are logged.
4. ADB over Wi-Fi (port 5555, docs/BOOTLOG.md) then publishes
   `adb connect <ip>:5555` to `/sdcard/t110-adb-wifi.txt` and
   the boot log.

The wizard now asks SSID and password with `inputbox()` and
the apply script writes the config as above. Until that path
is validated on hardware, Wi-Fi can still be joined the
normal way in SetupWizard or Settings, and the ADB debug
address appears as soon as Wi-Fi has an IP.

## Design direction: Galaxy Note 7 style

The graphical installer, when it lands, follows the Galaxy
Note 7 look, coherent with the Note 7 wallpapers already in
the ROM: dark blue-grey panels, thin light text, the Note 7
default wallpaper family as background, simple full-width
choices and a clear progress bar. An Ubuntu-style direction
was considered and dropped in favour of Note 7 coherence.

Image rules, strict:

- Every installer image comes from the internet from a source
  with a verified free licence, recorded with credits in
  this repository before use, like the wallpaper pins in
  docs/WALLPAPERS.md.
- No AI-generated image in the installer, ever. If a needed
  image has no freely licensed source, the installer uses
  plain colour and text instead.
- Samsung trademarks and stock artwork are not redistributed
  beyond the pinned, credited wallpaper set already handled
  outside the repository.

## XDA transparency

If this ROM is posted on XDA, the thread must say plainly
that the port was built with AI assistance, what was
generated or patched with that help, and what was tested on
real hardware versus not. Hiding AI involvement risks the
thread being closed and, more importantly, misleads testers
about how much of the build is proven. Honest labelling
already used here applies there too: untested stays labelled
untested, the kernel panic and its revert stay in the
changelog, and credits (LineageOS base, 1Jesper1 trees,
UN1CA inspiration, wallpaper sources) stay visible.

## Build 8: AROMA inverted at 270, flip to 90, PMIC flag

Real-hardware test after build 7: everything in AROMA was
inverted at `touch_rot=270`, despite the device-tree primary
orientation suggesting 270. Build 8 therefore flips the
launcher (`installer/aroma-launcher.c`) and the wizard
welcome text to `touch_rot=90`. The engine rotates display
and touch together at that setting, so both invert together;
the remaining stock-engine axis-transposition uncertainty
from the build 7 touch audit is unchanged, and volume keys
plus Power/Home remain the reliable navigation fallback.
Payload is otherwise build 7: no `recovery.img`, no
RECOVERY/PARAM//misc/BCB write, base boot image
byte-identical, two whole-file signed variants.

PMIC flag, from the 4.19 kernel source itself
(`drivers/mfd/88pm800.c`, `pm822_reboot_notifier`, register
`PM822_GENERAL_USE_REG` 0xef on the 88PM822):

- Reboot with cmd `recovery` writes
  `PM822_REBOOT_RECOVERY` (0x06). S-BOOT latches that as a
  sticky recovery state and can loop recovery or fall to
  Download.
- A normal reboot (no cmd, or cmd `recovery_done`) writes
  `PM822_BOOT_BY_RECOVERY_DONE` (0x0c) in the reboot
  notifier, before restart, and clears the sticky flag.
  This happens in whichever kernel performs the reboot:
  recovery kernel or Android kernel, same driver.
- Power off does **not** clear it: `SYS_POWER_OFF` skips
  the notifier value and `pm822_poweroff` writes
  `PM822_BOOT_BY_NONE | PM822_SHUTDOWN_BY_POWEROFF` (0xa0).
  Earlier advice to power off completely after install was
  therefore wrong for clearing this flag.
- Reboot cmd `download`/`bootloader` writes
  `PM822_REBOOT_DOWNLOAD` (0x1e): also banned in software.

Can the installer or first boot pose the clearing itself?
The clearing value is only written by the kernel reboot
notifier during an actual normal reboot; there is no
userspace interface to write register 0xef, and writing the
PMIC directly over I2C from recovery would bypass the
driver on the only tablet. First boot cannot help either:
if the flag is latched, S-BOOT may never reach Android.
The safe, exact procedure is therefore:

1. Enter recovery with hardware keys only
   (Volume Up + Home + Power from powered off).
2. Install build 8.
3. On the wizard done screen, follow its text: choose
   **Reboot system now** in recovery. That normal reboot
   writes 0x0c and clears the flag before S-BOOT runs,
   even if Android then fails to boot.
4. Do not power off first, and never use software reboot
   to recovery or download anywhere: Android, Magisk,
   installer, or T110 Settings. The T110 Settings source
   had those two buttons; they are removed in build 8
   source, but the APK inside the current system image
   still contains them until the next system rebuild, so
   they must not be used.
5. If already trapped in Download: unplug USB, hold
   Power + Volume Down until black, release Volume Down,
   immediately Volume Up + Home + Power into recovery,
   then Reboot system now once to clear the flag.

## Build 9: boot.img audit, forced orientation config

Real-hardware report after build 8: same Download loop,
AROMA orientation unchanged, suspicion on `boot.img`.
Audit result, measured on the actual files:

| Image | Size | SHA-256 |
| --- | --- | --- |
| Base beta3 `boot.img` | 6,567,936 | `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2` |
| Build 8 `boot.img` | 6,567,936 | `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2` |
| Build 6 TWRP `recovery.img` | 15,675,392 | `3b78111d9e3e598fdb60122952521156d1b5b495d4b5338198158282bc8aa926` |

Base and build 8 boot images are byte-identical, not
merely similar: same header v0 (page 2048, board
`goyawifi`, same load addresses, same id), same kernel
(5,117,705 bytes, SHA-256 `99270f81...b9b89e`, zImage
5,094,280 plus appended DTB 23,425, DTB SHA-256
`97459e7a...b9555`), same Magisk ramdisk (1,445,932
bytes, XZ, SHA-256 `13ed0667...aa000`), same cmdline
(`quiet loglevel=0 ... androidboot.hardware=pxa988 ...
androidboot.selinux=permissive`), zero tail bytes beyond
the padded image end, and no `SEANDROID` trailer in
either file. The TWRP image differs where a recovery
should (own kernel 5,292,226 with DTB 23,370, own
ramdisk 10,377,280, verbose cmdline) and matches where
the bootloader cares (header v0, page 2048, board
`goyawifi`, same addresses, no Samsung trailer either).
The installer writes boot with the exact Edify call the
base OTA uses,
`package_extract_file("boot.img", "/dev/block/by-name/KERNEL")`
(KERNEL is mmcblk0p10), same size written, same ignored
return value, same possible tail of an older larger
image beyond 6,567,936 bytes, which the bootloader
ignores because it reads the header sizes. Conclusion:
the Download loop is not a boot.img difference; if the
base boots with this image, the image itself is not the
variable. What differs from a base install is the system
image, the /data writes, and the sticky PMIC flag state.

Two points had never been proven on hardware, and build 9
closes both instead of repeating the same package:

1. Bytes on the partition. Edify ignores the
   `package_extract_file` return value, so a short or
   failed KERNEL write would reboot unexplained. The
   updater now runs `install/bin/t110-verify-boot.sh`
   right after the boot write: it reads back exactly
   6,567,936 bytes (3207 x 2048) from KERNEL and
   compares SHA-256 with the base image hash, aborting
   with E3006 on mismatch. A successful install now
   proves the partition holds the base boot image.
2. Orientation config reaching the engine. The launcher
   preserved preferences and wrote only the first
   `.aroma-next.conf` candidate it could open, then
   returned. In the base recovery ramdisk `/sdcard` is a
   plain directory (mode 0777), not a mount, so that
   first write can succeed into ramdisk, then be hidden
   by a later mount over /sdcard, exposing the old
   persisted config underneath; and a stale config in
   `/data/media/0` or `/data/adb` was never touched when
   the /sdcard write succeeded first. The engine loads
   the first existing candidate, so one stale file with
   the old rotation wins and the wizard looks unchanged.
   The build 9 launcher unlinks every candidate, writes
   a fresh `touch_rot=90`-only config to every candidate
   that opens, verifies each by reading it back, and
   reports `AROMA orientation touch_rot=90 forced in N
   config location(s)` on the recovery screen before the
   engine starts. If that line shows 0, no config could
   be written anywhere and the engine default applies;
   that is now visible instead of silent.

Build 9 payload is otherwise build 8: no `recovery.img`,
no RECOVERY/PARAM//misc/BCB write, base boot image
byte-identical, two whole-file signed variants, same
PMIC procedure (Reboot system now once after install,
never software reboot to recovery/download). Awaiting
real-hardware test: expected first signs are the forced
count line, the wizard upright at 90 degrees, and the
boot partition verified line during install.

## Build 10: automatic reboot to system

After a successful install the tablet now reboots to the
system by itself. Nobody has to find **Reboot system
now** in the recovery menu; missing that manual step is
what left the sticky PMIC recovery flag set and looped
the tablet into Download mode.

Mechanism, two independent triggers, both normal reboot
with no argument (empty reboot cmd, so the kernel
notifier writes `PM822_BOOT_BY_RECOVERY_DONE` and clears
the flag; powering off does not):

1. `updater-script` ends, on the success path only (every
   earlier failure aborts before it), with
   `install/bin/t110-auto-reboot.sh`. It writes the
   success marker `/tmp/t110-install-ok`, syncs, and
   forks a 15-second delayed reboot (`reboot`, then
   `/system/bin/reboot`, `/sbin/reboot`, then
   `setprop sys.powerctl reboot` as fallbacks). This
   fires even if the wizard done screen is never
   dismissed.
2. The ELF launcher deletes any stale marker at start,
   and when the wizard (or the text-installer fallback)
   exits, checks for the marker. If present it syncs and
   issues the `RB_AUTOBOOT` reboot syscall itself, so
   closing the done screen early reboots immediately
   instead of returning to the recovery menu. If the
   syscall fails it says so on the recovery screen and
   the manual **Reboot system now** remains available.

The wizard done screen announces the automatic reboot in
French and English ("Automatic reboot to system in 15
seconds. Do not touch anything."), and the updater prints
the same line. There is no cancel button after flashing:
the review screen before installation is the last cancel
point, deliberately, because an optional reboot is the
step that kept being missed. Recovery entry stays
hardware keys only (Volume Up + Home + Power); never
software reboot to recovery or download.

Otherwise build 10 is build 9: no `recovery.img`, no
RECOVERY/PARAM//misc/BCB write, base boot image
byte-identical with readback verification, forced
`touch_rot=90` orientation config, two whole-file signed
variants. Awaiting real-hardware test: expected sign is
the done screen, then the tablet restarting into the
system on its own about 15 seconds later.
