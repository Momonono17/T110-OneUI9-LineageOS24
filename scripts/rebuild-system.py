#!/usr/bin/env python3
"""Rebuild the base EROFS system image with the One UI layer inside.

Why: the first hardware test booted plain LineageOS because the
One UI layer lived in a Magisk module under /data, which a factory
reset erases and which shows up in the Magisk module list. This
script integrates everything into the system image itself, so
there is no module at all: nothing to see in Magisk, nothing for a
factory reset to erase, and the Samsung boot animation, SystemUI,
Settings, SetupWizard, launcher, libraries, Magisk manager,
T110 Settings and wallpapers are simply part of /system.

Method, honestly:
- Extracts the pinned base system image (fsck.erofs --extract).
  The extraction filesystem cannot hold every uid/gid, so files
  whose group was lost are re-queried against the original image
  (dump.erofs --path) and their real uid/gid/mode restored in the
  tar stream fed to mkfs.erofs. SELinux labels are regenerated
  from the merged plat/product/system_ext/vendor file_contexts
  shipped in the image itself; the base boots permissive, but the
  labels are still written. Known file capabilities (ping,
  run-as) are restored as security.capability xattrs.
- Applies the payload: prepared Samsung SystemUI/Settings/
  SecSetupWizard APKs (scripts/prepare-*.py), framework subset
  and shim jars declared as shared libraries, priv-app
  allowlists, One UI Home, batch-1 libraries, Magisk manager as
  a priv-app (system apps cannot be uninstalled), T110 Settings,
  Samsung-style portrait boot animation over the LineageOS one in
  product/media, Note 7 wallpapers, adblock hosts shipped
  disabled, One UI build properties. LineageSetupWizard is
  removed so exactly one wizard competes for HOME. Stale oat
  directories of replaced apps are removed.
- Rebuilds EROFS (lz4, as the base) and refuses to emit an image
  larger than the SYSTEM partition (1,594,884,096 bytes,
  BoardConfig). Emits system.new.dat.br + system.transfer.list
  for block_image_update: every block is "new", brotli over the
  block-padded image.

Nothing proprietary is committed; every payload input is a local
file prepared from pinned donors. Untested until flashed: the
rebuilt image has never booted, and SecSetupWizard is first-boot
critical (CSC-driven step sequence, unknown on this ROM).
"""
import argparse
import concurrent.futures
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import tarfile
import zipfile

