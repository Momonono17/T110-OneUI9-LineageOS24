# T110 One UI 9 — LineageOS 24

A One UI 9-inspired experience built on LineageOS 24 for the
**Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi (SM-T110, `goyawifi`)**.

> **Important — what this project is, and is not**
>
> One UI is Samsung's proprietary framework: its apps and libraries are
> closed source and compiled for modern 64-bit devices. They cannot be
> ported as-is to the SM-T110 (Marvell PXA986, 32-bit Cortex-A9, 1 GB RAM).
>
> This project therefore recreates the One UI 9 **experience** — launcher,
> quick panel, icons, colors, sounds, lightweight system apps — on top of
> the LineageOS 24 base that already boots on `goyawifi`, staying light
> enough for 1 GB of RAM. No proprietary Samsung files are included in
> this repository.
>
> An audit of the Galaxy S23 (One UI 9, `zygote64_32`) and Galaxy Tab A11
> firmware is in progress to check which Samsung apps, if any, ship usable
> 32-bit code that could be grafted onto the base. See `docs/DONOR.md`.

## Target device

| | |
|---|---|
| Model | Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi, SM-T110 |
| Codename | `goyawifi` |
| SoC | Marvell PXA986, dual Cortex-A9 @ 1.2 GHz, ARMv7 32-bit |
| RAM / storage | 1 GB / 8 GB |
| GPU | Vivante GC1000 |
| Base | LineageOS 24.0 (Android 17), Linux 4.19 kernel (samsung-goya port) |

Never flash this on an SM-T113, SM-T116, or Galaxy Tab 3 7.0 (T210/T211):
different hardware, brick risk.

## Status

- [x] LineageOS 24 `goyawifi` base identified (unofficial beta build)
- [ ] Full base sources recovered, reproducible build
- [ ] S23 / Tab A11 donor audit finished (`docs/S23-AUDIT.md`)
- [ ] One UI overlay: colors, icons, quick panel
- [ ] Tablet-style launcher and lightweight system apps
- [ ] Magisk root built in, mandatory
- [ ] Custom settings menu ("T110 Settings")
- [ ] First flashable ZIP tested on a real SM-T110
- [ ] Fixes: VP9, split-screen, eBPF (known base bugs)

## Credits

- Jespert — LineageOS 24.0 for `goyawifi`
- run4r.ses / samsung-goya team — Linux 4.19 kernel port
- jakaco — LineageOS 14.1 `goyawifi` (HALs, installer)
- The LineageOS project
- **UN1CA** — inspiration for the custom settings menu and the extra
  features; Monika got the idea of adding all these options from them

See `docs/PLAN.md` for the roadmap and `docs/SOURCES.md` for the
repositories used.
