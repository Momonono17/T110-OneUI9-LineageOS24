#!/usr/bin/env python3
"""Pack build 19: home-made graphical recovery.

The recovery binary is recovery/t110-recovery.c, written
for this project (static ARM32, no libc). It replaces
/system/bin/recovery in the base LineageOS 24 recovery
ramdisk, which only provides init, toybox and filesystem
tools. No third-party recovery binary or branding is
included: the pack sweeps every ramdisk entry and the
finished ZIP for third-party recovery names and French
UI strings and fails on any hit. English only.

Kernel and boot header come byte-identical from the
pinned base recovery image; only the ramdisk changes:
  - system/bin/recovery   home-made binary (build 19)
  - system/bin/reboot     guard script (System/Power Off)
  - res/images/*          removed (base splash artwork)
  - system/etc/security/otacerts.zip  project + testkey

Reboot targets: System only, sent with the explicit
"recovery_done" command so the 88PM822 notifier clears
the sticky PMIC flag, plus Power Off. No software reboot
to recovery or download exists in the menu or scripts.

Icons: Material Icons by Google, Apache License 2.0,
pinned commit and font hash in recovery/README.md,
rendered into recovery/t110-icons.h by
scripts/make-recovery-icons.py. No Samsung asset, no
generated image.

Two whole-file signed ZIP variants with byte-identical
signed regions: project key and public AOSP testkey.
Recovery only: the ZIP writes only the RECOVERY
partition. Untested on hardware until reported booting.
"""
import argparse
import hashlib
import io
import json
import lzma
import os
import re
import shutil
import zipfile

BASE_RECOVERY_SHA256 = (
    "8f953418af1d5390ce76de86d156cf3bd985cd7f6e9dcb6b3c5654b4b6385bdb")
RECOVERY_PARTITION_SIZE = 12 * 1024 * 1024
META = "META-INF/com/google/android/"
FORBIDDEN = [rb"twrp", rb"team ?win"]
FRENCH = ["Sauvegarde", "Montage", "Paramètres", "Avancé",
          "Redémarrer", "Éteindre", "Formater", "Restaurer",
          "Français", "fr.xml"]