SYSTEM_PARTITION = 1594884096
BLOCK = 4096
CAPS = {
    # path -> capability bitmask (permitted+effective), AOSP fs_config
    "system/bin/ping": 1 << 13,    # CAP_NET_RAW
    "system/bin/ping6": 1 << 13,   # CAP_NET_RAW
    "system/bin/run-as": (1 << 6) | (1 << 7),  # SETGID|SETUID
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def query_metadata(image, rel):
    out = subprocess.run(["dump.erofs", f"--path=/{rel}", image],
                         capture_output=True, text=True)
    m = re.search(r"Uid: (\d+)\s+Gid: (\d+)\s+Access: 0([0-7]+)",
                  out.stdout)
    if not m:
        return rel, None
    return rel, (int(m.group(1)), int(m.group(2)),
                 int(m.group(3), 8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-system-img", required=True)
    ap.add_argument("--systemui-dir", required=True)
    ap.add_argument("--settings-dir", required=True)
    ap.add_argument("--setupwizard-dir", required=True)
    ap.add_argument("--launcher", required=True)
    ap.add_argument("--magisk-manager", required=True,
                    help="modified Magisk manager APK (priv-app)")
    ap.add_argument("--t110-settings", required=True)
    ap.add_argument("--bootanimation", required=True)
    ap.add_argument("--donor-lib-dir", required=True)
    ap.add_argument("--adblock-hosts")
    ap.add_argument("--wallpapers-dir",
                    help="directory of wallpaper image files")
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.work_dir, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)
    report = {"integrated": {}, "removed": []}

    rootfs = os.path.join(args.work_dir, "rootfs")
    if not os.path.isdir(os.path.join(rootfs, "system")):
        subprocess.run(["fsck.erofs", f"--extract={rootfs}",
                        "--preserve", args.base_system_img],
                       check=True, capture_output=True)

    def assert_armv7_only(src, rel):
        # Architecture guard (docs/ARCHITECTURE-AUDIT.md): the
        # PXA986 is 32-bit ARMv7 only, so nothing this project
        # adds may carry an ELF64 or a non-armeabi-v7a native
        # library. Multi-arch APKs go through
        # scripts/strip-apk-abis.py first.
        if rel.endswith(".so"):
            with open(src, "rb") as fh:
                head = fh.read(20)
            assert head[:4] == b"\x7fELF" and head[4] == 1, \
                f"{rel}: not a 32-bit ELF"
            assert struct.unpack("<H", head[18:20])[0] == 40, \
                f"{rel}: not an ARM ELF"
        if rel.endswith((".apk", ".jar")):
            with zipfile.ZipFile(src) as zf:
                for name in zf.namelist():
                    if name.startswith("lib/") and \
                            name.endswith(".so"):
                        abi = name.split("/")[1]
                        assert abi == "armeabi-v7a", (
                            f"{rel}: {name} is not armeabi-v7a; "
                            "strip it with "
                            "scripts/strip-apk-abis.py")

    def put(src, rel):
        assert_armv7_only(src, rel)
        dst = os.path.join(rootfs, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        os.chmod(dst, 0o644)
        report["integrated"][rel] = {
            "size": os.path.getsize(dst),
            "sha256": sha256_file(dst)}

    def put_bytes(data, rel):
        dst = os.path.join(rootfs, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as fh:
            fh.write(data)
        os.chmod(dst, 0o644)
        report["integrated"][rel] = {
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}

    def remove(rel):
        dst = os.path.join(rootfs, rel)
        if os.path.isdir(dst) and not os.path.islink(dst):
            shutil.rmtree(dst)
        elif os.path.lexists(dst):
            os.unlink(dst)
        report["removed"].append(rel)

    # --- Samsung apps replacing base apps at their exact paths ---
    put(os.path.join(args.systemui_dir, "SystemUI.apk"),
        "system/system_ext/priv-app/SystemUI/SystemUI.apk")
    remove("system/system_ext/priv-app/SystemUI/oat")
    put(os.path.join(args.systemui_dir,
                     "privapp-permissions-com.android.systemui.xml"),
        "system/system_ext/etc/permissions/"
        "privapp-permissions-com.android.systemui.xml")
    put(os.path.join(args.settings_dir, "Settings.apk"),
        "system/system_ext/priv-app/Settings/Settings.apk")
    remove("system/system_ext/priv-app/Settings/oat")
    put(os.path.join(args.settings_dir,
                     "privapp-permissions-com.android.settings.xml"),
        "system/system_ext/etc/permissions/"
        "privapp-permissions-com.android.settings.xml")
    # SetupWizard: Samsung replaces LineageOS, one HOME wizard.
    remove("system/system_ext/priv-app/LineageSetupWizard")
    remove("system/system_ext/etc/permissions/LineageSetupWizard.xml")
    put(os.path.join(args.setupwizard_dir, "SecSetupWizard.apk"),
        "system/system_ext/priv-app/SecSetupWizard/SecSetupWizard.apk")
    put(os.path.join(
        args.setupwizard_dir,
        "privapp-permissions-com.sec.android.app.SecSetupWizard.xml"),
        "system/system_ext/etc/permissions/"
        "privapp-permissions-com.sec.android.app.SecSetupWizard.xml")

    # --- framework subset/shim jars as shared libraries ---
    libraries = {
        "t110.samsung.framework": "t110-samsung-framework-subset.jar",
        "t110.samsung.sprengine": "sprengine.jar",
        "t110.samsung.semextendedformat": "semextendedformat.jar",
        "t110.samsung.shims": "t110-samsung-shims-dex.jar",
    }
    decl = ['<?xml version="1.0" encoding="utf-8"?>', "<permissions>"]
    for lib_name, jar in libraries.items():
        # merged subset (SystemUI+Settings+SetupWizard) lives in
        # the setupwizard prepared dir, the last one prepared.
        src_dir = args.setupwizard_dir
        if not os.path.exists(os.path.join(src_dir, jar)):
            src_dir = args.settings_dir
        put(os.path.join(src_dir, jar), f"system/framework/{jar}")
        decl.append(f'    <library name="{lib_name}" '
                    f'file="/system/framework/{jar}"/>')
    decl.append("</permissions>")
    put_bytes(("\n".join(decl) + "\n").encode(),
              "system/etc/permissions/t110-samsung-libraries.xml")

    # --- launcher, Magisk manager, T110 Settings, libraries ---
    put(args.launcher, "system/priv-app/OneUIHome/OneUIHome.apk")
    # Priv-app: system apps cannot be uninstalled in normal use,
    # which is the mandatory-root policy made structural.
    put(args.magisk_manager,
        "system/priv-app/MagiskManager/MagiskManager.apk")
    put(args.t110_settings,
        "system/priv-app/T110Settings/T110Settings.apk")
    put_bytes(
        b'<?xml version="1.0" encoding="utf-8"?>\n<permissions>\n'
        b'    <privapp-permissions package="org.t110.settings">\n'
        b'        <permission '
        b'name="android.permission.WRITE_SECURE_SETTINGS"/>\n'
        b'    </privapp-permissions>\n</permissions>\n',
        "system/etc/permissions/"
        "privapp-permissions-org.t110.settings.xml")
    for name in ("libsecnativefeature.so",
                 "libexifa.camera.samsung.so",
                 "libsecaudiocoreutils.so"):
        put(os.path.join(args.donor_lib_dir, name),
            f"system/lib/{name}")

    # --- boot animation: Samsung portrait over LineageOS ---
    put(args.bootanimation, "system/product/media/bootanimation.zip")

    # --- verbose boot log capture (docs/BOOTLOG.md) ---
    # init service + script shipped in the image itself, so a
    # factory reset cannot remove it and no module is involved.
    script_dir = os.path.dirname(os.path.abspath(__file__))
    put(os.path.join(script_dir, "t110-bootlog.sh"),
        "system/bin/t110-bootlog.sh")
    os.chmod(os.path.join(rootfs, "system/bin/t110-bootlog.sh"),
             0o755)
    put(os.path.join(script_dir, "t110-bootlog.rc"),
        "system/etc/init/t110-bootlog.rc")
    report["bootlog"] = "/sdcard/t110-boot-logcat.txt"

    # --- adblock hosts, disabled by default ---
    if args.adblock_hosts:
        put(args.adblock_hosts, "system/etc/hosts.off")

    # --- wallpapers ---
    if args.wallpapers_dir and os.path.isdir(args.wallpapers_dir):
        names = sorted(n for n in os.listdir(args.wallpapers_dir)
                       if n.lower().endswith((".jpg", ".jpeg", ".png")))
        for name in names:
            put(os.path.join(args.wallpapers_dir, name),
                f"system/media/wallpaper/{name}")
        if names:
            put(os.path.join(args.wallpapers_dir, names[0]),
                "system/media/wallpaper/default_wallpaper.jpg")
        report["wallpapers"] = names

    # --- One UI identity properties ---
    prop_path = os.path.join(rootfs, "system/build.prop")
    props = open(prop_path).read()
    for line in ("ro.build.version.oneui=90000",
                 "ro.build.version.oneui_beta=0",
                 "ro.config.wallpaper=/system/media/wallpaper/default_wallpaper.jpg"):
        if line.split("=")[0] not in props:
            props += line + "\n"
    with open(prop_path, "w") as fh:
        fh.write(props)
    report["build_prop_oneui"] = True

    # --- restore uid/gid/mode lost during extraction ---
    lost = []
    for dirpath, dirnames, filenames in os.walk(rootfs):
        for name in dirnames + filenames:
            path = os.path.join(dirpath, name)
            st = os.lstat(path)
            if st.st_gid == 65534 or st.st_uid == 65534:
                lost.append(os.path.relpath(path, rootfs))
    restored = {}
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        for rel, meta in pool.map(
                lambda r: query_metadata(args.base_system_img, r),
                lost):
            if meta:
                restored[rel] = meta
    report["metadata_restored"] = len(restored)
    report["metadata_unresolved"] = len(lost) - len(restored)

    # --- merged SELinux file contexts from the image itself ---
    contexts = []
    for rel in ("system/etc/selinux/plat_file_contexts",
                "system/product/etc/selinux/product_file_contexts",
                "system/system_ext/etc/selinux/"
                "system_ext_file_contexts",
                "system/vendor/etc/selinux/vendor_file_contexts",
                "system/vendor/odm/etc/selinux/odm_file_contexts"):
        path = os.path.join(rootfs, rel)
        if os.path.exists(path):
            contexts.append(open(path).read())
    contexts_path = os.path.join(args.work_dir, "file_contexts")
    with open(contexts_path, "w") as fh:
        fh.write("\n".join(contexts))

    # --- tar stream with real metadata, then mkfs.erofs ---
    tar_path = os.path.join(args.work_dir, "rootfs.tar")
    with tarfile.open(tar_path, "w", format=tarfile.PAX_FORMAT) as tar:
        for dirpath, dirnames, filenames in os.walk(rootfs):
            dirnames.sort()
            for name in sorted(dirnames + filenames):
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, rootfs)
                st = os.lstat(path)
                info = tarfile.TarInfo(rel)
                info.mtime = 1230768000
                info.uid, info.gid, info.mode = \
                    st.st_uid, st.st_gid, st.st_mode & 0o7777
                if rel in restored:
                    info.uid, info.gid, info.mode = restored[rel]
                if info.uid == 65534:
                    info.uid = 0
                if info.gid == 65534:
                    info.gid = 0
                if os.path.islink(path):
                    info.type = tarfile.SYMTYPE
                    info.linkname = os.readlink(path)
                    tar.addfile(info)
                elif os.path.isdir(path):
                    info.type = tarfile.DIRTYPE
                    tar.addfile(info)
                elif os.path.isfile(path):
                    info.size = st.st_size
                    if rel in CAPS:
                        cap = struct.pack("<IIIII", 0x02000001, 1,
                                          CAPS[rel], 0, 0)
                        info.pax_headers = {
                            "SCHILY.xattr.security.capability":
                            cap.decode("latin-1")}
                    with open(path, "rb") as fh:
                        tar.addfile(info, fh)
                # device nodes/fifos: none expected in system-as-root
    img_path = os.path.join(args.out_dir, "system-t110-oneui9.img")
    subprocess.run(["mkfs.erofs", "-zlz4", "-T1230768000",
                    f"--file-contexts={contexts_path}",
                    "--tar=f", img_path, tar_path],
                   check=True, capture_output=True)
    size = os.path.getsize(img_path)
    assert size <= SYSTEM_PARTITION, \
        f"system image {size} exceeds partition {SYSTEM_PARTITION}"
    subprocess.run(["fsck.erofs", img_path],
                   check=True, capture_output=True)
    report["system_img"] = {"size": size,
                            "sha256": sha256_file(img_path),
                            "partition_size": SYSTEM_PARTITION,
                            "headroom": SYSTEM_PARTITION - size}

    # --- block OTA payload: all blocks new, brotli ---
    import brotli
    blocks = (size + BLOCK - 1) // BLOCK
    dat_path = os.path.join(args.out_dir, "system.new.dat.br")
    compressor = brotli.Compressor(quality=6)
    with open(img_path, "rb") as src, open(dat_path, "wb") as dst:
        while True:
            chunk = src.read(1 << 20)
            if not chunk:
                break
            dst.write(compressor.process(chunk))
        pad = blocks * BLOCK - size
        if pad:
            dst.write(compressor.process(b"\0" * pad))
        dst.write(compressor.finish())
    transfer = ["4", str(blocks), "0", "0"]
    step = 1024
    for start in range(0, blocks, step):
        transfer.append(f"new 2,{start},{min(start + step, blocks)}")
    transfer_path = os.path.join(args.out_dir, "system.transfer.list")
    with open(transfer_path, "w") as fh:
        fh.write("\n".join(transfer) + "\n")
    report["dat_br"] = {"size": os.path.getsize(dat_path),
                        "sha256": sha256_file(dat_path),
                        "blocks": blocks}
    with open(os.path.join(args.out_dir, "rebuild-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
