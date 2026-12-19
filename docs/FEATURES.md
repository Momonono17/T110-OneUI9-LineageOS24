# Requested features

Decisions (2026-12-18): Bixby excluded like the rest of the
bloat (see `DEBLOAT.md`), **Magisk root by default**, and customization
options in the spirit of UN1CA and the HyperOS ports.

## Root built in, mandatory

Decision: root is integrated and **cannot be removed** in
normal use. There is no non-rooted variant.

- Root is **Magisk**, integrated in the boot image, manager app
  included, Zygisk/module support available. KernelSU is out: it only
  supports 64-bit, and the SM-T110 is 32-bit.
- Consequences to accept and document in the release notes:
  - some apps (banking, DRM) will detect root;
  - no Google services in the ROM, so no Play Integrity to bypass
    by default;
  - every OTA update must re-patch the boot image, or root is lost.
- The bundled Magisk manager is our own build from Magisk's open
  source with the **"Uninstall Magisk / remove root" option removed**,
  matching the mandatory-root policy. The manager source changes are
  published in this repository like everything else we write.
- Useful modules are preinstalled, lightweight and open source only:
  - **Adblock** (hosts-based, systemless, toggleable in T110 Settings,
    no background service, no VPN)
  - BusyBox for shell tools
  - Other small utilities only if they pass the debloat rules:
    no permanent background service, tiny RAM footprint, open source.
  No Play Integrity / attestation modules (no Google services), no
  closed-source modules, no "optimizer" snake oil.

## Custom settings menu ("T110 Settings")

Inspired by the UN1CA Settings toggles, adapted to LineageOS 24 and
1 GB of RAM. A lightweight system app, no permanent service.

Built 2026-12-19 (`t110-settings/`, one Java activity, programmatic
One UI style cards, French/English, no background service, APK
about 21 KB): every switch is real, through
`Settings.System/Secure/Global`, a public manager API, or the
mandatory Magisk root. Shipped in the prototype module as a
priv-app with a `WRITE_SECURE_SETTINGS` allowlist, testkey-signed
while the base is test-keys. Untested on hardware.

Real toggles and actions:

- Dark theme (system night mode)
- Animation speed (window/transition/animator scales)
- Font size, screen timeout, auto-rotate, stay awake while charging
- Touch sounds, haptic feedback
- Adblock: AdAway hosts list shipped disabled in the module,
  toggled from T110 Settings by renaming `hosts.off` to `hosts`
  inside the module (root) and rebooting; no VPN, no service
- Extended power menu: reboot, power off. No software reboot
  to recovery or download anywhere: on goyawifi that sets the
  sticky PMIC flag (`PM822_REBOOT_RECOVERY`) and can loop
  recovery/Download; recovery entry is hardware keys only
  (Volume Up + Home + Power from powered off). Source fixed
  in build 8; the T110 Settings APK inside the current system
  image still contains the old buttons until the next system
  rebuild, so do not use them.
  (root, with confirmation)
- Fallback panel that does not depend on Samsung Settings: Wi-Fi,
  Bluetooth, airplane mode, brightness, media volume, app list
- Developer: show touches, pointer location
- About: model, Android, One UI property, build, kernel, RAM,
  storage, Magisk version and root check

Listed in the app as unavailable, no fake switch, because they need
a SystemUI/framework patch or hurt the 1 GB RAM budget:

- Network speed in the status bar
- Double-tap to turn the screen off, status bar gestures
- Quick panel blur (**off** for RAM and the Vivante GPU)
- Screenshots in "secure" apps, screenshot detection by apps
- Allow app downgrade, allow old targetSdk installs
- Hide developer options from apps, custom fonts

Excluded, incompatible with the hardware or the debloat policy:

- Galaxy AI, Bixby, full-screen AOD, permanent native blur
- Play Integrity Fix / attestation spoofing (no Google by default)
- Samsung Dual Messenger (replaceable by LOS profiles/clones)
- Anything requiring a Samsung account or a background service

## DeX-style desktop mode

The DeX app should be ported. The donor audit therefore inventories
every DeX-related package in the S23 / Tab A11 partitions (DeX Home,
MDX, Easy Connect...) with ABIs and dependencies, to check whether any
standalone DeX component exists.

Expectation to verify: real Samsung DeX is not a standalone app. It is
a feature of Samsung's 64-bit framework and SystemUI, built for far
more powerful devices, and the SM-T110 has no usable external video
output. If the audit confirms that, we port the **experience**, not
the app.

Realistic alternative, in the DeX spirit:

- Freeform windows (Android 17 desktop windowing) toggleable in
  T110 Settings, off by default.
- Taskbar from the tablet launcher (Tab A11 donor).
- Strict limit on simultaneous windows (2-3) to protect the 1 GB RAM.
- On the 1024x600 screen this is a convenience, not a workstation:
  present it as a "lightweight desktop mode", not DeX.

## Boot animation: Samsung style, portrait

The boot animation is the Samsung one, in portrait. The donor
firmware ships it as proprietary QMG files
(`system/media/bootsamsung.qmg`, `bootsamsungloop.qmg`), which the
LineageOS bootanimation binary cannot read, and Samsung assets are
never committed to this repository. So
`scripts/make-bootanimation.py` recreates the classic look from
code only: white letter-spaced SAMSUNG wordmark centered on black,
one-second fade-in, then a gentle pulse loop.

Format: standard Android `bootanimation.zip` (stored entries,
`desc.txt` + PNG frames), 600x1024 portrait for the SM-T110 panel,
30 fps, `part0` plays once and `part1` loops until boot completes.
It ships in the Magisk module as `system/media/bootanimation.zip`,
magic-mounted over the LineageOS animation (600x200, 2 fps in the
base device tree). Untested on hardware like everything else here.

## Samsung One UI 9.0 Settings replaces LineageOS Settings

Decision (2026-12-18): LineageOS Settings is removed and replaced by
Samsung's One UI 9.0 Settings (`com.android.settings` v17 from the
S23 donor, pure Java, 118 MB, 39 services, 84 receivers). This is a
real transplant, not a theme: it needs re-signing with our platform
key (`android.uid.system`), a priv-app permission allowlist, fake
Knox / Samsung-account / framework shims, component-disabling of
background services that break the debloat policy, and resource
trimming for 8 GB storage. If it refuses to start on the SM-T110,
T110 Settings plus essential panels remain as the fallback so basic
settings are never lost. Untested until real hardware boots it.

## Build order

1. Bootable LineageOS 24 base, signed with our keys.
2. Debloat + One UI 9 theme.
3. Magisk root built in, mandatory.
4. T110 Settings, one toggle at a time, statically checked then
   device-tested by a tester.
