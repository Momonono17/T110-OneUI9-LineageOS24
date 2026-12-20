#!/usr/bin/env python3
"""Pack the AROMA graphical-installer variants of the prototype.

Structure (the classic AROMA layout, ANI engine):

  META-INF/com/google/android/update-binary
      Static 32-bit ARM ELF launcher (installer/
      aroma-launcher.c, scripts/build-aroma-launcher.sh):
      fixes the wizard orientation to portrait, extracts
      the engine below from this ZIP itself and execs it.
      No shell, no external tools.
  META-INF/com/google/android/update-binary-engine
      AROMA-Next engine, armeabi-v7a static binary, fetched at
      build time from the official release and pinned by
      SHA-256 below. Never committed to the repository.
  META-INF/com/google/android/update-binary-installer
      The real ROM update-binary (Edify interpreter) taken from
      the text-installer ZIP. ANI runs it from install() with
      the same arguments recovery gave the engine, so sideload
      and SD-card paths both keep working.
  META-INF/com/google/android/updater-script
      Edify script: reads the AROMA choices in /tmp/aroma/*.prop,
      applies them (data wipe, Wi-Fi provisioning config) through
      install/bin/t110-aroma-apply.sh, then flashes system and
      boot. With --no-recovery-flash (build 7) it does not write
      the RECOVERY partition and recovery.img is not shipped.
  META-INF/com/google/android/aroma-config
      Graphical wizard, Galaxy Note 7 style, French/English.
  META-INF/com/google/android/aroma/...
      Note 7 theme (plain colours, no artwork), Roboto font and
      fr/en language files from the official ANI template ZIP,
      pinned by SHA-256 below, Apache 2.0.

The payload is the integrated-system text-installer ZIP
(pack-integrated.py output, base kernel, verbose boot log);
only the installer front-end changes. The text variants stay
untouched as the fallback. Two whole-file signed variants with
byte-identical signed regions: our key for our re-keyed
recovery, public AOSP testkey for the base LineageOS Recovery.

Real-hardware test, 2026-12-19: the wizard renders on
goyawifi but starts in the panel's native landscape
(1024x600, rotation 0), sideways when the tablet is held in
portrait, with touch axes to match. ANI exposes no
aroma-config key for the initial rotation: the default is
compiled into the engine (g_touch_rot = 0) and only the
persisted .aroma-next.conf or the Volume+ + Volume- combo
changes it, and the compiled-in default lives in BSS, so
there is no clean byte patch. Instead update-binary is a
small static ELF launcher (installer/aroma-launcher.c):
it writes touch_rot=270 into the first persisted-conf
candidate the engine loads, preserving other preferences,
then extracts and execs the pinned official engine shipped
as update-binary-engine. That first fixed value was 270
degrees, but a later real-hardware test showed the wizard
inverted at 270, so build 8 writes 90 degrees instead.
The wizard therefore starts upright in logical 600x1024
portrait (home button at the bottom), display and touch
rotated together, no button combo. If engine extraction fails, the launcher falls
back to the text installer. See docs/INSTALLER.md.

Real-hardware test, 2026-12-19, first launcher version:
that launcher was a /system/bin/sh script extracting the
engine with unzip. Signature verified (result 0), then
"Error in /sideload/package.zip (status 1)", no wizard.
Cause, proven from the base recovery ramdisk: its
/system/bin/unzip is a symlink to ziptool, which is not
shipped in the ramdisk, so both extractions failed and
the script exited 1. The ELF launcher parses the ZIP
central directory itself and needs no external tool.

Real-hardware test, 2026-12-19, first ELF launcher: no
wizard, no message, status 1 then a recovery-level
status 3. Proven by disassembly: its C _start read
argc/argv through a register variable bound to sp and
the compiler emitted no load, so launcher_main saw
argc=0 and exited 1 silently. Neither the launcher
(returns 1) nor the engine (0, 1, 2, 77) emits 3; that
is recovery's aborted-install result. _start is now
naked assembly, every stage is reported on the recovery
output fd, stderr and /tmp/aroma-launcher.log, and the
engine runs as a waited child whose exit status is
reported. Deliveries are numbered builds; see
docs/BUILDS.md.

Build 7 audit, after repeated Download-mode loops: the
installer wrote SYSTEM, then KERNEL (base boot image
byte-identical), then /data, then RECOVERY last. It never
wrote PARAM, /misc or a BCB message, and neither the
wizard nor the Edify script requests a reboot. The
re-keyed recovery image is structurally sound (base
kernel and cmdline identical, ramdisk XZ/cpio valid, only
otacerts.zip changed in the ramdisk), but its boot-image
header name had been changed from "goyawifi" to the
packer default, and flashing the running recovery is the
one write the base OTA does not make. Build 7 therefore
ships no recovery.img and writes no RECOVERY, PARAM or
misc partition: the installed recovery is kept as-is.
ROM builds must not flash a recovery image again; the
recovery switch is build 6 (TWRP, docs/RECOVERY.md).
That work also documented the sticky PMIC flag:
software reboot into recovery sets
PM822_REBOOT_RECOVERY and S-BOOT can then loop into
recovery or fall to Download until
PM822_BOOT_BY_RECOVERY_DONE clears it. Recovery entry
is therefore hardware keys only (Volume Up + Home +
Power from powered off), never a software reboot from
Android, Magisk or an installer.
Touch: the Zinitix sensor reports portrait 600x1024 while
the framebuffer is landscape 1024x600. The device tree
sets primary display orientation 270, which suggested
touch_rot=270, but the real-hardware test after build 7
showed AROMA inverted at 270. Build 8 therefore uses
touch_rot=90, rotating display and touch together in the
opposite portrait direction. The stock
ANI engine, however, scales raw touch independently to
the landscape framebuffer and only then applies its
rotation transform, which transposes the axes on this
panel; its persisted config exposes touch_rot only, the
classic calibrate()/calibrate_matrix() calls are no-ops,
and the internal swap/flip flags have no setter. Build 8
keeps volume-key navigation as the reliable fallback and
documents the remaining touch uncertainty instead of
inventing a calibration the engine does not implement.

Build 9 boot audit, after the report that the problem
must be boot.img and that AROMA orientation changes
nothing: boot.img in build 8 is byte-identical to the
base beta3 boot image (same SHA-256, header, kernel,
appended DTB, Magisk ramdisk, cmdline, no SEANDROID
trailer in either, same size and padding), and the
installer writes it with the exact Edify call the base
OTA uses, to the same KERNEL partition. The TWRP build 6
recovery image differs (own kernel/DTB/ramdisk/cmdline)
but shares header layout, page size, board name and the
absence of a Samsung trailer. So the Download loop is
not a boot.img difference. Two things were never proven
on hardware and build 9 closes both: (1) the bytes on
the KERNEL partition after the write (Edify ignores the
package_extract_file return value) -- the updater now
reads back the image and aborts on SHA-256 mismatch;
(2) the orientation config reaching the engine -- the
launcher wrote only the first .aroma-next.conf candidate
(/sdcard is a plain ramdisk directory in the base
recovery, so that write can be hidden by a later mount
and a stale persisted config with the old rotation wins,
the engine loading the first existing candidate). The
build 9 launcher deletes every candidate, writes a fresh
touch_rot=90 config to all of them, verifies by reading
back, and reports the count on the recovery screen.

Build 10 auto-reboot: after a successful install the
tablet reboots to the system by itself, nobody has to
find "Reboot system now" in the recovery menu (missing
that manual step is what left the sticky PMIC flag set
and looped the tablet into Download). The updater ends
with install/bin/t110-auto-reboot.sh, reached only on
the success path: it writes /tmp/t110-install-ok and
syncs. Build 14 removes its former forked shell reboot
so exactly one reboot path remains: after the wizard
countdown it issues LINUX_REBOOT_CMD_RESTART2 with
"recovery_done", which the 88PM822 kernel notifier maps
directly to PM822_BOOT_BY_RECOVERY_DONE (0x0c), with
RB_AUTOBOOT as a reported fallback. No cancel button:
the review screen before flashing is the last cancel
point, deliberately. The wizard done screen (fr/en)
announces the 15-second automatic reboot.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import struct
import zipfile

ANI_VERSION = "V26.12-RC7"
ANI_BINARY_SHA256 = ("b380f163250859ab0d467a17f1abefd762b8825f85"
                     "c708fe94bf17e27cfdbb56")
ANI_TEMPLATE_SHA256 = ("dec8080ec738758422dd5e5f8af1f2d0581f247"
                       "b57f00ef38f531c73f1fa399e")
ANI_RELEASE_URL = ("https://github.com/Miustone/"
                   "AROMA-Next-Installer/releases/download/"
                   + ANI_VERSION + "/")

# goyawifi default orientation: real-hardware testing
# showed the wizard inverted at 270 degrees, so build 8
# uses 90 degrees from the panel's native landscape for
# an upright 600x1024 portrait wizard (home button at
# the bottom). The engine rotates display and touch
# together at this setting.
DEFAULT_ROTATION_DEG = 90

META = "META-INF/com/google/android/"
# Resources lifted from the official ANI template ZIP (Apache
# 2.0): one font, two language files, the licence text. No
# splash or sample images: plain colours and text only.
TEMPLATE_RESOURCES = [
    "aroma/ttf/Roboto-Regular.ttf",
    "aroma/langs/fr.lang",
    "aroma/langs/en.lang",
    "aroma/license.txt",
]


def load_module(name, filename):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        filename)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def check_elf_arm32(data):
    assert data[:4] == b"\x7fELF", "AROMA binary is not ELF"
    assert data[4] == 1, "AROMA binary is not 32-bit"
    machine = struct.unpack("<H", data[18:20])[0]
    assert machine == 40, f"AROMA binary e_machine={machine}, not ARM"


def aroma_updater_script(no_recovery_flash=False):
    """Text-installer Edify plus AROMA choice application.

    With no_recovery_flash, the final RECOVERY write is
    removed and the installed recovery is kept. No PARAM,
    /misc or BCB write exists in either variant.
    """
    pi = load_module("pack_integrated", "pack-integrated.py")
    script = pi.UPDATER
    if no_recovery_flash:
        recovery_step = (
            'ui_print("  [5/5] Matching recovery '
            '(same signing key)...");\n'
            'package_extract_file("recovery.img", '
            '"/dev/block/by-name/RECOVERY");\n'
            'show_progress(0.050000, 10);')
        assert recovery_step in script
        script = script.replace(
            recovery_step,
            'ui_print("  [5/5] Keeping installed recovery '
            '(not flashed)...");\n'
            'show_progress(0.050000, 10);')
        assert '"/dev/block/by-name/RECOVERY"' not in script
        assert '"recovery.img"' not in script
    banner = 'ui_print("  [1/5] Checking device... goyawifi OK");'
    assert banner in script
    script = script.replace(
        banner,
        banner + "\n"
        'ui_print("  AROMA choices: mode=" + '
        'file_getprop("/tmp/aroma/install-mode.prop", "mode") + '
        '" data=" + '
        'file_getprop("/tmp/aroma/install-wipe.prop", "wipe"));')
    boot_step = ('package_extract_file("boot.img", '
                 '"/dev/block/by-name/KERNEL");')
    assert boot_step in script
    script = script.replace(
        boot_step,
        boot_step + "\n"
        'ui_print("        Verifying boot partition...");\n'
        'run_program("/tmp/install/bin/t110-verify-boot.sh")'
        ' == 0 ||\n'
        '  abort("E3006: Boot partition readback mismatch.");')
    assert script.rstrip().endswith("set_progress(1.000000);")
    script = script.rstrip() + "\n" + (
        'ui_print("  Automatic reboot to system in 15 '
        'seconds...");\n'
        'run_program("/tmp/install/bin/'
        't110-auto-reboot.sh");\n')
    mount = 'mount("f2fs", "EMMC", "/dev/block/by-name/USER", "/data");'
    assert mount in script
    script = script.replace(
        mount,
        mount + "\n"
        'ui_print("        Applying AROMA choices...");\n'
        'run_program("/tmp/install/bin/t110-aroma-apply.sh") == 0 ||\n'
        '  abort("E3005: Failed to apply AROMA choices.");')
    return script


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-zip", required=True,
                    help="text-installer prototype ZIP "
                         "(pack-integrated.py output)")
    ap.add_argument("--home-wizard", action="store_true",
                    help="build 11: ship the home-made "
                         "portrait wizard "
                         "(installer/t110-wizard.c) as "
                         "update-binary instead of the "
                         "AROMA-Next engine; no engine, "
                         "aroma-config or template "
                         "resources in the ZIP")
    ap.add_argument("--aroma-binary", required=False,
                    help="official aroma_installer-arm32 release "
                         "asset, pinned by SHA-256")
    ap.add_argument("--aroma-template-zip", required=False,
                    help="official AROMA-Next-Installer.zip "
                         "release asset, pinned by SHA-256")
    ap.add_argument("--launcher", required=True,
                    help="static ARM ELF launcher built by "
                         "scripts/build-aroma-launcher.sh")
    ap.add_argument("--installer-dir",
                    default=os.path.join(
                        os.path.dirname(os.path.abspath(__file__)),
                        "..", "installer"),
                    help="aroma-config, theme and apply script")
    ap.add_argument("--build-number", type=int, required=True,
                    help="delivery build number, used in the "
                         "output file names (see docs/BUILDS.md)")
    ap.add_argument("--no-recovery-flash", action="store_true",
                    help="ship no recovery.img and do not write "
                         "the RECOVERY partition; keep the "
                         "installed recovery (build 7)")
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    pp = load_module("pack_prototype", "pack-prototype.py")
    report = {"build": args.build_number,
              "installer": "home-wizard" if args.home_wizard
                           else "aroma-next",
              "ani_version": None if args.home_wizard
                             else ANI_VERSION,
              "kernel": "base", "module": None,
              "recovery_flash": not args.no_recovery_flash,
              "partition_writes": [
                  "SYSTEM (block_image_update)",
                  "KERNEL (base boot.img byte-identical)",
                  "USER /data (choices, wallpapers, root scripts)"]
              + ([] if args.no_recovery_flash else
                 ["RECOVERY (re-keyed recovery.img)"]),
              "param_misc_bcb_writes": [],
              "recovery_entry": "hardware keys only "
                                "(Volume Up + Home + Power); "
                                "software reboot to recovery "
                                "sets the sticky PMIC flag "
                                "and can loop recovery/"
                                "Download (docs/RECOVERY.md)",
              "pmic_flag": {
                  "register": "88PM822 PM822_GENERAL_USE_REG "
                              "0xef (kernel drivers/mfd/"
                              "88pm800.c)",
                  "set_by": "reboot cmd 'recovery' writes "
                            "PM822_REBOOT_RECOVERY 0x06",
                  "cleared_by": "normal reboot (no cmd or "
                                "'recovery_done') writes "
                                "PM822_BOOT_BY_RECOVERY_DONE "
                                "0x0c in the reboot notifier "
                                "before restart",
                  "power_off": "SYS_POWER_OFF writes "
                               "BOOT_BY_NONE|SHUTDOWN "
                               "(0xa0), not 0x0c: powering "
                               "off does not clear the "
                               "sticky flag",
                  "procedure": "build 16 wizard "
                               "reboots to system by "
                               "itself 15 seconds after "
                               "a successful install "
                               "with explicit "
                               "recovery_done; never "
                               "software reboot to "
                               "recovery/download"},
              "auto_reboot": {
                  "delay_seconds": 15,
                  "mechanism": "updater-script ends with "
                               "install/bin/"
                               "t110-auto-reboot.sh "
                               "(success path only), "
                               "which only writes /tmp/"
                               "t110-install-ok and "
                               "syncs; the wizard then "
                               "issues one explicit "
                               "LINUX_REBOOT_CMD_"
                               "RESTART2 syscall with "
                               "recovery_done, reported "
                               "RB_AUTOBOOT fallback, "
                               "no racing shell reboot",
                  "cancel": "none after flashing; the "
                            "review screen is the last "
                            "cancel point",
                  "announced": "wizard done screen fr/en "
                               "and updater ui_print",
                  "volume_down": "build 13: on safe "
                                 "screens with no write "
                                 "in progress "
                                 "(orientation, wipe "
                                 "confirmation, review, "
                                 "countdown, failure), "
                                 "Volume- immediately "
                                 "issues the explicit "
                                 "recovery_done reboot "
                                 "to system, never "
                                 "recovery or download; "
                                 "other choice and "
                                 "keyboard screens keep "
                                 "Volume- as downward "
                                 "navigation"}}

    if args.home_wizard:
        aroma_bin = None
    else:
        aroma_bin = open(args.aroma_binary, "rb").read()
        assert sha256(aroma_bin) == ANI_BINARY_SHA256, \
            "AROMA binary SHA-256 pin mismatch"
        check_elf_arm32(aroma_bin)
    report["aroma_binary"] = {
        "size": len(aroma_bin) if aroma_bin else None,
        "sha256": sha256(aroma_bin) if aroma_bin else None,
        "abi": "armeabi-v7a static ELF",
        "source": ANI_RELEASE_URL + "aroma_installer-arm32",
        "orientation": {
            "default_rotation_deg_clockwise":
                DEFAULT_ROTATION_DEG,
            "logical_resolution": "600x1024 portrait",
            "mechanism": "ELF launcher update-binary deletes "
                         "every .aroma-next.conf candidate, "
                         "writes a fresh touch_rot config "
                         "to all of them, verifies by "
                         "reading back and reports the "
                         "count, before execing the engine "
                         "(build 9; first-candidate-only "
                         "let a stale config win)",
            "reason": "goyawifi wizard must start upright "
                      "in portrait, display and touch "
                      "together, no button combo",
            "touch_audit": {
                "sensor": "Zinitix portrait 600x1024 "
                          "(touchscreen-size-x/y in DTS)",
                "framebuffer": "landscape 1024x600",
                "device_orientation": "primary display "
                                      "orientation 270, "
                                      "hwrotation 270, "
                                      "minui ROTATION_LEFT",
                "chosen_touch_rot": DEFAULT_ROTATION_DEG,
                "rejected_touch_rot": 270,
                "persisted_config_keys": ["touch_rot"],
                "calibrate_calls": "no-op in ANI engine",
                "swap_flip_flags": "internal only, no "
                                   "setter or config key",
                "uncertainty": "stock ANI scales raw "
                               "portrait touch to the "
                               "landscape framebuffer "
                               "before rotating, which "
                               "transposes axes on this "
                               "panel; volume keys remain "
                               "the reliable navigation "
                               "until a patched engine or "
                               "hardware coordinate test "
                               "proves otherwise"}}}

    resources = {}
    tdigest = None
    if not args.home_wizard:
        template = zipfile.ZipFile(args.aroma_template_zip)
        tsize, tdigest = pp.file_sha256(
            args.aroma_template_zip)
        assert tdigest == ANI_TEMPLATE_SHA256, \
            "ANI template ZIP SHA-256 pin mismatch"
        for rel in TEMPLATE_RESOURCES:
            resources[META + rel] = template.read(META + rel)
    report["aroma_resources"] = {
        "template_sha256": tdigest,
        "files": sorted(resources),
        "licence": "Apache 2.0 (ANI template), Roboto font "
                   "Apache 2.0; no artwork, plain colours"}

    key, cert, cert_der = pp.ensure_key(args.key_dir)
    report["cert_sha256"] = pp.sha256(cert_der)
    base = zipfile.ZipFile(args.base_zip)
    real_installer = base.read(META + "update-binary")
    check_elf_arm32(real_installer)
    report["update_binary_installer"] = {
        "size": len(real_installer),
        "sha256": sha256(real_installer),
        "source": "real ROM update-binary from the "
                  "text-installer ZIP"}

    aroma_config = open(os.path.join(args.installer_dir,
                                     "aroma-config"), "rb").read()
    theme = open(os.path.join(args.installer_dir, "themes",
                              "note7", "theme.prop"), "rb").read()
    apply_script = open(os.path.join(
        args.installer_dir, "t110-aroma-apply.sh"), "rb").read()
    verify_boot = open(os.path.join(
        args.installer_dir, "t110-verify-boot.sh"), "rb").read()
    auto_reboot = open(os.path.join(
        args.installer_dir, "t110-auto-reboot.sh"), "rb").read()
    assert b"t110-install-ok" in auto_reboot
    assert b"recovery_done" in auto_reboot
    assert b"sleep 15" not in auto_reboot
    assert b"sys.powerctl" not in auto_reboot
    assert b"7e912d574e346d349e0d5ab163547fd57234624218ca" \
        in verify_boot
    launcher = open(args.launcher, "rb").read()
    check_elf_arm32(launcher)
    # Static: no PT_INTERP program header.
    phoff = struct.unpack("<I", launcher[28:32])[0]
    phentsize = struct.unpack("<H", launcher[42:44])[0]
    phnum = struct.unpack("<H", launcher[44:46])[0]
    for i in range(phnum):
        ptype = struct.unpack(
            "<I", launcher[phoff + i * phentsize:
                           phoff + i * phentsize + 4])[0]
        assert ptype != 3, "launcher is not static (PT_INTERP)"
    if args.home_wizard:
        assert b"T110 graphical installer starting" in launcher
        assert b"Orientation confirmed" in launcher
        assert b"t110-install-ok" in launcher
        assert b"recovery_done" in launcher
        assert b"Vol bas: reboot systeme" in launcher
        assert b"Vol-: reboot to system" in launcher
        assert b"Framebuffer first frame drawn" in launcher
        assert b"Text installer fallback" in launcher
        assert b"build 16" in launcher
        assert b"language screen next" in launcher
        assert b"Still waiting on choice screen" in launcher
        assert b"stay in recovery" not in launcher
        assert b"rester en recovery" not in launcher
        assert b"update-binary-engine" not in launcher
    else:
        assert (b"touch_rot=%d" % DEFAULT_ROTATION_DEG) in launcher
        assert b"update-binary-engine" in launcher
        assert b"aroma-launcher.log" in launcher
        assert b"AROMA launcher starting" in launcher
        assert b"t110-install-ok" in launcher
        assert b"Automatic" in launcher
    report["launcher"] = {
        "size": len(launcher), "sha256": sha256(launcher),
        "abi": "armeabi-v7a static ELF, no libc",
        "source": ("installer/t110-wizard.c via "
                   "scripts/build-t110-wizard.sh"
                   if args.home_wizard else
                   "installer/aroma-launcher.c via "
                   "scripts/build-aroma-launcher.sh")}
    updater = aroma_updater_script(
        no_recovery_flash=args.no_recovery_flash).encode()

    rom_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}-aroma.zip")
    skip = {META + "update-binary", META + "updater-script",
            "META-INF/com/android/otacert"}
    if args.no_recovery_flash:
        skip.add("recovery.img")
    exec_attr = (0o100755 & 0xFFFF) << 16
    with zipfile.ZipFile(rom_path, "w", zipfile.ZIP_STORED) as out:
        for item in base.infolist():
            if item.filename in skip:
                continue
            with base.open(item.filename) as src, \
                    out.open(item.filename, "w") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
        entries = [
                (META + "update-binary", launcher),
                (META + "update-binary-installer", real_installer),
                ("install/bin/t110-aroma-apply.sh", apply_script),
                ("install/bin/t110-verify-boot.sh", verify_boot),
                ("install/bin/t110-auto-reboot.sh", auto_reboot)]
        if not args.home_wizard:
            entries[1:1] = [
                (META + "update-binary-engine", aroma_bin),
                (META + "aroma-config", aroma_config),
                (META + "aroma/themes/note7/theme.prop", theme)]
        for name, data in entries:
            info = zipfile.ZipInfo(name)
            info.external_attr = exec_attr
            info.compress_type = zipfile.ZIP_STORED
            out.writestr(info, data)
        for name in sorted(resources):
            out.writestr(name, resources[name])
        out.writestr(META + "updater-script", updater)
        out.writestr("META-INF/com/android/otacert", cert_der)

    # Structure verification before signing.
    check = zipfile.ZipFile(rom_path)
    names = set(check.namelist())
    required = {META + "update-binary",
                META + "update-binary-installer",
                META + "updater-script",
                "install/bin/t110-aroma-apply.sh",
                "install/bin/t110-verify-boot.sh",
                "install/bin/t110-auto-reboot.sh",
                "system.new.dat.br", "boot.img"}
    if not args.home_wizard:
        required |= {META + "update-binary-engine",
                     META + "aroma-config",
                     META + "aroma/themes/note7/theme.prop"}
    if not args.no_recovery_flash:
        required.add("recovery.img")
    assert required <= names, required - names
    if args.no_recovery_flash:
        assert "recovery.img" not in names
    assert check.read(META + "update-binary") == launcher
    if args.home_wizard:
        assert META + "update-binary-engine" not in names
        assert META + "aroma-config" not in names
    else:
        assert sha256(check.read(
            META + "update-binary-engine")) == ANI_BINARY_SHA256
    assert check.read(META + "update-binary-installer") == \
        real_installer
    assert b"/tmp/aroma/install-wipe.prop" in \
        check.read(META + "updater-script")
    assert b"t110-aroma-apply.sh" in \
        check.read(META + "updater-script")
    assert b"t110-verify-boot.sh" in \
        check.read(META + "updater-script")
    assert check.read("install/bin/t110-verify-boot.sh") == \
        verify_boot
    assert b"t110-auto-reboot.sh" in \
        check.read(META + "updater-script")
    assert check.read("install/bin/t110-auto-reboot.sh") == \
        auto_reboot
    if not args.home_wizard:
        assert b"15 seconds" in check.read(
            META + "aroma-config")
        assert b"15 secondes" in check.read(
            META + "aroma-config")
    updater_check = check.read(META + "updater-script")
    for forbidden in (b"/dev/block/by-name/PARAM",
                      b"/misc", b"BCB", b"valid_boot"):
        assert forbidden not in updater_check, forbidden
    if args.no_recovery_flash:
        assert b"/dev/block/by-name/RECOVERY" not in \
            updater_check
        assert b'"recovery.img"' not in updater_check
        assert b"Keeping installed recovery" in updater_check
    boot_data = check.read("boot.img")
    report["boot"] = {
        "size": len(boot_data), "sha256": sha256(boot_data),
        "source": "base boot image byte-identical",
        "write": "package_extract_file to "
                 "/dev/block/by-name/KERNEL, same call "
                 "as the base OTA, then readback "
                 "SHA-256 verified by "
                 "install/bin/t110-verify-boot.sh, "
                 "updater aborts on mismatch"}
    assert report["boot"]["sha256"] == (
        "7e912d574e346d349e0d5ab163547fd57234624218ca108"
        "ac200334b829045b2")
    report["structure"] = sorted(
        n for n in names if n.startswith("META-INF/"))

    los_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}"
        "-aroma-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = pp.whole_file_sign(rom_path, key, cert)
    size, digest = pp.file_sha256(rom_path)
    report["rom_zip_aroma"] = {
        "size": size, "sha256": digest,
        "pkcs7_signature_bytes": sig_len,
        "whole_file_signed": True,
        "for_recovery": "matching re-keyed recovery"}
    tkey, tcert, _ = pp.fetch_testkey(args.key_dir)
    tsig_len = pp.whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = pp.file_sha256(los_path)
    report["rom_zip_aroma_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "for_recovery": "base LineageOS Recovery (public AOSP "
                        "testkey, no authenticity guarantee)"}
    region = pp.signed_region_sha256(rom_path)
    assert region == pp.signed_region_sha256(los_path)
    report["signed_region_sha256"] = region
    with open(os.path.join(args.out_dir, "aroma-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps({k: report[k] for k in
                      ("build", "installer", "ani_version", "aroma_binary",
                       "rom_zip_aroma",
                       "rom_zip_aroma_losrecovery",
                       "signed_region_sha256")}, indent=2))


if __name__ == "__main__":
    main()
