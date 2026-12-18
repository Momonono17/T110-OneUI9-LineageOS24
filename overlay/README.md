# Overlays

Runtime Resource Overlays (RROs) and static overlays that give the
LineageOS 24 base its One UI 9 identity without touching Samsung
proprietary code.

Planned contents:

- `framework-res` overlay: One UI 9 palette, corner radius, typography,
  default wallpaper and sounds references.
- `SystemUI` overlay: quick panel layout, colors and icons themed as
  One UI 9 (used unless a usable 32-bit Samsung SystemUI is ever proven
  by the donor audit; see `docs/S23-AUDIT.md`).
- `Settings` overlay: One UI 9 colors and icons on the LineageOS
  Settings app.
- Per-app icon packs for the allowlisted apps (see `docs/DEBLOAT.md`).

Rules:

- Everything here is our own source code (XML, vector drawables).
- No Samsung APK, library, image, or extracted resource is committed.
  Donor files are fetched at build time by `scripts/` and never stored
  in this repository.
- Every overlay must stay light: the SM-T110 has 1 GB of RAM and a
  Vivante GC1000 GPU. No permanent blur, no heavy animations.
