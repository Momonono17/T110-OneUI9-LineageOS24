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

## Download status (blocker)

The ROM ZIP and the `src` archive have **not** been downloaded yet.

- The download links live in the first XDA post, but the page text
  extraction available to this audit strips the link targets: only the
  file names are visible, not the URLs behind them. Web searches for
  `goyawifi-lineageos24-beta3.zip`, `goyawifi-24.0-src-20261205`, and
  `lineage-24.0-20261205-UNOFFICIAL-goyawifi` found no mirror, no
  SourceForge/GitHub release, and no direct URL — only the XDA thread.
- Next action: open the XDA thread in a real browser, follow the
  `goyawifi-lineageos24-beta3.zip` download link in post #1, save the
  file, and record its exact URL, size, and SHA-256 here. Do the same
  for the `src` archive if beta3 still bundles one.
- Until that is done, the following remain **unverified**: ZIP contents
  (system/boot/vendor layout, `META-INF` updater-script and the
  `goyawifi` device assert), `build.prop` values (Android version, SDK,
  fingerprint, abilist), partition sizes, and package signature. None
  of it is assumed in this document.

## Sources: what is public, what is missing

Public today (checked 2026-12-18):

- Kernel: https://github.com/samsung-goya/android_kernel_samsung_goyawifi
  (branch `ack-linux-4.19`).
- Vendor blobs and Marvell hardware, both on the old `lineage-16.0`
  branch: `samsung-goya/android_vendor_samsung_goyawifi`,
  `samsung-goya/android_hardware_marvell_pxa-common`.
- TWRP device tree: `samsung-goya/twrp_device_samsung_goyawifi`.
- The `samsung-goya` organization has no LineageOS 24 device tree and
  no platform manifest repository (the manifest linked from the
  LineageOS 16.0 thread does not appear in the org listing).

Missing for a reproducible source build:

1. The exact device tree used for the LineageOS 24 build (only inside
   the `src` archive, if it is still bundled).
2. The vendor/HAL updates that let Android 17 run on the PXA986.
3. The build manifest (which LineageOS 24.0 revision, which patches).
4. The signing setup of the base build (needed to plan our own keys
   and the matching recovery; see `docs/SIGNING.md`).

## Next concrete steps

1. Download `goyawifi-lineageos24-beta3.zip` from the XDA thread with a
   real browser; store it outside this repository; record URL, size,
   and SHA-256 above; pin it in `scripts/fetch-base.sh`.
2. Inspect the outer ZIP and the inner flashable ZIP: file list,
   updater-script device assert, `build.prop`, partition images and
   sizes, signature. Update this document with the verified facts.
3. Inspect the `src` archive if present: device tree, kernel config,
   vendor makefiles, manifest, build instructions. If it is gone, ask
   in the thread/Discord for the device tree publication.
4. Only then start integration: launcher first (pinned One UI Home
   18.0.02.7, see `scripts/README.md`), overlays, shims, Magisk.
5. No boot claim until a real SM-T110 tests a build: there is currently
   no tablet at hand and no OTG adapter, so every build stays
   "untested" (see `docs/PLAN.md`).
