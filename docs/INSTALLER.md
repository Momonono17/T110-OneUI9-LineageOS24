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

- `META-INF/com/google/android/update-binary` — AROMA-Next
  engine, armeabi-v7a static binary, fetched at build time
  from the official `Miustone/AROMA-Next-Installer` release
  (V26.12-RC7) and pinned by SHA-256 in the pack script.
  Never committed to this repository.
- `META-INF/com/google/android/update-binary-installer` — the
  real ROM update-binary (Edify interpreter) from the
  text-installer ZIP. The engine runs it from `install()`
  with the same arguments recovery passed in, so adb sideload
  and SD-card installs both keep working.
- `META-INF/com/google/android/updater-script` — Edify script
  reading the choices in `/tmp/aroma/*.prop`, applying them
  through `install/bin/t110-aroma-apply.sh` (data wipe keeping
  internal storage, Wi-Fi provisioning config), then flashing
  system, boot and recovery as the text installer does.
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

Honest status: **untested on real recovery hardware.** The ANI
display engine targets modern DRM/KMS stacks and TWRP-family
recoveries; it has never run on goyawifi (1024x600 Vivante
panel, 4.19 kernel, LineageOS Recovery minui). A black
installer screen or a touch failure is possible, and with the
engine as `update-binary` there is no automatic text fallback
inside the same ZIP. Rescue is the text variant ZIP, kept
unchanged. First AROMA test should happen with the text ZIP
already on the SD card.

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
recoveries do not include LineageOS Recovery. Nobody has run
ANI on goyawifi. That is why the AROMA ZIPs live in their own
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
