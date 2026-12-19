# Project plan

## Principle

Do not start from scratch: start from the LineageOS 24 `goyawifi` build
that already boots (Wi-Fi, Bluetooth, audio, cameras, GPS, MTP) and add a
lightweight One UI 9 layer on top. The "Note 7 Samsung Experience" idea
stays possible as a secondary theme, but the base remains LineageOS 24.

Main constraint: **1 GB of RAM**. Every addition must be measured.
No Samsung services, no Knox, no 64-bit apps.

## Phases

### Phase 0 — Reproducible base
- Recover the exact sources of the LineageOS 24 `goyawifi` build
  (device tree, vendor, manifest) — the XDA thread only publishes the kernel.
- Build a vanilla build and flash it on the test SM-T110.
- Record base bugs: VP9 black screen, split-screen, eBPF
  (data usage, firewall, data saver).

### Phase 1 — Libraries first (S4 port method)

Integration order (2026-12-18): libraries first, then Samsung SystemUI,
then the whole Samsung ecosystem, the way the One UI port for the
Galaxy S4 (and S3/S5) was done. See `docs/S4-PORT.md` for the method
and what transfers to the SM-T110.

- Kernel instruction emulation (hardware division, VFPv4) in the
  1Jesper1 `goyawifi-24.0` kernel, modeled on the Galaxy S3 port
  patch. Nothing ARMv8-compiled runs before this exists.
- 32-bit Samsung libraries, allowlist only, in the priority order of
  `docs/S4-PORT.md`: framework support libraries and shims first,
  media second, imaging only with a concrete app need. Never Knox,
  payment, Bixby/AI, or HAL interfaces with no PXA986 implementation.
- Fake Knox / Samsung-account shims, background services disabled.
- Every library pinned by SHA-256, fetched from the donor at build
  time, checked for ARMv8 instructions before integration.

### Phase 2 — Samsung SystemUI, then Samsung apps

- Samsung SystemUI: integrated into the prototype on 2026-12-19,
  libraries first. The Android 16 `noarch` candidate is pinned and
  audited (`docs/SYSTEMUI.md`): 229 external Samsung class
  references, framework subset of 1,686 classes extracted instead
  of shipping the 54 MB donor framework, fake Knox/account shims
  compiled and dexed, manifest patched (shared-library entries,
  23 debloat components disabled), re-signed with the base
  platform certificate (public testkey while the base is
  test-keys), overlaid at `system_ext/priv-app/SystemUI` in the
  module with its priv-app permission allowlist. Still untested:
  Knox/account classes are excluded, Samsung hidden-API calls will
  break somewhere, and RAM residency on 1 GB is unmeasured. If it
  crash-loops, disabling the module restores the LineageOS
  SystemUI, which is only overlaid, never modified.
- The Samsung apps from the allowlist (`DEBLOAT.md`) that the donor
  audit proves can run in 32-bit.
- Tablet launcher after SystemUI and apps (pinned multi-arch
  One UI Home 18.0.02.7, see `DEBLOAT.md`).
- One UI identity (RRO overlays): palette, rounded corners,
  typography, system icons, quick panel, lock screen, sounds and
  wallpaper, light enough for 1 GB RAM.
- `build.prop`: One UI version properties added
  (`ro.build.version.oneui=90000` and friends) so apps and Settings
  report One UI 9.0.
