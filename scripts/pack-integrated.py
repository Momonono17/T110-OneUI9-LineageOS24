#!/usr/bin/env python3
"""Pack the integrated-system prototype ZIPs (no Magisk module).

The One UI layer is inside the rebuilt EROFS system image
(scripts/rebuild-system.py), so this packer only assembles the
OTA ZIP around it: base boot image byte-identical (base kernel,
Magisk ramdisk preserved; the compiled kernel panicked on first
hardware test and stays out), re-keyed recovery, pretty One UI
style installer output, Note 7 wallpapers also copied to
/data/media/0/Pictures/Wallpapers/Note7 on install so the
wallpaper picker sees them, and the usual two whole-file signed
variants (our key for our recovery, public AOSP testkey for the
base LineageOS Recovery) with byte-identical signed regions.

No module is installed into /data/adb/modules: nothing shows in
the Magisk module list and a factory reset cannot erase the
layer. Private keys and ZIPs stay outside the repository.
Untested until flashed on hardware.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import lzma
import os
import shutil
import subprocess
import zipfile


def load_pack_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pack-prototype.py")
    spec = importlib.util.spec_from_file_location("pack_prototype",
                                                  path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UPDATER = """assert(getprop("ro.product.device") == "goya" || getprop("ro.build.product") == "goya" ||
       getprop("ro.product.device") == "goyawifi" || getprop("ro.build.product") == "goyawifi" ||
       getprop("ro.product.device") == "goya3g" || getprop("ro.build.product") == "goya3g" || abort("E3004: This package is for device: goya,goyawifi,goya3g; this device is " + getprop("ro.product.device") + "."););
ui_print(" ");
ui_print("  ========================================");
ui_print("        T110  One UI 9.0  for SM-T110");
ui_print("     Samsung experience, integrated system");
ui_print("  ========================================");
ui_print(" ");
ui_print("  [1/5] Checking device... goyawifi OK");
show_progress(0.050000, 0);
package_extract_dir("install", "/tmp/install");
set_metadata_recursive("/tmp/install", "uid", 0, "gid", 0, "dmode", 0755, "fmode", 0644);
set_metadata_recursive("/tmp/install/bin", "uid", 0, "gid", 0, "dmode", 0755, "fmode", 0755);
run_program("/tmp/install/bin/backuptool.sh", "backup", "/dev/block/by-name/SYSTEM", "erofs");
ui_print("  [2/5] Installing system (One UI 9.0 integrated)...");
ui_print("        SystemUI - Settings - SetupWizard - Launcher");
show_progress(0.750000, 0);
block_image_update("/dev/block/by-name/SYSTEM", package_extract_file("system.transfer.list"), "system.new.dat.br", "system.patch.dat") ||
  abort("E1001: Failed to update system image.");
