# Recovery sources, design and credits

## Base recovery

The recovery is TWRP 3.7.0 for `goyawifi` (SM-T110) from the
samsung-goya project, release `twrp-goyawifi-16`, pinned by
SHA-256 in `scripts/pack-recovery.py` and fetched at pack
time. The kernel, the TWRP binary, init and the fstab are
byte-identical to that upstream image. Credits: samsung-goya
team and the Team Win Recovery Project.

The PM822 fix and the menu design are ramdisk patches applied
by `scripts/pack-recovery.py`:

- `reboot-guard.sh`, `poweroff-guard.sh` and
  `reboot-command.sh` in this folder are the reboot guards
  installed into the ramdisk.
- The theme patch removes every software reboot target
  except System (first, the default) and Power Off, and
  restyles the menu in a Galaxy Note 7 inspired look: deep
  navy background, iris accent, one rounded tile per option
  with its own colored icon badge. No Samsung artwork or
  other proprietary asset is used; the style is only colors
  and layout drawn by the pack script.

## Icons: source and license

Every menu icon glyph comes from **Material Icons** by
Google, downloaded from the Internet at pack time:

- Source: https://github.com/google/material-design-icons
- Pinned commit:
  `10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7`
- File: `font/MaterialIcons-Regular.ttf`, SHA-256
  `ef149f08bdd2ff09a4e2c8573476b7b0f3fbb15b623954ade59899e7175bedda`
- License: Apache License 2.0
  (https://www.apache.org/licenses/LICENSE-2.0), the license
  file shipped in that repository.
- No icon was generated with an image model, and no Samsung
  icon or image is used anywhere in the recovery.

Glyphs used, one per option:

| Option | Material Icons glyph |
| --- | --- |
| Install | `install_mobile` |
| Wipe | `delete_sweep` |
| Backup | `backup` |
| Restore | `settings_backup_restore` |
| Mount | `storage` |
| Settings | `settings` |
| Advanced | `build` |
| Reboot | `restart_alt` |
| Reboot to system | `restart_alt` |
| Power Off | `power_settings_new` |

The tiles themselves (rounded card, colored circular badge,
white glyph) are rendered by `scripts/pack-recovery.py` from
that font at pack time, so the repository carries the recipe
and the credits, not icon binaries. The font is verified
against the pinned SHA-256 before use; if upstream ever
changes it, the pack fails instead of silently shipping
different artwork.

## Other artwork

The remaining theme images (logo, checkboxes, keyboard,
splash) are the upstream TWRP theme images, unchanged except
for the plain button tiles, which the pack script redraws in
the same navy style. The recovery is English only: every
non-English language file is removed from the ramdisk at
pack time, so the menu reads Install, Wipe, Backup,
Restore, Mount, Settings, Advanced, Reboot, System and
Power Off, and a saved non-English language setting falls
back to the English strings built into the theme.
