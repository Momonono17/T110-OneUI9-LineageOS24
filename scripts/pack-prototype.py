#!/usr/bin/env python3
"""Pack a local, untested prototype ZIP from the LineageOS 24 base.

What this does, honestly:
- Repacks boot.img with the compiled kernel from --kernel (plus the
  --dtb appended to the zImage, exactly as in the base boot image)
  and the base Magisk ramdisk kept byte-identical; touching that
  ramdisk would break root. Without --kernel it keeps the base
  kernel too. Header addresses, page size, name and cmdline are
  copied from the base boot image.
- Repacks the base recovery.img with our OTA certificate as the only
  entry in system/etc/security/otacerts.zip, so this recovery accepts
  ZIPs signed with our key and rejects the base test-key ZIPs.
  This is a re-keyed LineageOS Recovery, not a from-source recovery.
- Builds a Magisk module payload (One UI Home, batch-1 Samsung
  libraries, Magisk manager, One UI properties, and with
  --systemui-dir the prepared Samsung SystemUI from
  scripts/prepare-systemui.py: re-signed APK overlaying the base
  SystemUI in system_ext/priv-app, its framework subset and shim
  jars declared as shared libraries, priv-app permission
  allowlist; with --settings-dir the prepared Samsung Settings
  from scripts/prepare-settings.py likewise overlays the base
  Settings at system_ext/priv-app/Settings/Settings.apk, and its
  merged framework subset jar replaces the SystemUI-only one;
  with --t110-settings our own T110 Settings APK from
  scripts/build-t110-settings.sh in priv-app with its allowlist,
  and with --adblock-hosts an AdAway hosts list shipped disabled
  as system/etc/hosts.off, toggled from T110 Settings by renaming
  it inside the module and rebooting).
  /system is EROFS
  read-only, so files cannot be copied into it from recovery; the
  module magic-mounts them over /system at boot instead. Root is
  mandatory in this ROM, so this mechanism is always available.
- Assembles the ROM ZIP from the base inner ZIP, flashes boot and
  the re-keyed recovery, installs the module into /data/adb/modules,
  replaces META-INF/com/android/otacert with our certificate, and
  whole-file signs the ZIP (SignApk format) twice, in one pass:
  t110-oneui9-prototype.zip with our key (for our recovery) and
  t110-oneui9-prototype-losrecovery.zip with the public AOSP testkey
  (for the base LineageOS Recovery, which trusts testkey). The two
  files are byte-identical outside the whole-file signature. The
  testkey is public, so that variant proves nothing about who built
  it; it exists only so testers can pick either recovery.

Private keys and produced ZIPs stay outside this repository.
Nothing here is tested on hardware. Do not flash without a backup
and a tester device.
"""
import argparse
import base64
import hashlib
import io
import json
import lzma
import os
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile

PAGE = 2048
RECOVERY_PARTITION = 12 * 1024 * 1024
BATCH1 = {
    "libsecnativefeature.so":
        "df71424e05f76df55675ec2b9547c14f19d78ceff42f2375b572a8bae84b7d52",
    "libexifa.camera.samsung.so":
        "fb694c872c1a0cca949be658f4255d6f8ef5b78291f235b4d15af7c61360534c",
    "libsecaudiocoreutils.so":
        "4e6e4f21806f538debce62021637d4760c6551fdaf624ce432fefb1fed01b31a",
}
LAUNCHER_SHA256 = \
    "a217f0d915002d558a40f858a1841a4feac0e3716b41419be5df04fc3302b6b3"
MAGISK_SHA256 = \
    "89cefac0a318afa39fb3880c45c87b036c05bc1ebf02a7a715b7f8d7c26ac6e7"
# Public AOSP testkey, fetched from the official source tree at pack
# time and pinned by certificate fingerprint. The base LineageOS
# Recovery carries this exact certificate in otacerts.zip, which is
# why the losrecovery variant is accepted by it. Public key material:
# anyone can sign with it, so it gives no authenticity guarantee.
TESTKEY_CERT_SHA256 = \
    "a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc"
