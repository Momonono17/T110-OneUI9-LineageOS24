# Verbose boot log (OpenCore style)

Goal: see what happens at boot and keep the evidence, with no
PC. Two parts, both shipped in the ROM itself.

## 1. Kernel console on screen

The base boot image ships `quiet loglevel=0
vt.global_cursor_default=0 fbcon=map:1`, so the kernel says
nothing on screen. Packs built with
`scripts/pack-integrated.py --verbose-boot` change only the
boot image cmdline: `quiet` removed, `loglevel=7`, cursor on.
Kernel and Magisk ramdisk stay byte-identical to the base;
the compiled kernel that panicked on first hardware test is
not involved.

Honest limits on this hardware: kernel text can only show
until the boot animation takes the display, and whether
fbcon is actually bound to the panel on goyawifi is unproven
until flashed. If nothing shows, the file capture below is
the reliable half. There is no live logcat overlay on screen:
SystemUI owns the display once Android starts, and drawing
over it from a shell script is not a clean mechanism.

## 2. Logcat capture to shared storage

`system/etc/init/t110-bootlog.rc` starts
`system/bin/t110-bootlog.sh` at post-fs-data, inside the
system image, so no Magisk module is involved and a factory
reset cannot remove it. It writes:

- `/sdcard/t110-boot-logcat.txt` — current boot
- `/sdcard/t110-boot-logcat.txt.prev` — previous boot
- `/sdcard/t110-last-kmsg.txt` — previous-boot kernel log
  (build 12): `/proc/last_kmsg` and
  `/sys/fs/pstore/console-ramoops` / `dmesg-ramoops-*`,
  last 2,000 lines each, best effort. This is the file that
  names the exact kernel crash after a bootloop into Download
  mode, with no PC and no ADB. If no source is readable on
  this kernel, the file says so instead of being absent.

Contents: build fingerprint, One UI property, kernel
version, a dmesg snapshot, then all logcat buffers in
threadtime format, then a closing dmesg snapshot and
`sys.boot_completed`. Rotation is capped by logcat itself
(`-r 4096 -n 2`, about 8 MiB maximum), sized for 1 GiB RAM
and 8 GiB storage. Capture stops cleanly 120 seconds after
boot completes, or after 20 minutes at the latest, so a
bootloop or a stuck SetupWizard still leaves a complete file.

## How to retrieve the log without a PC

1. Boot the tablet and wait for the capture to finish: two
   minutes after reaching the launcher, or twenty minutes if
   it never gets there. If it bootloops, force stop with
   Power + Volume Down, boot once more, and let it sit; the
   previous boot's file is kept as `.prev`.
2. Open the Files app (or My Files), go to Internal storage,
   find `t110-boot-logcat.txt` at the top level.
3. Share or attach that file in chat. That is the whole log:
   kernel messages, SystemUI/Settings/SetupWizard crashes,
   and whether boot completed.

No root, no terminal app, and no PC are needed to read it.

## 3. ADB over Wi-Fi, early, fixed port

For live debugging before the system fully boots, ADB over
Wi-Fi is enabled at post-fs-data on fixed port **5555**
(`service.adb.tcp.port`), before SystemUI or SetupWizard need
to be alive. As soon as Wi-Fi has an IP address, the capture
script publishes `adb connect <ip>:5555` to
`/sdcard/t110-adb-wifi.txt`, into the boot log, into logcat,
and to the kernel console if one is bound.

Connect from a phone on the same Wi-Fi, no PC: install an ADB
client app such as Bugjaeger, or Termux with the android-tools
package, then connect to the address from
`t110-adb-wifi.txt`. `adb logcat` and `adb shell` then work
even if the launcher never appears, as long as Wi-Fi joined
(SetupWizard, Settings, or installer provisioning,
docs/INSTALLER.md).

Warning, honestly: this debug port is open to the whole local
network with no password shipped by us; adbd authentication
follows the base build. It is a test feature. Turn it off in
T110 Settings, Developer, "ADB over Wi-Fi (port 5555)", which
sets `persist.t110.adb_wifi=0` and closes the port from the
next boot. Do not leave it on outside a trusted home network.