show_progress(0.050000, 10);
run_program("/tmp/install/bin/backuptool.sh", "restore", "/dev/block/by-name/SYSTEM", "erofs");
ui_print("  [3/5] Installing boot (Magisk root built in)...");
package_extract_file("boot.img", "/dev/block/by-name/KERNEL");
show_progress(0.050000, 10);
ui_print("  [4/5] Note 7 wallpapers to Pictures...");
mount("f2fs", "EMMC", "/dev/block/by-name/USER", "/data");
package_extract_dir("wallpapers", "/data/media/0/Pictures/Wallpapers/Note7");
run_program("/sbin/mkdir", "-p", "/data/adb/post-fs-data.d", "/data/adb/service.d");
package_extract_file("mandatory-root.sh", "/data/adb/post-fs-data.d/t110-mandatory-root.sh");
package_extract_file("mandatory-root.sh", "/data/adb/service.d/t110-mandatory-root.sh");
set_metadata("/data/adb/post-fs-data.d/t110-mandatory-root.sh", "uid", 0, "gid", 0, "mode", 0755);
set_metadata("/data/adb/service.d/t110-mandatory-root.sh", "uid", 0, "gid", 0, "mode", 0755);
set_metadata_recursive("/data/media/0/Pictures/Wallpapers/Note7", "uid", 1023, "gid", 1023, "dmode", 0775, "fmode", 0664);
unmount("/data");
ui_print("  [5/5] Matching recovery (same signing key)...");
package_extract_file("recovery.img", "/dev/block/by-name/RECOVERY");
show_progress(0.050000, 10);
ui_print(" ");
ui_print("  ========================================");
ui_print("        Installation complete");
ui_print("        First boot can take 10-15 minutes");
ui_print("  ========================================");
ui_print(" ");
set_progress(1.000000);
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-zip", required=True)
    ap.add_argument("--integrated-dir", required=True,
                    help="rebuild-system.py output directory")
    ap.add_argument("--wallpapers-dir")
    ap.add_argument("--mandatory-root-script",
                    help="scripts/mandatory-root.sh, installed to "
                         "post-fs-data.d and service.d")
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--verbose-boot", action="store_true",
                    help="OpenCore-style verbose kernel console: "
                         "drop quiet, loglevel=7, cursor on. "
                         "Kernel and Magisk ramdisk stay "
                         "byte-identical; only the boot image "
                         "cmdline changes.")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    pp = load_pack_module()
    report = {"kernel": "base", "module": None,
              "integrated_system": True}

    key, cert, cert_der = pp.ensure_key(args.key_dir)
    report["cert_sha256"] = pp.sha256(cert_der)
    base = zipfile.ZipFile(args.base_zip)

    # Boot: base kernel + Magisk ramdisk byte-identical. With
    # --verbose-boot only the cmdline changes (docs/BOOTLOG.md).
    boot = base.read("boot.img")
    kernel, ramdisk, cmdline, addrs, name = pp.parse_boot(boot)
    entries = pp.cpio_entries(lzma.decompress(ramdisk))
    names = [e[0] for e in entries]
    assert ".backup/.magisk" in names
    if args.verbose_boot:
        verbose = (cmdline.replace(b"quiet ", b"")
                   .replace(b"loglevel=0", b"loglevel=7")
                   .replace(b"vt.global_cursor_default=0",
                            b"vt.global_cursor_default=1"))
        assert b"quiet" not in verbose and b"loglevel=7" in verbose
        boot = pp.pack_boot(kernel, ramdisk, verbose, addrs,
                            name=name)
        report["verbose_boot"] = verbose.decode()
    report["boot"] = {"size": len(boot), "sha256": pp.sha256(boot),
                      "source": "base kernel and Magisk ramdisk, "
                                "byte-identical"
                                + ("; verbose cmdline"
                                   if args.verbose_boot else
                                   "; base image byte-identical")}
    with open(os.path.join(args.out_dir, "boot-t110-oneui9.img"),
              "wb") as fh:
        fh.write(boot)

    # Recovery: re-keyed, our certificate only.
    rec = base.read("recovery.img")
    rkernel, rramdisk, rcmd, raddrs, rname = pp.parse_boot(rec)
    rentries = pp.cpio_entries(lzma.decompress(rramdisk))
    ota = io.BytesIO()
    with zipfile.ZipFile(ota, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("releasekey.x509.pem", open(cert, "rb").read())
    replaced = False
    for e in rentries:
        if e[0] == "system/etc/security/otacerts.zip":
            e[2] = ota.getvalue()
            replaced = True
    assert replaced
    new_rramdisk = lzma.compress(
        pp.cpio_build(rentries), format=lzma.FORMAT_XZ,
        check=lzma.CHECK_CRC32,
        filters=[{"id": lzma.FILTER_ARMTHUMB},
                 {"id": lzma.FILTER_LZMA2, "preset": 9}])
    # Preserve the base header name ("goyawifi"). Earlier packs
    # silently replaced it with the pack_boot default; build 7
    # does not flash recovery at all, but a future recovery
    # image must not carry that gratuitous header difference.
    new_rec = pp.pack_boot(rkernel, new_rramdisk, rcmd, raddrs,
                           name=rname)
    assert len(new_rec) <= pp.RECOVERY_PARTITION
    report["recovery"] = {"size": len(new_rec),
                          "sha256": pp.sha256(new_rec),
                          "header_name": rname.decode(),
                          "otacerts": ["releasekey.x509.pem"]}
    with open(os.path.join(args.out_dir, "recovery-t110-oneui9.img"),
              "wb") as fh:
        fh.write(new_rec)

    dat = os.path.join(args.integrated_dir, "system.new.dat.br")
    transfer = os.path.join(args.integrated_dir,
                            "system.transfer.list")
    rebuild_report = os.path.join(args.integrated_dir,
                                  "rebuild-report.json")
    if os.path.exists(rebuild_report):
        report["rebuild"] = json.load(open(rebuild_report))

    rom_path = os.path.join(args.out_dir, "t110-oneui9-prototype.zip")
    skip = {"boot.img", "recovery.img", "system.new.dat.br",
            "system.transfer.list",
            "META-INF/com/google/android/updater-script",
            "META-INF/com/android/otacert"}
    with zipfile.ZipFile(rom_path, "w", zipfile.ZIP_STORED) as out:
        for item in base.infolist():
            if item.filename in skip:
                continue
            with base.open(item.filename) as src, \
                    out.open(item.filename, "w") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
        out.write(dat, "system.new.dat.br")
        out.write(transfer, "system.transfer.list")
        out.writestr("boot.img", boot)
        out.writestr("recovery.img", new_rec)
        if args.wallpapers_dir:
            for name in sorted(os.listdir(args.wallpapers_dir)):
                if name.lower().endswith((".jpg", ".jpeg", ".png")):
                    out.write(os.path.join(args.wallpapers_dir, name),
                              f"wallpapers/{name}")
        if args.mandatory_root_script:
            out.write(args.mandatory_root_script, "mandatory-root.sh")
            report["mandatory_root_script"] = {
                "sha256": pp.sha256(
                    open(args.mandatory_root_script, "rb").read())}
        out.writestr("META-INF/com/google/android/updater-script",
                     UPDATER)
        out.writestr("META-INF/com/android/otacert", cert_der)

    los_path = os.path.join(
        args.out_dir, "t110-oneui9-prototype-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = pp.whole_file_sign(rom_path, key, cert)
    size, digest = pp.file_sha256(rom_path)
    report["rom_zip"] = {"size": size, "sha256": digest,
                         "pkcs7_signature_bytes": sig_len,
                         "whole_file_signed": True,
                         "for_recovery": "matching re-keyed recovery"}
    tkey, tcert, tcert_der = pp.fetch_testkey(args.key_dir)
    tsig_len = pp.whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = pp.file_sha256(los_path)
    report["rom_zip_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "for_recovery": "base LineageOS Recovery (public AOSP "
                        "testkey, no authenticity guarantee)"}
    region = pp.signed_region_sha256(rom_path)
    assert region == pp.signed_region_sha256(los_path)
    report["signed_region_sha256"] = region
    with open(os.path.join(args.out_dir, "prototype-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps({k: report[k] for k in
                      ("kernel", "module", "boot", "rom_zip",
                       "rom_zip_losrecovery",
                       "signed_region_sha256")}, indent=2))


if __name__ == "__main__":
    main()