- Magisk root built in, mandatory (`FEATURES.md`).
- Remove LineageOS duplicates to save RAM.
- **Replace LineageOS Settings with Samsung One UI 9.0 Settings**
  (decision 2026-12-18). Measured donor facts (S23 `SecSettings.apk`,
  `com.android.settings` v17, SDK 37): 118,071,352 bytes, pure Java
  (4 dex, no native libraries), 735 activities, 39 services,
  84 receivers, 246 requested permissions, `sharedUserId=
  android.uid.system`, Samsung platform signature. Conditions and
  risks, written honestly:
  - Same package name as LineageOS Settings: the Samsung APK replaces
    it in `priv-app` (magic-mount in the prototype module, product
    package in the source build); the LineageOS Settings APK is
    removed, not kept as a duplicate.
  - `android.uid.system` requires our platform signature: the APK
    must be re-signed with our platform key at build time (patch
    script, never committed) and granted its priv-app permissions via
    an allowlist XML, or it will not install as system.
  - Framework dependencies are real: thousands of `com.samsung.*`
    references, Knox classes, Samsung account, SemFloatingFeature.
    Fake Knox / account / framework shims must land first, and
    background services and boot receivers that violate the debloat
    policy (Knox restrictions, SCPM, Samsung account, telephony/SIM,
    satellite, retail mode) get component-disabled at build time.
  - Size is a problem on 8 GB storage / 1 GB RAM: 118 MB APK before
    oat. Resource trimming (densities, locales) is required.
  - Plan B: if Samsung Settings refuses to start, a minimal settings
    access must remain (T110 Settings plus essential AOSP panels) so
    the device is never left without Wi-Fi/display/app settings.
    Bootloop risk is real until a real SM-T110 tests it. T110
    Settings itself was built 2026-12-19 (`t110-settings/`, about
    21 KB APK, real toggles only, fallback Wi-Fi/Bluetooth/
    brightness/volume panel, adblock hosts toggle, extended power
    menu) and ships in the prototype module as a priv-app; the
    options that need a SystemUI/framework patch are listed in the
    app as unavailable. Still untested on hardware.
  - Integrated into the prototype 2026-12-19 (`docs/SETTINGS.md`):
    fr/en resource trimming to about 60 MB, merged SystemUI +
    Settings framework subset (1,917 classes), 70 debloat
    components disabled, 231/246 priv-app permissions allowlisted,
    re-signed testkey while the base is test-keys, overlaying the
    base Settings at `system_ext/priv-app/Settings/Settings.apk`.
    Still untested on hardware.
- **Samsung SetupWizard: audited, not integrated yet**
  (`docs/SETUPWIZARD.md`). Donor `SecSetupWizard` 9.0.36.1 is
  small (13.6 MB) with only 11 external Samsung references, and
  its account/Google wrappers show skip-on-absent evidence, but
  the step sequence is CSC-driven with no CSC config in this ROM,
  FRP/KME checks are present, and it would compete for HOME with
  LineageSetupWizard and One UI Home on first boot. First-boot
  critical and untestable here, so it waits for a device or
  emulator boot of the current prototype; integration conditions
  are listed in `docs/SETUPWIZARD.md`.
- **First real-device test, 2026-12-19: kernel panic.** The
  prototype carrying the compiled kernel panics about 5.5 s into
  boot (`gic_handle_irq` / `cpuidle_enter_state`, reboot in
  10 s), before userspace. The prototype has been re-packed
  identical except for the boot image, back on the base
  LineageOS 24 beta3 kernel, so the Samsung layer above the
  kernel can be tested next. Analysis and ranked hypotheses in
  `kernel/README.md`; the compiled kernel stays out until the
  panic is bisected.

Take LineageOS 24, extract its `system.img`, and modify it by adding
the Samsung libraries, SystemUI, the launcher, and everything else
Samsung needs, then repack and sign with our own keys. The kernel is
modified too, with Magisk root integrated and mandatory (see `FEATURES.md`).
The modification steps themselves are source code and scripts on
GitHub, so the modified image is reproducible:

Implementation is a proper **source port**, not `system.img` surgery.
Everything we write goes on GitHub:

- Kernel sources and patches (based on the samsung-goya 4.19 port)
- Device tree, vendor makefiles, product configuration
- Every shim we write (fake Knox, Samsung-account stubs, framework
  compatibility layers), as source code
- Overlays, T110 Settings, launcher/theme code
- Build scripts that fetch the donor firmware locally and extract the
  allowlisted 32-bit Samsung apps/libraries at build time

The one thing that does **not** go on GitHub is Samsung's proprietary
binaries themselves (APKs, `.so` libraries, firmware images). Uploading
them would get the repository taken down and helps nobody: the build
script downloads the donor AP and extracts exactly the allowlisted
files, so anyone can reproduce the ROM from our sources alone.