TESTKEY_BASE_URL = ("https://android.googlesource.com/platform/build/"
                    "+/refs/heads/main/target/product/security/")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def align(x):
    return (x + PAGE - 1) // PAGE * PAGE


def parse_boot(data):
    assert data[:8] == b"ANDROID!", "not an Android boot image"
    ks, ka, rs, ra, ss, sa, tags, page, osv, hv = struct.unpack(
        "<10I", data[8:48])
    assert page == PAGE and hv == 0, (page, hv)
    koff = page
    roff = koff + align(ks)
    kernel = data[koff:koff + ks]
    ramdisk = data[roff:roff + rs]
    name = data[48:64].split(b"\0")[0]
    cmdline = data[64:576].split(b"\0")[0]
    return kernel, ramdisk, cmdline, (ka, ra, sa, tags), name


def pack_boot(kernel, ramdisk, cmdline, addrs, name=b"t110-oneui9"):
    ka, ra, sa, tags = addrs
    hdr = bytearray(PAGE)
    hdr[:8] = b"ANDROID!"
    struct.pack_into("<10I", hdr, 8, len(kernel), ka, len(ramdisk), ra,
                     0, sa, tags, PAGE, 0, 0)
    hdr[48:48 + len(name)] = name
    hdr[64:64 + len(cmdline)] = cmdline
    # id field: SHA-1 of kernel+ramdisk+second with sizes, mkbootimg style
    h = hashlib.sha1()
    for part in (kernel, ramdisk, b""):
        h.update(part)
        h.update(struct.pack("<I", len(part)))
    hdr[576:596] = h.digest()
    out = bytes(hdr)
    out += kernel + b"\0" * (align(len(kernel)) - len(kernel))
    out += ramdisk + b"\0" * (align(len(ramdisk)) - len(ramdisk))
    return out


def cpio_entries(raw):
    entries, off = [], 0
    while off + 110 <= len(raw):
        hdr = raw[off:off + 110]
        assert hdr[:6] == b"070701", hdr[:6]
        f = [int(hdr[6 + i * 8:14 + i * 8], 16) for i in range(13)]
        ns, fs = f[11], f[6]
        name = raw[off + 110:off + 110 + ns - 1].decode()
        doff = (off + 110 + ns + 3) & ~3
        entries.append([name, f, raw[doff:doff + fs]])
        off = (doff + fs + 3) & ~3
        if name == "TRAILER!!!":
            break
    return entries


def cpio_build(entries):
    out = bytearray()
    for name, f, data in entries:
        nb = name.encode() + b"\0"
        f = list(f)
        f[6] = len(data)
        f[11] = len(nb)
        hdr = b"070701" + b"".join(b"%08x" % v for v in f)
        out += hdr + nb
        out += b"\0" * ((4 - len(out) % 4) % 4)
        out += data
        out += b"\0" * ((4 - len(out) % 4) % 4)
    out += b"\0" * ((512 - len(out) % 512) % 512)
    return bytes(out)


def ensure_key(keydir):
    os.makedirs(keydir, exist_ok=True)
    key = os.path.join(keydir, "releasekey.pem")
    cert = os.path.join(keydir, "releasekey.x509.pem")
    if not (os.path.exists(key) and os.path.exists(cert)):
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048",
             "-keyout", key, "-out", cert, "-days", "10950", "-nodes",
             "-subj", "/C=FR/O=T110 OneUI9/CN=T110 OneUI9 releasekey",
             "-addext", "basicConstraints=critical,CA:false"],
            check=True, capture_output=True)
        os.chmod(key, 0o600)
    der = subprocess.run(["openssl", "x509", "-in", cert, "-outform", "DER"],
                         check=True, capture_output=True).stdout
    return key, cert, der


