# LineageOS 24 base: provenance and status

Last checked: 2026-12-18.

## The base build

- Unofficial LineageOS 24.0 (Android 17) for the Samsung Galaxy Tab 3
  Lite 7.0 Wi-Fi, SM-T110 (`goyawifi`), also covering SM-T111 and the
  SM-T210/T211 (`lt02wifi`) variants.
- XDA thread:
  https://xdaforums.com/t/rom-unofficial-shared-lineageos-24-0-for-the-samsung-galaxy-tab-3-lite-7-0-sm-t110-sm-t111-sm-t210-sm-t211.4811602/
- Credits in the thread: Jespert (LineageOS 24.0 build), run4r.ses
  (Linux 4.19 kernel port), notnoelchannel (thread).
- Current download named in the first post:
  `goyawifi-lineageos24-beta3.zip` (SM-T110/T111). The thread warns:
  "The lineage ZIP is inside this - make sure to extract first!" The
  outer ZIP therefore contains the actual flashable
  `lineage-24.0-*-UNOFFICIAL-goyawifi.zip` plus, in the beta1 package,
  a `goyawifi-24.0-src-20261205` archive with "sources and other stuff
  used on the ROM" (thread posts #10 and #14). The inner ROM of beta1
  was `lineage-24.0-20261205-UNOFFICIAL-goyawifi.zip`.
- Reported working: Wi-Fi, GPS, Bluetooth, audio, front/rear cameras,
  MTP, hardware acceleration (unconfirmed). Known issues: modem on
  SM-T111, VP9 black screen, split-screen, eBPF features (data usage,
  firewall, data saver).
- Installation follows the LineageOS 16.0 instructions; thread replies
  mention TWRP 3.7.0 and a Lineage Recovery image linked inside the ZIP.

## Download status: done and verified (2026-12-18)

`goyawifi-24.0-beta3.zip` (1.1 GiB) was downloaded from the Google Drive
link in the XDA first post. Outer ZIP SHA-256:
`7a1ba4a2bf95ca42ee0d8c96bb50973bdd593fc821241e3e16187d4b60af066d`.
It contains, verified by listing:

- `lineage-24.0-20261214-UNOFFICIAL-goyawifi.zip` (973,608,857 bytes),
  the flashable ROM: `system.new.dat.br`, `boot.img` (6.5 MB),
  `recovery.img` (12.5 MB), updater-script, otacert
- `goyawifi-24.0-beta3-sources.zip` (187,363,457 bytes): patch set for
  bionic, frameworks, Connectivity, SystemUI, Jelly, Aperture, etc.
- `Magisk-v31.1.apk`, `recovery.img`, `INSTALL.md`,
  `RELEASE-NOTES.md`, `SHA256SUMS`

Release notes facts: LineageOS 24.0 / Android 17, userdebug, Magisk
31.1 pre-patched boot, F-Droid/Aurora/NewPipe/VLC preinstalled, no
Google apps, SELinux permissive, public test keys, tested booting on a
real SM-T110 by the base author. Known issues: slow first launches
(1 GB RAM), VP8/VP9 drops, 1080p stutter, DDR52 storage mode tested on
one tablet only.

## Sources: public on GitHub

From the release notes, the exact source trees for this build:

- Kernel: https://github.com/1Jesper1/android_kernel_samsung_lt02wifi_goyawifi
  (branch `goyawifi-24.0`)
- Device tree: https://github.com/1Jesper1/android_device_samsung_lt02wifi_goyawifi
  (branch `goyawifi-24.0`)
- pxa-common: https://github.com/1Jesper1/android_hardware_marvell_pxa-common
  (branch `goyawifi-24.0`)
- Build instructions and patches: https://github.com/1Jesper1/lt02-lineageos

This unblocks a reproducible source build. Still to plan: our own
signing keys and matching recovery (base uses public test keys, see
`docs/SIGNING.md`), and SELinux enforcing if feasible.

## Next concrete steps

1. Pin the base download (Drive link, size, SHA-256 above) in
   `scripts/fetch-base.sh`.
2. Clone the 1Jesper1 source trees (kernel, device, pxa-common,
   lt02-lineageos build instructions) and reproduce a stock build.
3. Start integration in the decided order (see `docs/S4-PORT.md`):
   kernel instruction emulation and 32-bit Samsung libraries first,
   then Samsung SystemUI, then Samsung apps, launcher after
   (pinned One UI Home 18.0.02.7, see `scripts/README.md`),
   overlays, shims, mandatory Magisk.
4. No boot claim until a real SM-T110 tests a build: there is currently
   no tablet at hand and no OTG adapter, so every build stays
   "untested" (see `docs/PLAN.md`).
