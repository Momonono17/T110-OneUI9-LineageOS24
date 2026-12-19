# Graphical installer (AROMA) evaluation

Request: a touch graphical installer in recovery, AROMA style,
asking for Wi-Fi SSID and password during installation so the
first boot and the early ADB-over-Wi-Fi debug come up online.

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

## Blocker on this device, honestly

Our recoveries are LineageOS Recovery (base, and our re-keyed
build of it): minui framebuffer UI, no TWRP. goyawifi is a
4.19 kernel with a Vivante GC1000 and a 1024x600 panel; ANI's
display engine targets modern DRM/KMS stacks and its tested
recoveries do not include LineageOS Recovery. Nobody has run
ANI on goyawifi. Replacing `update-binary` with an unproven
graphical binary risks an installer that shows nothing and
cannot fall back, on the only tablet available, with no PC.
That trade is refused for now: the text installer stays, with
its One UI banner and [1/5]-[5/5] progress, until a spare
device or a TWRP build for goyawifi exists to validate ANI
on this panel and touch controller.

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

Until the graphical front-end is validated, Wi-Fi is joined
the normal way in SetupWizard or Settings, and the ADB debug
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
