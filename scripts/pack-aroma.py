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
      install/bin/t110-aroma-apply.sh, then flashes as before.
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
as update-binary-engine. The wizard therefore starts
upright in logical 600x1024 portrait (home button at the
bottom), display and touch rotated together, no button
combo. If engine extraction fails, the launcher falls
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

# goyawifi default orientation: 270 degrees clockwise from
# the panel's native landscape gives an upright 600x1024
# portrait wizard (home button at the bottom). The engine
# rotates display and touch together at this setting.
DEFAULT_ROTATION_DEG = 270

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


def aroma_updater_script():
    """Text-installer Edify plus AROMA choice application."""
    pi = load_module("pack_integrated", "pack-integrated.py")
    script = pi.UPDATER
    banner = 'ui_print("  [1/5] Checking device... goyawifi OK");'
    assert banner in script
    script = script.replace(
        banner,
        banner + "\n"
        'ui_print("  AROMA choices: mode=" + '
        'file_getprop("/tmp/aroma/install-mode.prop", "mode") + '
        '" data=" + '
        'file_getprop("/tmp/aroma/install-wipe.prop", "wipe"));')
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
    ap.add_argument("--aroma-binary", required=True,
                    help="official aroma_installer-arm32 release "
                         "asset, pinned by SHA-256")
    ap.add_argument("--aroma-template-zip", required=True,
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
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    pp = load_module("pack_prototype", "pack-prototype.py")
    report = {"build": args.build_number,
              "installer": "aroma-next", "ani_version": ANI_VERSION,
              "kernel": "base", "module": None}

    aroma_bin = open(args.aroma_binary, "rb").read()
    assert sha256(aroma_bin) == ANI_BINARY_SHA256, \
        "AROMA binary SHA-256 pin mismatch"
    check_elf_arm32(aroma_bin)
    report["aroma_binary"] = {
        "size": len(aroma_bin), "sha256": sha256(aroma_bin),
        "abi": "armeabi-v7a static ELF",
        "source": ANI_RELEASE_URL + "aroma_installer-arm32",
        "orientation": {
            "default_rotation_deg_clockwise":
                DEFAULT_ROTATION_DEG,
            "logical_resolution": "600x1024 portrait",
            "mechanism": "ELF launcher update-binary writes "
                         "touch_rot into the first "
                         ".aroma-next.conf candidate "
                         "before execing the engine",
            "reason": "goyawifi wizard must start upright "
                      "in portrait, display and touch "
                      "together, no button combo"}}

    template = zipfile.ZipFile(args.aroma_template_zip)
    tsize, tdigest = pp.file_sha256(args.aroma_template_zip)
    assert tdigest == ANI_TEMPLATE_SHA256, \
        "ANI template ZIP SHA-256 pin mismatch"
    resources = {}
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
    assert (b"touch_rot=%d" % DEFAULT_ROTATION_DEG) in launcher
    assert b"update-binary-engine" in launcher
    assert b"aroma-launcher.log" in launcher
    assert b"AROMA launcher starting" in launcher
    report["launcher"] = {
        "size": len(launcher), "sha256": sha256(launcher),
        "abi": "armeabi-v7a static ELF, no libc",
        "source": "installer/aroma-launcher.c via "
                  "scripts/build-aroma-launcher.sh"}
    updater = aroma_updater_script().encode()

    rom_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}-aroma.zip")
    skip = {META + "update-binary", META + "updater-script",
            "META-INF/com/android/otacert"}
    exec_attr = (0o100755 & 0xFFFF) << 16
    with zipfile.ZipFile(rom_path, "w", zipfile.ZIP_STORED) as out:
        for item in base.infolist():
            if item.filename in skip:
                continue
            with base.open(item.filename) as src, \
                    out.open(item.filename, "w") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
        for name, data in (
                (META + "update-binary", launcher),
                (META + "update-binary-engine", aroma_bin),
                (META + "update-binary-installer", real_installer),
                (META + "aroma-config", aroma_config),
                (META + "aroma/themes/note7/theme.prop", theme),
                ("install/bin/t110-aroma-apply.sh", apply_script)):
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
                META + "update-binary-engine",
                META + "update-binary-installer",
                META + "updater-script",
                META + "aroma-config",
                META + "aroma/themes/note7/theme.prop",
                "install/bin/t110-aroma-apply.sh",
                "system.new.dat.br", "boot.img", "recovery.img"}
    assert required <= names, required - names
    assert check.read(META + "update-binary") == launcher
    assert sha256(check.read(
        META + "update-binary-engine")) == ANI_BINARY_SHA256
    assert check.read(META + "update-binary-installer") == \
        real_installer
    assert b"/tmp/aroma/install-wipe.prop" in \
        check.read(META + "updater-script")
    assert b"t110-aroma-apply.sh" in \
        check.read(META + "updater-script")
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
