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

### Phase 1 — One UI identity (RRO overlays)
- Palette, rounded corners, typography, system icons.
- One UI-style quick panel and notifications.
- Lock screen, simplified Always On Display (optional, RAM).
- Royalty-free system sounds and default wallpaper.

### Phase 2 — Apps
- Lightweight One UI-style launcher (grid, drawer, folders),
  tablet layout preferred (see `DEBLOAT.md`).
- Lightweight system apps: files, gallery, clock, calculator.
- Remove LineageOS duplicates to save RAM.

### Phase 3 — SM-T110 optimization
- "Low RAM" memory profile, zRAM, background process limits.
- Reduced animations for the GC1000 GPU.
- Verify Wi-Fi, Bluetooth A2DP, camera, 720p video after every build.

### Phase 4 — Release
- Flashable ZIP with device check (`goyawifi` only).
- Release notes, SHA-256, TWRP / Lineage Recovery instructions.
- Mandatory System + Boot + Data backup before flashing.

## Testing constraint

Monika does not currently have the tablet at hand and has no OTG adapter:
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