Same rule for Samsung apps we modify ourselves, DeX included: a patched
Samsung APK is still Samsung's copyrighted code, so the patched APK does
not go on GitHub. What goes on GitHub is **our modification work** as
patch scripts and source that the build applies to the locally extracted
donor files. The result is identical, the repository stays online.

### Phase 3 — SM-T110 optimization
- "Low RAM" memory profile, zRAM, background process limits.
- Reduced animations for the GC1000 GPU.
- Verify Wi-Fi, Bluetooth A2DP, camera, 720p video after every build.

### Phase 4 — Release
- Flashable ZIP with device check (`goyawifi` only).
- Release notes, SHA-256, TWRP / Lineage Recovery instructions.
- Mandatory System + Boot + Data backup before flashing.

## Testing constraint

The tablet is not currently at hand and there is no OTG adapter:
no real-device testing for now. Consequences:

- Every build is "untested" until a tester or the tablet validates boot.
  Never announce a ROM as working before that.
- The `samsung-goya/qemu-goyawifi` emulator (QEMU `-M goyawifi` machine)
  boots CM11, CM12.1, LineageOS 14.1 and TWRP, with software rendering.
  It does not boot LineageOS 24 yet: useful for the kernel and old bases,
  not for validating the current plan.
- Static checks first: APK ABIs, dependencies, partition sizes,
  before any flash.

## Known risks

- Public LineageOS 24 `goyawifi` sources are incomplete: without the exact
  device tree, we will have to rebuild from the XDA thread's `src` ZIP and
  the samsung-goya repositories (lineage-16.0 branch) — a big job.
- Android 17 on Cortex-A9: limited performance, no heavy GApps.
- No proprietary Samsung app will run as-is (64-bit, Knox) unless the
  donor audit proves a specific app ships usable 32-bit code.

## Integrated-system redesign (2026-12-19, after first hardware test)

First real test results: the compiled kernel panicked at about
5.5 s (gic_handle_irq/cpuidle), so the base kernel is mandatory
again; and with the base kernel the tablet booted plain LineageOS
because the One UI layer lived in a Magisk module under /data,
which a factory reset erases and which is visible in the Magisk
module list.

Redesign, everything integrated, no separate theme, no module:

- `scripts/rebuild-system.py` rebuilds the EROFS system image
  with the whole layer inside /system: Samsung SystemUI,
  Settings and SecSetupWizard (LineageSetupWizard removed, one
  HOME wizard), One UI Home, framework subset/shim jars, batch-1
  libraries, Magisk manager as a priv-app (system apps cannot be
  uninstalled), T110 Settings, Samsung portrait boot animation
  over the LineageOS one in product/media, Note 7 wallpapers,
  adblock hosts disabled by default, One UI build properties.
  Nothing is installed into /data/adb/modules: invisible in
  Magisk by construction, and a factory reset cannot erase it.
- `scripts/pack-integrated.py` packs the two signed variants
  (our key / public testkey, identical signed region) around
  the rebuilt image, base boot image byte-identical, with a
  clean One UI style installer script and Note 7 wallpapers
  also copied to Pictures/Wallpapers/Note7 for the picker.
- Honest limits: the rebuilt EROFS image has never booted;
  uid/gid lost during extraction are restored from the original
  image metadata, SELinux labels regenerated from the shipped
  file_contexts (base boots permissive), known file capabilities
  restored for ping/run-as only. SecSetupWizard remains
  first-boot critical: CSC-driven steps are unknown on this ROM.

Download-mode bootloop (2026-12-19): after the verbose/AROMA
install the tablet looped into Download mode. The shipped boot
image differed from the base beta3 boot image only in the
verbose cmdline; kernel, ramdisk, header and id were identical.
The verbose cmdline is abandoned and every variant is re-packed
with the base boot image byte-identical. Cause not proven; if
the loop persists, bisect recovery image and PARAM boot-mode
flag next. See kernel/README.md.
