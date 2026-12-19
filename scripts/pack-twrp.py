#!/usr/bin/env python3
"""Pack a flashable TWRP recovery ZIP for goyawifi (SM-T110).

The recovery image itself is the unmodified TWRP 3.7.0 build from
the samsung-goya project (device tree
samsung-goya/twrp_device_samsung_goyawifi, manifest branch twrp-11),
pinned by SHA-256 below and fetched at pack time; it is never
committed to this repository. Modifying a tested recovery ramdisk
just to rebrand it would risk breaking touch, display or mounting,
so the image ships byte-identical to upstream.

What this script adds is only the delivery vehicle: a small
whole-file signed ZIP, flashable from the current recovery, whose
edify script writes the image to the RECOVERY partition
(/dev/block/mmcblk0p9, 16 MiB) and nothing else. Two variants with
byte-identical signed regions: project key for the re-keyed
LineageOS Recovery, public AOSP testkey for the base LineageOS
Recovery (no authenticity guarantee). Once TWRP is installed it
does not verify ZIP signatures by default, so later builds flash
without this dance.

The installer deliberately does not reboot: on this tablet,
rebooting into recovery from the OS sets a sticky PMIC flag
(PM822_REBOOT_RECOVERY) that S-BOOT honours until cleared, which
can trap the device in recovery/Download loops. Enter recovery
with the hardware keys (Volume Up + Home + Power) instead.

Private keys and produced ZIPs stay outside this repository.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import struct
import urllib.request
import zipfile

META = "META-INF/com/google/android/"
TWRP_TAG = "twrp-goyawifi-16"
TWRP_URL = ("https://github.com/samsung-goya/"
            "twrp_device_samsung_goyawifi/releases/download/"
            + TWRP_TAG + "/twrp-goyawifi.img")
# Digest published by GitHub for the release asset, verified
# against the downloaded file at pack time.
TWRP_SHA256 = ("3b78111d9e3e598fdb60122952521156d1b5b495d4b533819"
               "8158282bc8aa926")
TWRP_SIZE = 15675392
RECOVERY_PARTITION_SIZE = 16 * 1024 * 1024
RECOVERY_DEVICE = "/dev/block/mmcblk0p9"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_pack_prototype():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pack-prototype.py")
    spec = importlib.util.spec_from_file_location("pack_prototype",
                                                  path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_boot_image(data):
    assert data[:8] == b"ANDROID!", "not an Android boot image"
    ks, ka, rs, ra, ss, sa, tags, page, osv, hv = struct.unpack(
        "<10I", data[8:48])
    assert page == 2048 and hv == 0, (page, hv)
    assert ka == 0x10008000 and ra == 0x11000000, (hex(ka), hex(ra))
    name = data[48:64].split(b"\0")[0]
    assert name == b"goyawifi", name
    total = page + ((ks + page - 1) // page) * page + rs
    assert total <= len(data), (total, len(data))
    assert len(data) <= RECOVERY_PARTITION_SIZE, len(data)
    return {"kernel_size": ks, "ramdisk_size": rs, "page": page,
            "name": name.decode()}


def updater_script(build):
    return f"""ui_print("========================================");
ui_print("  TWRP 3.7.0 recovery - build {build}");
ui_print("  Galaxy Tab 3 Lite SM-T110 (goyawifi)");
ui_print("  Recovery image: samsung-goya project,");
ui_print("  shipped unmodified, pinned by SHA-256.");
ui_print("========================================");
assert(getprop("ro.product.device") == "goyawifi" ||
       getprop("ro.build.product") == "goyawifi" ||
       abort("This package is for goyawifi (SM-T110) only."));
ui_print("[1/2] Writing TWRP to RECOVERY partition...");
package_extract_file("recovery.img", "{RECOVERY_DEVICE}");
ui_print("[2/2] Done. Nothing else was touched:");
ui_print("  boot, system and data are unchanged.");
ui_print("");
ui_print("Now power off, then start recovery with");
ui_print("Volume Up + Home + Power. Do not use a");
ui_print("software reboot-to-recovery on this tablet:");
ui_print("it sets a sticky PMIC flag that can trap");
ui_print("the device in recovery/Download loops.");
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-number", type=int, required=True)
    ap.add_argument("--twrp-img",
                    help="local twrp-goyawifi.img; downloaded "
                         "from the pinned release if omitted")
    ap.add_argument("--installer-zip", required=True,
                    help="a previous build ZIP to take the real "
                         "edify update-binary from")
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    pp = load_pack_prototype()
    os.makedirs(args.out_dir, exist_ok=True)

    if args.twrp_img:
        img = open(args.twrp_img, "rb").read()
    else:
        with urllib.request.urlopen(TWRP_URL) as resp:
            img = resp.read()
    assert len(img) == TWRP_SIZE, len(img)
    assert sha256(img) == TWRP_SHA256, sha256(img)
    header = check_boot_image(img)

    src = zipfile.ZipFile(args.installer_zip)
    installer = src.read(META + "update-binary-installer")
    assert installer[:4] == b"\x7fELF"

    key, cert, cert_der = pp.ensure_key(args.key_dir)

    report = {"build": args.build_number,
              "twrp": {"version": "3.7.0", "tag": TWRP_TAG,
                       "source": TWRP_URL, "size": len(img),
                       "sha256": TWRP_SHA256, "header": header,
                       "modified": False},
              "recovery_device": RECOVERY_DEVICE,
              "recovery_partition_size": RECOVERY_PARTITION_SIZE}

    rom_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}-twrp.zip")
    exec_attr = (0o100755 & 0xFFFF) << 16
    with zipfile.ZipFile(rom_path, "w",
                         zipfile.ZIP_DEFLATED) as out:
        info = zipfile.ZipInfo(META + "update-binary")
        info.external_attr = exec_attr
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, installer)
        out.writestr(META + "updater-script",
                     updater_script(args.build_number))
        info = zipfile.ZipInfo("recovery.img")
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, img)
        out.writestr("META-INF/com/android/otacert", cert_der)

    check = zipfile.ZipFile(rom_path)
    assert check.testzip() is None
    assert check.read("recovery.img") == img
    assert check.read(META + "update-binary") == installer
    assert RECOVERY_DEVICE.encode() in check.read(
        META + "updater-script")

    los_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}"
        "-twrp-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = pp.whole_file_sign(rom_path, key, cert)
    size, digest = pp.file_sha256(rom_path)
    report["zip"] = {"size": size, "sha256": digest,
                     "pkcs7_signature_bytes": sig_len,
                     "whole_file_signed": True,
                     "for_recovery": "matching re-keyed recovery"}
    tkey, tcert, _ = pp.fetch_testkey(args.key_dir)
    tsig_len = pp.whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = pp.file_sha256(los_path)
    report["zip_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "for_recovery": "base LineageOS Recovery (public AOSP "
                        "testkey, no authenticity guarantee)"}
    region = pp.signed_region_sha256(rom_path)
    assert region == pp.signed_region_sha256(los_path)
    report["signed_region_sha256"] = region
    with open(os.path.join(args.out_dir, "twrp-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
