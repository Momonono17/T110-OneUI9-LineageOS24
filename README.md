# T110 One UI 9 — LineageOS 24

A One UI 9 port effort built on LineageOS 24 for the
**Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi (SM-T110, `goyawifi`)**.

> **Status: work in progress, not a release**
>
> The current build (build 15) has **not** been confirmed to install and
> boot on a real SM-T110. Do not flash it expecting a working system.
> The graphical installer is still being debugged on hardware
> (framebuffer handling under TWRP), and the first system boot of the
> integrated image is unproven. Risks on first boot include the Samsung
> SetupWizard stopping on a CSC step and SystemUI errors that still need
> shim-by-shim fixes from logcat.

## What this is

One UI is Samsung's proprietary framework, built for modern 64-bit
devices. The SM-T110 is 32-bit (Marvell PXA986, Cortex-A9, 1 GB RAM), so
there is no 32-bit One UI 9 donor system to transplant wholesale.

This project keeps 100% of the LineageOS 24 `goyawifi` kernel, ramdisk
and native binaries (pure `armeabi-v7a`, byte-identical base `boot.img`)
and grafts only architecture-independent or verified 32-bit Samsung
pieces on top, integrated into the system image:

- Samsung SystemUI, Settings and SetupWizard (pure Java/DEX, no native
  libraries), with a measured framework-class subset and shims
- One UI Home tablet launcher (multi-arch build, non-ARMv7 native
  libraries stripped)
- First batch of Samsung 32-bit libraries, instruction-audited for
  Cortex-A9
- Fake Knox / Samsung account shims that answer "not available"
- Modified Magisk manager as a system priv-app, Zygisk forced on,
  root mandatory; no Magisk module, so a factory reset cannot erase
  the layer
- T110 Settings, a lightweight custom settings menu
- Samsung-style portrait boot animation, Galaxy Note 7 wallpapers
- Boot logcat and kernel-crash log written to internal storage
  (`t110-boot-logcat.txt`, `t110-last-kmsg.txt`), early Wi-Fi ADB debug
  on port 5555 (test only, toggleable)
- Home-grown graphical installer (portrait, orientation check first,
  optional Wi-Fi SSID/password entry, automatic reboot to system)

Strict debloat: no Knox, Samsung account, Bixby, Game Launcher,
Samsung Pay, Google services, or permanent background services.

**No proprietary Samsung binaries are in this repository** — no APKs,
libraries, framework jars or images. Build scripts fetch pinned donor
files locally at build time and verify them; modified Samsung apps ship
as patch scripts/source only. Private signing keys are never committed.

## Target device

| | |
|---|---|
| Model | Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi, SM-T110 |
| Codename | `goyawifi` |
| SoC | Marvell PXA986, dual Cortex-A9 @ 1.2 GHz, ARMv7 32-bit |
| RAM / storage | 1 GB / 8 GB |
| GPU | Vivante GC1000 |
| Base | LineageOS 24.0 (Android 17), Linux 4.19 kernel |

Never flash this on an SM-T113, SM-T116, or Galaxy Tab 3 7.0
(T210/T211): different hardware, brick risk.

## Known hardware quirk

A software reboot to recovery sets a sticky PMIC flag
(`PM822_REBOOT_RECOVERY`) that can drop the tablet into Download mode.
Powering off does not clear it; only a normal reboot to system
(`recovery_done`) does. Enter recovery with the hardware keys
(Volume Up + Home + Power) and never use a software reboot to
recovery/Download. See `docs/RECOVERY.md`.

## Documentation

- `docs/PLAN.md` — roadmap and decisions
- `docs/BUILDS.md` — build history, what changed in each build
- `docs/ARCHITECTURE-AUDIT.md` — proof that no ARM64 core is in the system
- `docs/S23-AUDIT.md`, `docs/DONOR.md` — donor firmware audit
- `docs/SYSTEMUI.md`, `docs/SETTINGS.md`, `docs/SETUPWIZARD.md` —
  per-component integration notes and risks
- `docs/DEBLOAT.md`, `docs/FEATURES.md`, `docs/SIGNING.md`,
  `docs/BOOTLOG.md`, `docs/INSTALLER.md`

## Credits

- Jespert — LineageOS 24.0 for `goyawifi`
- run4r.ses / samsung-goya team — Linux 4.19 kernel port
- jakaco — LineageOS 14.1 `goyawifi` (HALs, installer)
- The LineageOS project
- **UN1CA** — inspiration for the custom settings menu and the extra
  features; the idea of adding all these options came from them

This project was built with AI assistance. Tested and untested parts
are labelled as such in the docs; nothing here is presented as working
until it has booted on real hardware.
