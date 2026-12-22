# Home-made recovery: sources, design and credits

## What this is

Build 19 recovery is written for this project:
`t110-recovery.c` in this folder, a static 32-bit ARM
binary with no libc, built by
`scripts/build-t110-recovery.sh` and packed by
`scripts/pack-home-recovery.py`. It runs as
`/system/bin/recovery` in the base LineageOS 24 recovery
ramdisk, which only provides init, toybox and filesystem
tools. The splash, menu and every recovery function are
project code. No third-party recovery binary or branding
is included, and the pack sweeps the image and ZIP for
third-party recovery names before signing.

English only. Galaxy Note 7 inspired look: deep navy
background, iris accent, one rounded tile per option
with its own colored icon badge. No Samsung artwork or
other proprietary asset is used; the style is only
colors and layout drawn by the recovery itself.

Reboot targets are System and Power Off only. System is
sent with the explicit `recovery_done` command so the
88PM822 notifier clears the sticky PMIC flag; powering
off does not clear it. Recovery entry is hardware keys
only. Builds 17-18, which patched a third-party
recovery, are superseded and must not be delivered.

## Icons: source and license

Every menu icon glyph comes from **Material Icons** by
Google, downloaded from the Internet:

- Source: https://github.com/google/material-design-icons
- Pinned commit:
  `10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7`
- File: `font/MaterialIcons-Regular.ttf`, SHA-256
  `ef149f08bdd2ff09a4e2c8573476b7b0f3fbb15b623954ade59899e7175bedda`
- License: Apache License 2.0
  (https://www.apache.org/licenses/LICENSE-2.0), the
  license file shipped in that repository.
- No icon was generated with an image model, and no
  Samsung icon or image is used anywhere.

Glyphs used, one per option: Install `install_mobile`,
Wipe `delete_sweep`, Backup `backup`, Restore
`settings_backup_restore`, Mount `storage`, Settings
`settings`, Advanced `build`, Reboot `restart_alt`,
Power Off `power_settings_new`.
`scripts/make-recovery-icons.py` renders them from the
pinned font into `t110-icons.h` (48x48 alpha bitmaps);
the font is verified against the pinned SHA-256 first.

## Honest limits

ZIP install pins the signer certificate inside the ZIP
to the project key or the public AOSP testkey and shows
the whole-ZIP SHA-256 for confirmation; that is not a
full PKCS7 whole-file verification. The ZIP
`update-binary` must be a stored entry. Backup/restore
are raw partition images on the SD card. Untested on
hardware until a first boot is reported.