def fetch_testkey(keydir):
    """Return (key_pem, cert_pem, cert_der) for the public AOSP testkey.

    Cached under keydir/testkey; downloaded from the official AOSP
    source tree when missing. The certificate is pinned by SHA-256
    fingerprint, so a substituted download fails the pack.
    """
    tdir = os.path.join(keydir, "testkey")
    os.makedirs(tdir, exist_ok=True)
    pk8 = os.path.join(tdir, "testkey.pk8")
    cert = os.path.join(tdir, "testkey.x509.pem")
    key = os.path.join(tdir, "testkey.pem")
    for path, name in ((pk8, "testkey.pk8"), (cert, "testkey.x509.pem")):
        if not os.path.exists(path):
            url = TESTKEY_BASE_URL + name + "?format=TEXT"
            with urllib.request.urlopen(url, timeout=60) as resp:
                raw = base64.b64decode(resp.read())
            with open(path, "wb") as fh:
                fh.write(raw)
    if not os.path.exists(key):
        subprocess.run(["openssl", "pkcs8", "-inform", "DER", "-nocrypt",
                        "-in", pk8, "-out", key],
                       check=True, capture_output=True)
        os.chmod(key, 0o600)
    der = subprocess.run(["openssl", "x509", "-in", cert, "-outform", "DER"],
                         check=True, capture_output=True).stdout
    assert sha256(der) == TESTKEY_CERT_SHA256, \
        "AOSP testkey certificate fingerprint mismatch"
    return key, cert, der


def file_sha256(path):
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return size, h.hexdigest()


def signed_region_sha256(path):
    """Hash of everything except the whole-file signature comment."""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        total = fh.tell()
        fh.seek(total - 22)
        eocd_tail = fh.read(22)
        # EOCD may be followed only by the signature comment; scan back
        # from the end for the EOCD signature within comment bounds.
        comment_len = None
        for back in range(22, min(total, 22 + 65557)):
            fh.seek(total - back)
            head = fh.read(4)
            if head == b"PK\x05\x06":
                fh.seek(total - back + 20)
                comment_len = struct.unpack("<H", fh.read(2))[0]
                if back == 22 + comment_len:
                    eocd = total - back
                    break
        else:
            raise AssertionError("EOCD not found")
        fh.seek(0)
        h = hashlib.sha256()
        remaining = eocd + 20
        while remaining > 0:
            chunk = fh.read(min(1 << 20, remaining))
            if not chunk:
                break
            h.update(chunk)
            remaining -= len(chunk)
    return h.hexdigest()