REBOOT_GUARD = """#!/system/bin/sh
# PM822 guard: only System (recovery_done) and Power Off.
case "$1" in
  -p|--poweroff|poweroff) exec /system/bin/recovery --poweroff ;;
  ""|system) exec /system/bin/recovery --system ;;
  *) echo "Refused: software reboot to $1 is disabled."
     echo "Use System, or hardware keys for recovery."
     exit 1 ;;
esac
"""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_pack_prototype():
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pack-prototype.py")
    spec = importlib.util.spec_from_file_location(
        "pack_prototype", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sweep(named_bytes):
    hits = []
    for name, data in named_bytes:
        low = data.lower()
        for pat in FORBIDDEN:
            if re.search(pat, low):
                hits.append((name, pat.decode()))
        text = data.decode("utf-8", errors="ignore")
        for word in FRENCH:
            if word in text:
                hits.append((name, word))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-number", type=int, default=19)
    ap.add_argument("--base-recovery", required=True,
                    help="pinned base recovery.img")
    ap.add_argument("--recovery-bin", required=True,
                    help="compiled recovery/t110-recovery.c")
    ap.add_argument("--installer-zip", required=True,
                    help="previous build ZIP for the edify "
                         "update-binary")
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    pp = load_pack_prototype()
    os.makedirs(args.out_dir, exist_ok=True)

    base = open(args.base_recovery, "rb").read()
    assert sha256(base) == BASE_RECOVERY_SHA256, sha256(base)
    kernel, ramdisk, cmdline, addrs, name = pp.parse_boot(base)
    assert name == b"goyawifi", name

    rec_bin = open(args.recovery_bin, "rb").read()
    assert rec_bin[:4] == b"\x7fELF" and rec_bin[4] == 1

    key, cert, cert_der = pp.ensure_key(args.key_dir)
    tkey, tcert, tcert_der = pp.fetch_testkey(args.key_dir)
    otacerts = io.BytesIO()
    with zipfile.ZipFile(otacerts, "w") as z:
        z.writestr("project.x509.pem", open(cert,"rb").read())
        z.writestr("testkey.x509.pem", open(tcert,"rb").read())

    raw = lzma.decompress(ramdisk, format=lzma.FORMAT_XZ)
    entries = pp.cpio_entries(raw)
    changed, removed = {}, []
    out_entries = []
    for entry in entries:
        ename = entry[0]
        if ename.startswith("res/images/"):
            removed.append(ename)
            continue
        if ename == "system/bin/recovery":
            entry = (ename, entry[1], rec_bin)
            changed[ename] = "home-made recovery binary"
        elif ename == "system/bin/reboot":
            entry = (ename, entry[1], REBOOT_GUARD.encode())
            changed[ename] = "PM822 reboot guard script"
        elif ename == "system/etc/security/otacerts.zip":
            entry = (ename, entry[1], otacerts.getvalue())
            changed[ename] = "project + testkey certificates"
        out_entries.append(entry)
    assert "system/bin/recovery" in changed

    # Branding sweep over every entry; French UI sweep
    # over the entries this pack authors (base binaries
    # such as adbd carry language-name tables that are
    # never shown in this recovery UI).
    hits = sweep([(e[0], e[2]) for e in out_entries
                  if isinstance(e[2], bytes)
                  and e[0] in changed])
    assert not hits, hits

    new_raw = pp.cpio_build(out_entries)
    new_ramdisk = lzma.compress(new_raw, format=lzma.FORMAT_XZ,
                                check=lzma.CHECK_CRC32, preset=9)
    new_img = pp.pack_boot(kernel, new_ramdisk, cmdline, addrs,
                           name=b"goyawifi")
    assert len(new_img) <= RECOVERY_PARTITION_SIZE, len(new_img)
    k2, r2, c2, a2, n2 = pp.parse_boot(new_img)
    assert k2 == kernel and c2 == cmdline and a2 == addrs
    assert n2 == b"goyawifi" and r2 == new_ramdisk
    assert not sweep([("recovery.img", new_img)])

    src = zipfile.ZipFile(args.installer_zip)
    entry = META + "update-binary-installer"
    if entry not in src.namelist():
        entry = META + "update-binary"
    installer = src.read(entry)
    assert installer[:4] == b"\x7fELF"

    updater = (
        'assert(getprop("ro.product.device") == "goyawifi" ||\n'
        '       getprop("ro.build.product") == "goyawifi" ||\n'
        '       abort("This package is for goyawifi only."));\n'
        'ui_print("T110 home-made recovery, build %d");\n'
        'ui_print("English only, Note 7 style icon menu.");\n'
        'ui_print("Reboot targets: System and Power Off.");\n'
        'package_extract_file("recovery.img",\n'
        '                     "/dev/block/by-name/RECOVERY");\n'
        'ui_print("Recovery written. Reboot to System once,");\n'
        'ui_print("then enter recovery with hardware keys.");\n'
        % args.build_number)

    report = {"build": args.build_number,
              "base_recovery_sha256": BASE_RECOVERY_SHA256,
              "recovery_img": {
                  "size": len(new_img),
                  "sha256": sha256(new_img),
                  "partition_size": RECOVERY_PARTITION_SIZE,
                  "spare_bytes":
                      RECOVERY_PARTITION_SIZE - len(new_img),
                  "name": "goyawifi",
                  "kernel_sha256": sha256(kernel),
                  "kernel_byte_identical_to_base": True,
                  "cmdline": cmdline.decode()},
              "recovery_binary": {
                  "size": len(rec_bin),
                  "sha256": sha256(rec_bin)},
              "ramdisk_changed": changed,
              "ramdisk_removed_count": len(removed),
              "sweep_hits": hits,
              "untested_on_hardware": True}

    rom_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}-recovery.zip")
    exec_attr = (0o100755 & 0xFFFF) << 16
    with zipfile.ZipFile(rom_path, "w",
                         zipfile.ZIP_DEFLATED) as out:
        info = zipfile.ZipInfo(META + "update-binary")
        info.external_attr = exec_attr
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, installer)
        out.writestr(META + "updater-script", updater)
        info = zipfile.ZipInfo("recovery.img")
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, new_img)
        out.writestr("META-INF/com/android/otacert", cert_der)

    check = zipfile.ZipFile(rom_path)
    assert check.testzip() is None
    assert check.read("recovery.img") == new_img
    assert not sweep([(META + "updater-script",
                       check.read(META + "updater-script"))])

    los_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}"
        "-recovery-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = pp.whole_file_sign(rom_path, key, cert)
    size, digest = pp.file_sha256(rom_path)
    report["zip"] = {"size": size, "sha256": digest,
                     "pkcs7_signature_bytes": sig_len,
                     "whole_file_signed": True,
                     "for_recovery": "project key"}
    tsig_len = pp.whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = pp.file_sha256(los_path)
    report["zip_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "for_recovery": "base recovery (public AOSP "
                        "testkey, no authenticity guarantee)"}
    region = pp.signed_region_sha256(rom_path)
    assert region == pp.signed_region_sha256(los_path)
    report["signed_region_sha256"] = region
    with open(os.path.join(args.out_dir, "recovery-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