def whole_file_sign(zip_path, key, cert):
    data = open(zip_path, "rb").read()
    assert data[-22:-18] == b"PK\x05\x06" or b"PK\x05\x06" in data[-22:], \
        "no EOCD at end (comment must be empty before signing)"
    eocd = len(data) - 22
    assert data[eocd:eocd + 4] == b"PK\x05\x06"
    signed = data[:eocd + 20]
    sig = subprocess.run(
        ["openssl", "smime", "-sign", "-binary", "-noattr", "-md", "sha256",
         "-signer", cert, "-inkey", key, "-outform", "DER"],
        input=signed, check=True, capture_output=True).stdout
    comment = b"signed by SignApk\0" + sig
    footer = struct.pack("<HH", len(sig) + 6, 0xFFFF)[:2] + b"\xff\xff" + \
        struct.pack("<H", len(comment) + 6)
    comment += footer
    out = data[:eocd + 20] + struct.pack("<H", len(comment)) + comment
    open(zip_path, "wb").write(out)
    # verify our own signature the way recovery would parse it
    chk = subprocess.run(
        ["openssl", "smime", "-verify", "-binary", "-inform", "DER",
         "-CAfile", cert, "-out", os.devnull],
        input=sig, capture_output=True)
    # detached verify needs the content; do it explicitly
    with open(zip_path + ".signed-region", "wb") as fh:
        fh.write(signed)
    with open(zip_path + ".p7s", "wb") as fh:
        fh.write(sig)
    chk = subprocess.run(
        ["openssl", "smime", "-verify", "-binary", "-inform", "DER",
         "-content", zip_path + ".signed-region", "-CAfile", cert,
         "-in", zip_path + ".p7s", "-out", os.devnull],
        capture_output=True)
    os.unlink(zip_path + ".signed-region")
    os.unlink(zip_path + ".p7s")
    assert chk.returncode == 0, chk.stderr.decode()
    return len(sig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-zip", required=True, help="inner-rom.zip")
    ap.add_argument("--launcher", required=True)
    ap.add_argument("--magisk-apk", required=True)
    ap.add_argument("--donor-lib-dir", required=True,
                    help="directory holding batch-1 libraries")
    ap.add_argument("--kernel",
                    help="compiled zImage to pack into boot.img; "
                         "the base Magisk ramdisk is kept as-is")
    ap.add_argument("--dtb",
                    help="device tree blob appended to --kernel, "
                         "as in the base boot image")
    ap.add_argument("--systemui-dir",
                    help="prepared Samsung SystemUI directory from "
                         "scripts/prepare-systemui.py")
    ap.add_argument("--settings-dir",
                    help="prepared Samsung Settings directory from "
                         "scripts/prepare-settings.py")
    ap.add_argument("--t110-settings",
                    help="T110Settings.apk from "
                         "scripts/build-t110-settings.sh")
    ap.add_argument("--adblock-hosts",
                    help="AdAway hosts list, shipped disabled as "
                         "hosts.off and toggled from T110 Settings")
    ap.add_argument("--bootanimation",
                    help="Samsung-style portrait bootanimation.zip "
                         "from scripts/make-bootanimation.py")
    ap.add_argument("--key-dir", required=True,
                    help="outside the repository; private key lives here")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    report = {}

    launcher = open(args.launcher, "rb").read()
    assert sha256(launcher) == LAUNCHER_SHA256, "launcher pin mismatch"
    magisk_apk = open(args.magisk_apk, "rb").read()
    assert sha256(magisk_apk) == MAGISK_SHA256, "Magisk pin mismatch"
    libs = {}
    for name, pin in BATCH1.items():
        data = open(os.path.join(args.donor_lib_dir, name), "rb").read()
        assert sha256(data) == pin, f"{name} pin mismatch"
        libs[name] = data

    key, cert, cert_der = ensure_key(args.key_dir)
    report["cert_sha256"] = sha256(cert_der)

    base = zipfile.ZipFile(args.base_zip)

    # --- boot: compiled kernel, Magisk ramdisk byte-identical ---
    boot = base.read("boot.img")
    base_kernel, ramdisk, cmdline, addrs, boot_name = parse_boot(boot)
    entries = cpio_entries(lzma.decompress(ramdisk))
    names = [e[0] for e in entries]
    assert ".backup/.magisk" in names and \
        "overlay.d/sbin/magisk.xz" in names, "base boot is not Magisk-patched"
    kernel = base_kernel
    kernel_report = {"source": "base boot image",
                     "size": len(base_kernel),
                     "sha256": sha256(base_kernel)}
    if args.kernel:
        zimage = open(args.kernel, "rb").read()
        # zImage header: magic at 0x24, start/end at 0x28. In the
        # base boot image the kernel field is zImage + appended DTB
        # (end < field size, DTB magic at the end offset); the
        # compiled zImage has end == size, so no DTB is attached
        # yet and --dtb must be appended to match that structure.
        assert zimage[0x24:0x28] == bytes.fromhex("18286f01"), \
            "not an ARM zImage"
        zstart, zend = struct.unpack("<II", zimage[0x28:0x30])
        assert zstart == 0 and zend == len(zimage), \
            "zImage already carries appended data; refusing to guess"
        assert args.dtb, "--kernel needs --dtb (appended, as in base)"
        dtb = open(args.dtb, "rb").read()
        assert dtb[:4] == bytes.fromhex("d00dfeed"), "not a DTB"
        dtb_size = struct.unpack(">I", dtb[4:8])[0]
        assert dtb_size == len(dtb), (dtb_size, len(dtb))
        kernel = zimage + dtb
        kernel_report = {
            "source": "compiled zImage with appended DTB",
            "zimage_size": len(zimage), "zimage_sha256": sha256(zimage),
            "dtb_size": len(dtb), "dtb_sha256": sha256(dtb),
            "size": len(kernel), "sha256": sha256(kernel)}
    new_boot = pack_boot(kernel, ramdisk, cmdline, addrs, name=boot_name)
    k2, r2, cmd2, addrs2, name2 = parse_boot(new_boot)
    assert k2 == kernel and r2 == ramdisk
    assert cmd2 == cmdline and addrs2 == addrs and name2 == boot_name
    report["kernel"] = "compiled" if args.kernel else "base"
    report["boot"] = {"size": len(new_boot), "sha256": sha256(new_boot),
                      "magisk_ramdisk_preserved": True,
                      "ramdisk_size": len(ramdisk),
                      "ramdisk_sha256": sha256(ramdisk),
                      "kernel": kernel_report,
                      "header": {"name": boot_name.decode(),
                                 "cmdline": cmdline.decode(),
                                 "kernel_addr": hex(addrs[0]),
                                 "ramdisk_addr": hex(addrs[1]),
                                 "second_addr": hex(addrs[2]),
                                 "tags_addr": hex(addrs[3]),
                                 "page_size": PAGE}}
    open(os.path.join(args.out_dir, "boot-t110-oneui9.img"), "wb").write(new_boot)

    # --- recovery: same key, only our cert in otacerts ---
    rec = base.read("recovery.img")
    rkernel, rramdisk, rcmd, raddrs, rname = parse_boot(rec)
    rentries = cpio_entries(lzma.decompress(rramdisk))
    ota = io.BytesIO()
    with zipfile.ZipFile(ota, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("releasekey.x509.pem", open(cert, "rb").read())
    replaced = False
    for e in rentries:
        if e[0] == "system/etc/security/otacerts.zip":
            e[2] = ota.getvalue()
            replaced = True
    assert replaced
    # ARM-Thumb BCJ + LZMA2 preset 9: measured smaller than the base
    # ramdisk; plain preset 6 overflows the 12 MiB recovery partition.
    new_rramdisk = lzma.compress(
        cpio_build(rentries), format=lzma.FORMAT_XZ,
        check=lzma.CHECK_CRC32,
        filters=[{"id": lzma.FILTER_ARMTHUMB},
                 {"id": lzma.FILTER_LZMA2, "preset": 9}])
    # Preserve the base header name ("goyawifi"); do not let the
    # pack_boot default rename the recovery image.
    new_rec = pack_boot(rkernel, new_rramdisk, rcmd, raddrs,
                        name=rname)
    assert len(new_rec) <= RECOVERY_PARTITION, len(new_rec)
    report["recovery"] = {"size": len(new_rec), "sha256": sha256(new_rec),
                          "header_name": rname.decode(),
                          "otacerts": ["releasekey.x509.pem"]}
    open(os.path.join(args.out_dir, "recovery-t110-oneui9.img"),
         "wb").write(new_rec)

    # --- Magisk module payload ---
    module = io.BytesIO()
    with zipfile.ZipFile(module, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("module.prop",
                   "id=t110_oneui9\nname=T110 One UI 9 layer\n"
                   "version=0.1-prototype\nversionCode=1\n"
                   "author=T110-OneUI9-LineageOS24\n"
                   "description=One UI Home, batch-1 Samsung libraries, "
                   "One UI properties. Untested prototype.\n")
        z.writestr("system.prop",
                   "ro.build.version.oneui=90000\n"
                   "ro.build.version.oneui_beta=0\n"
                   "ro.product.model=SM-T110\n")
        z.writestr("customize.sh",
                   "#!/system/bin/sh\n"
                   "ui_print \"- T110 One UI 9 layer (prototype)\"\n"
                   "set_perm_recursive $MODPATH/system 0 0 0755 0644\n")
        if args.bootanimation:
            bootanim = open(args.bootanimation, "rb").read()
            with zipfile.ZipFile(io.BytesIO(bootanim)) as bz:
                desc = bz.read("desc.txt").decode().splitlines()[0]
            assert desc == "600 1024 30", f"bootanimation desc: {desc}"
            z.writestr("system/media/bootanimation.zip", bootanim)
            report["bootanimation"] = {
                "size": len(bootanim), "sha256": sha256(bootanim),
                "desc": desc, "orientation": "portrait"}
        if args.systemui_dir or args.settings_dir:
            # Samsung SystemUI and Settings overlay the base ones at
            # their exact locations (system_ext/priv-app/SystemUI
            # and system_ext/priv-app/Settings), so there is one
            # package each, not two. Their jars are declared as
            # shared libraries and referenced from the patched
            # manifests with <uses-library>; the boot classpath is
            # read before magic-mount runs, so shared libraries are
            # the mechanism that reaches them. When Settings is
            # present its merged framework subset jar (SystemUI +
            # Settings closure) replaces the SystemUI-only one.
            libraries = {
                "t110.samsung.framework":
                    "t110-samsung-framework-subset.jar",
                "t110.samsung.sprengine": "sprengine.jar",
                "t110.samsung.semextendedformat":
                    "semextendedformat.jar",
                "t110.samsung.shims": "t110-samsung-shims-dex.jar",
            }
            lib_dir = args.systemui_dir or args.settings_dir
            decl = ['<?xml version="1.0" encoding="utf-8"?>',
                    "<permissions>"]
            libraries_report = {}
            for lib_name, jar in libraries.items():
                source_dir = lib_dir
                if jar == "t110-samsung-framework-subset.jar" \
                        and args.settings_dir:
                    source_dir = args.settings_dir
                data = open(os.path.join(source_dir, jar), "rb").read()
                z.writestr(f"system/framework/{jar}", data)
                decl.append(f'    <library name="{lib_name}" '
                            f'file="/system/framework/{jar}"/>')
                libraries_report[jar] = {"size": len(data),
                                         "sha256": sha256(data)}
            decl.append("</permissions>")
            z.writestr("system/etc/permissions/"
                       "t110-samsung-libraries.xml",
                       "\n".join(decl) + "\n")
            report["samsung_libraries"] = libraries_report
            if args.systemui_dir:
                sd = args.systemui_dir
                systemui_report = {}
                apk = open(os.path.join(sd, "SystemUI.apk"), "rb").read()
                z.writestr("system/system_ext/priv-app/SystemUI/"
                           "SystemUI.apk", apk)
                systemui_report["apk"] = {"size": len(apk),
                                          "sha256": sha256(apk)}
                allowlist = open(os.path.join(
                    sd, "privapp-permissions-com.android.systemui.xml"),
                    "rb").read()
                z.writestr("system/system_ext/etc/permissions/"
                           "privapp-permissions-com.android.systemui.xml",
                           allowlist)
                report["systemui"] = systemui_report
            if args.settings_dir:
                sd = args.settings_dir
                settings_report = {}
                apk = open(os.path.join(sd, "Settings.apk"), "rb").read()
                z.writestr("system/system_ext/priv-app/Settings/"
                           "Settings.apk", apk)
                settings_report["apk"] = {"size": len(apk),
                                          "sha256": sha256(apk)}
                allowlist = open(os.path.join(
                    sd, "privapp-permissions-com.android.settings.xml"),
                    "rb").read()
                z.writestr("system/system_ext/etc/permissions/"
                           "privapp-permissions-com.android.settings.xml",
                           allowlist)
                report["settings"] = settings_report
        if args.t110_settings:
            apk = open(args.t110_settings, "rb").read()
            z.writestr("system/priv-app/T110Settings/T110Settings.apk",
                       apk)
            z.writestr(
                "system/etc/permissions/"
                "privapp-permissions-org.t110.settings.xml",
                '<?xml version="1.0" encoding="utf-8"?>\n'
                "<permissions>\n"
                '    <privapp-permissions package="org.t110.settings">\n'
                '        <permission '
                'name="android.permission.WRITE_SECURE_SETTINGS"/>\n'
                "    </privapp-permissions>\n"
                "</permissions>\n")
            report["t110_settings"] = {"size": len(apk),
                                       "sha256": sha256(apk)}
        if args.adblock_hosts:
            hosts = open(args.adblock_hosts, "rb").read()
            assert b"127.0.0.1" in hosts, "not a hosts list"
            # Disabled by default: magic-mount only picks up
            # system/etc/hosts, T110 Settings renames this file
            # inside the module (root) and asks for a reboot.
            z.writestr("system/etc/hosts.off", hosts)
            report["adblock_hosts"] = {"size": len(hosts),
                                       "sha256": sha256(hosts),
                                       "default": "off"}
        z.writestr("system/priv-app/OneUIHome/OneUIHome.apk", launcher)
        z.writestr("system/app/MagiskManager/Magisk.apk", magisk_apk)
        for name, data in libs.items():
            z.writestr(f"system/lib/{name}", data)
    module_bytes = module.getvalue()
    open(os.path.join(args.out_dir, "t110-oneui9-module.zip"),
         "wb").write(module_bytes)
    report["module"] = {"size": len(module_bytes),
                        "sha256": sha256(module_bytes)}

    install_sh = """#!/sbin/sh
# Install the One UI 9 Magisk module into /data and flash our recovery.
set -x
mkdir -p /data/adb/modules/t110_oneui9
cd /data/adb/modules/t110_oneui9 || exit 1
unzip -o /tmp/t110-oneui9-module.zip || exit 1
chmod -R 0755 /data/adb/modules/t110_oneui9
touch /data/adb/modules/t110_oneui9/update
sync
exit 0
"""

    # --- ROM ZIP ---
    updater = base.read(
        "META-INF/com/google/android/updater-script").decode()
    updater = updater.replace(
        'ui_print("Target: samsung/lineage_goyawifi/goyawifi:17/'
        'CP2A.260605.016/t110w24r1:userdebug/test-keys");',
        'ui_print("Target: T110 One UI 9 prototype (untested)");')
    updater += """
ui_print("Installing One UI 9 layer (Magisk module)...");
package_extract_file("t110-oneui9-module.zip", "/tmp/t110-oneui9-module.zip");
package_extract_file("install-t110.sh", "/tmp/install-t110.sh");
mount("f2fs", "EMMC", "/dev/block/by-name/USER", "/data");
run_program("/sbin/sh", "/tmp/install-t110.sh") == 0 ||
  ui_print("WARNING: One UI 9 layer install failed");
unmount("/data");
ui_print("Flashing matching recovery (same signing key)...");
package_extract_file("recovery.img", "/dev/block/by-name/RECOVERY");
set_progress(1.000000);
"""
    rom_path = os.path.join(args.out_dir, "t110-oneui9-prototype.zip")
    skip = {"boot.img", "recovery.img",
            "META-INF/com/google/android/updater-script",
            "META-INF/com/android/otacert"}
    with zipfile.ZipFile(rom_path, "w", zipfile.ZIP_STORED) as out:
        for item in base.infolist():
            if item.filename in skip:
                continue
            with base.open(item.filename) as src, \
                    out.open(item.filename, "w") as dst:
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    dst.write(chunk)
        out.writestr("boot.img", new_boot)
        out.writestr("recovery.img", new_rec)
        out.writestr("t110-oneui9-module.zip", module_bytes)
        out.writestr("install-t110.sh", install_sh)
        out.writestr("META-INF/com/google/android/updater-script", updater)
        out.writestr("META-INF/com/android/otacert", cert_der)
    # Two signed variants of the identical unsigned ZIP, one per
    # recovery choice. Copy before signing so the signed region of
    # both files is byte-identical; only the signature differs.
    los_path = os.path.join(args.out_dir,
                            "t110-oneui9-prototype-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = whole_file_sign(rom_path, key, cert)
    size, digest = file_sha256(rom_path)
    report["rom_zip"] = {"size": size, "sha256": digest,
                         "pkcs7_signature_bytes": sig_len,
                         "whole_file_signed": True,
                         "signing_cert_sha256": sha256(cert_der),
                         "for_recovery": "matching re-keyed recovery"}
    tkey, tcert, tcert_der = fetch_testkey(args.key_dir)
    report["testkey_cert_sha256"] = sha256(tcert_der)
    tsig_len = whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = file_sha256(los_path)
    report["rom_zip_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "signing_cert_sha256": sha256(tcert_der),
        "for_recovery": "base LineageOS Recovery (public AOSP testkey, "
                        "no authenticity guarantee)"}
    region = signed_region_sha256(rom_path)
    assert region == signed_region_sha256(los_path), \
        "signed regions differ between variants"
    report["signed_region_sha256"] = region
    print(json.dumps(report, indent=2))
    with open(os.path.join(args.out_dir, "prototype-report.json"), "w") as fh:
        json.dump(report, fh, indent=2)


if __name__ == "__main__":
    main()
