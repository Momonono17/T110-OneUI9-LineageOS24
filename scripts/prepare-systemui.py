#!/usr/bin/env python3
"""Prepare Samsung SystemUI 16 for the SM-T110 prototype module.

Measured integration, libraries first, then SystemUI:

- Verifies the pinned SystemUI APK and the pinned donor framework
  jars by SHA-256. Nothing proprietary is committed; every input is
  a local file verified against its pin before use.
- Extracts only the Samsung framework classes SystemUI actually
  references, plus their closure inside the donor framework, into a
  small subset jar (baksmali/smali). The whole 54 MB donor
  framework.jar is never shipped: it would shadow the LineageOS
  framework. Knox and Samsung account classes are excluded on
  purpose (debloat policy); the fake Knox/account shims cover the
  small surface they can, the rest is a documented runtime risk.
- Patches the binary AndroidManifest: adds <uses-library> entries
  for the subset jar, the two small donor jars shipped whole
  (sprengine, semextendedformat), and the shims dex jar, declared
  as shared libraries in etc/permissions by the pack script; sets
  android:enabled=false on debloat-conflicting components (AOD,
  edge lighting, cover, wallet, app clips, low-light clock) so
  they never start, before first boot.
- Re-signs with the platform key passed in. The current base is a
  test-keys build, so its platform certificate is the public AOSP
  testkey; joining android.uid.systemui requires that certificate
  today, and the ROM release key once the base is signed with it.
- Emits the priv-app permission allowlist from the manifest,
  excluding Knox, Samsung account, wallet/payment and Bixby
  permissions.

This produces files for the prototype module only. It does not
promise SystemUI starts: hidden-API breakage between Android 16
and the Android 17 base, Samsung-modified framework methods, and
1 GB RAM residency are unmeasured until a device or emulator boots
it. SystemUI is the single riskiest component in this ROM.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile

SYSTEMUI_SHA256 = \
    "e7cdb3588c7565739c3982de3ba79260b140ee637c592d0b73c3b17c743ac2b8"
DONOR_JARS = {
    "framework.jar":
        "cb059f15fe69db469804f1b872351999722869d8eacddcd8167656339db4fd02",
    "sprengine.jar":
        "8f63ebf75d366fd3e5e184a51b6b0910bee32ee3392f967bca7a7330a87fc57e",
    "semextendedformat.jar":
        "a7a7f8479047966d041cff982ba89c6a6cab4ecbbabd61fa8669bf58157536b2",
}
# Shared libraries declared to SystemUI through <uses-library>.
# name -> file shipped in system/framework by the pack script.
LIBRARIES = {
    "t110.samsung.framework": "t110-samsung-framework-subset.jar",
    "t110.samsung.sprengine": "sprengine.jar",
    "t110.samsung.semextendedformat": "semextendedformat.jar",
    "t110.samsung.shims": "t110-samsung-shims-dex.jar",
}
EXCLUDE_PREFIXES = ("Lcom/samsung/android/knox/",
                    "Lcom/samsung/android/account/")
INCLUDE_PREFIXES = ("Lcom/samsung/", "Lcom/sec/",
                    "Lcom/android/internal/", "Lvendor/samsung/")
# Components disabled in the manifest before first boot (debloat).
DISABLE_PATTERNS = (
    "com.android.systemui.wallet.",
    "com.android.systemui.edgelighting.",
    "com.android.systemui.cover.",
    "com.android.systemui.coverlauncher.",
    "com.android.wm.shell.compatui.coverlauncher.",
    "com.android.systemui.doze.DozeService",
    "com.android.systemui.doze.AODIntentService",
    "com.android.systemui.screenshot.appclips.",
    "com.google.android.systemui.lowlightclock.",
)
PERMISSION_EXCLUDE = ("knox", "samsung.account", "wallet", "samsungpay",
                      "bixby", "game", "samsung.android.spay")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --- dex parsing ----------------------------------------------------

def _uleb(data, off):
    result = shift = 0
    while True:
        byte = data[off]
        off += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, off
        shift += 7


def dex_types(data):
    """(referenced type descriptors, defined class descriptors)."""
    assert data[:4] == b"dex\n", "not a dex file"
    str_size, str_off = struct.unpack_from("<II", data, 56)
    type_size, type_off = struct.unpack_from("<II", data, 64)
    class_size, class_off = struct.unpack_from("<II", data, 96)
    strings = []
    for i in range(str_size):
        off = struct.unpack_from("<I", data, str_off + 4 * i)[0]
        _, pos = _uleb(data, off)
        end = data.index(b"\0", pos)
        strings.append(data[pos:end].decode("utf-8", "replace"))
    types = [strings[struct.unpack_from("<I", data, type_off + 4 * i)[0]]
             for i in range(type_size)]
    defined = {types[struct.unpack_from("<I", data, class_off + 32 * i)[0]]
               for i in range(class_size)}
    return set(types), defined


def apk_samsung_refs(apk_path):
    """External com/samsung + com/sec classes the APK references."""
    referenced, defined = set(), set()
    with zipfile.ZipFile(apk_path) as z:
        for name in z.namelist():
            if name.startswith("classes") and name.endswith(".dex"):
                refs, defs = dex_types(z.read(name))
                referenced |= refs
                defined |= defs
    external = referenced - defined
    return {t for t in external
            if t.startswith(("Lcom/samsung/", "Lcom/sec/"))}


# --- framework subset extraction ------------------------------------

def extract_subset(framework_dir, seed, work_dir, java, baksmali, smali):
    """Disassemble seed classes + closure, reassemble one dex jar."""
    dex_dir = os.path.join(work_dir, "fwdex")
    os.makedirs(dex_dir, exist_ok=True)
    where = {}
    for jar in DONOR_JARS:
        with zipfile.ZipFile(os.path.join(framework_dir, jar)) as z:
            for name in z.namelist():
                if not name.endswith(".dex"):
                    continue
                path = os.path.join(dex_dir, f"{jar[:-4]}-{name}")
                with open(path, "wb") as fh:
                    fh.write(z.read(name))
                _, defined = dex_types(open(path, "rb").read())
                for cls in defined:
                    where.setdefault(cls, path)
    seed = {c for c in seed if c in where
            and not c.startswith(EXCLUDE_PREFIXES)}
    out_dir = os.path.join(work_dir, "subset-smali")
    shutil.rmtree(out_dir, ignore_errors=True)
    os.makedirs(out_dir)
    done, frontier = set(), set(seed)
    for _ in range(16):
        todo = frontier - done
        if not todo:
            break
        by_dex = collections.defaultdict(list)
        for cls in todo:
            if cls in where:
                by_dex[where[cls]].append(cls)
        for dex_path, classes in by_dex.items():
            for i in range(0, len(classes), 200):
                chunk = sorted(classes)[i:i + 200]
                subprocess.run(
                    [java, "-Xmx3g", "-jar", baksmali, "disassemble",
                     "-a", "36", "--classes", ",".join(chunk),
                     "-o", out_dir, dex_path],
                    check=True, capture_output=True)
        done |= todo
        found = set()
        for root, _, files in os.walk(out_dir):
            for name in files:
                if name.endswith(".smali"):
                    text = open(os.path.join(root, name),
                                errors="replace").read()
                    found |= set(re.findall(r"L[\w/$]+;", text))
        frontier = {c for c in found if c in where
                    and c.startswith(INCLUDE_PREFIXES)
                    and not c.startswith(EXCLUDE_PREFIXES)}
    dex_path = os.path.join(work_dir, "subset-classes.dex")
    # smali 3.0.10 does not know API 36 yet; 35 assembles the same
    # instruction set for these classes.
    subprocess.run([java, "-Xmx3g", "-jar", smali, "assemble",
                    "-a", "35", "-o", dex_path, out_dir],
                   check=True, capture_output=True)
    jar_path = os.path.join(work_dir, LIBRARIES["t110.samsung.framework"])
    with zipfile.ZipFile(jar_path, "w", zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("classes.dex", date_time=(2009, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, open(dex_path, "rb").read())
    return jar_path, len(seed), len(done)


# --- binary AndroidManifest patching --------------------------------

def _string_pool(data, off):
    _, header, size = struct.unpack_from("<HHI", data, off)
    count, _, flags, strings_start, _ = struct.unpack_from(
        "<IIIII", data, off + 8)
    strings = []
    for i in range(count):
        pos = off + strings_start + struct.unpack_from(
            "<I", data, off + header + 4 * i)[0]
        if flags & 0x100:  # UTF-8 pool
            for _ in range(2):
                pos += 2 if data[pos] & 0x80 else 1
            end = data.index(b"\0", pos)
            strings.append(data[pos:end].decode("utf-8", "replace"))
        else:  # UTF-16 pool
            length = struct.unpack_from("<H", data, pos)[0]
            if length & 0x8000:
                length = ((length & 0x7FFF) << 16) | struct.unpack_from(
                    "<H", data, pos + 2)[0]
                pos += 2
            strings.append(data[pos + 2:pos + 2 + length * 2].decode(
                "utf-16-le", "replace"))
    return strings, size


def _rebuild_pool(strings, utf8):
    offsets, blob = [], bytearray()
    for text in strings:
        offsets.append(len(blob))
        if utf8:
            raw = text.encode("utf-8")
            for length in (len(text), len(raw)):
                if length > 0x7F:
                    blob += bytes([0x80 | (length >> 8), length & 0xFF])
                else:
                    blob.append(length)
            blob += raw + b"\0"
        else:
            blob += struct.pack("<H", len(text))
            blob += text.encode("utf-16-le") + b"\0\0"
    header = 28
    strings_start = header + 4 * len(strings)
    size = strings_start + len(blob)
    size += (-size) % 4
    out = bytearray(size)
    struct.pack_into("<HHI", out, 0, 0x0001, header, size)
    struct.pack_into("<IIIII", out, 8, len(strings), 0,
                     0x100 if utf8 else 0, strings_start, 0)
    for i, offset in enumerate(offsets):
        struct.pack_into("<I", out, header + 4 * i, offset)
    out[strings_start:strings_start + len(blob)] = blob
    return bytes(out)


def patch_manifest(data, library_names, disable_patterns,
                   match_substrings=False):
    """Add uses-library entries; disable debloat components.

    Disable patterns match component name prefixes by default, or
    case-insensitive substrings when match_substrings is set (the
    Settings debloat list needs substring matching). Providers and
    activity aliases are disabled the same way as activities,
    services and receivers.

    Returns (patched_bytes, disabled_component_names,
    requested_permissions).
    """
    assert struct.unpack_from("<H", data, 0)[0] == 0x0003
    pool_off = 8
    strings, pool_size = _string_pool(data, pool_off)
    flags = struct.unpack_from("<I", data, pool_off + 16)[0]
    utf8 = bool(flags & 0x100)
    # resource map follows the pool; new strings get resource id 0
    res_off = pool_off + pool_size
    res_type, _, res_size = struct.unpack_from("<HHI", data, res_off)
    assert res_type == 0x0180, hex(res_type)
    res_ids = list(struct.unpack_from(
        f"<{(res_size - 8) // 4}I", data, res_off + 8))

    def string_index(text):
        if text not in strings:
            strings.append(text)
            res_ids.append(0)
        return strings.index(text)

    android_ns = string_index(
        "http://schemas.android.com/apk/res/android")
    name_attr = string_index("name")
    required_attr = string_index("required")
    enabled_attr = string_index("enabled")
    uses_library = string_index("uses-library")
    lib_indexes = [string_index(name) for name in library_names]

    body = bytearray(data[res_off + res_size:])
    # walk element chunks, collecting edits from the end backwards
    chunks = []
    off = 0
    while off + 8 <= len(body):
        typ, _, size = struct.unpack_from("<HHI", body, off)
        if size <= 0:
            break
        chunks.append((off, typ, size))
        off += size

    def element_name(off):
        return strings[struct.unpack_from("<I", body, off + 20)[0]]

    def attributes(off):
        count = struct.unpack_from("<H", body, off + 28)[0]
        result = []
        for i in range(count):
            pos = off + 36 + 20 * i
            ns, name, raw = struct.unpack_from("<III", body, pos)
            _, _, dtype = struct.unpack_from("<HBB", body, pos + 12)
            value = struct.unpack_from("<I", body, pos + 16)[0]
            result.append((pos, ns, name, raw, dtype, value))
        return result

    disabled, permissions = [], []
    edits = []  # (offset, delete_len, insert_bytes)
    application_end = None
    for off, typ, size in chunks:
        if typ == 0x0103 and element_name(off) == "application":
            application_end = off
        if typ != 0x0102:
            continue
        element = element_name(off)
        attrs = attributes(off)
        comp_name = None
        for _, _, name, raw, _, value in attrs:
            if name == name_attr and raw != 0xFFFFFFFF:
                comp_name = strings[raw]
        if element.startswith("uses-permission") and comp_name:
            permissions.append(comp_name)
        if element in ("service", "receiver", "activity", "provider",
                       "activity-alias") and comp_name and (
                any(p in comp_name.lower() for p in disable_patterns)
                if match_substrings
                else comp_name.startswith(disable_patterns)):
            disabled.append(comp_name)
            enabled = [a for a in attrs if a[2] == enabled_attr]
            if enabled:
                pos = enabled[0][0]
                edits.append((pos + 12, 8,
                              struct.pack("<HBBI", 8, 0, 0x12, 0)))
            else:
                count = struct.unpack_from("<H", body, off + 28)[0]
                attr = struct.pack("<IIIHBBI", android_ns, enabled_attr,
                                   0xFFFFFFFF, 8, 0, 0x12, 0)
                edits.append((off + 36 + 20 * count, 0, attr))
                edits.append((off + 4, 4, struct.pack("<I", size + 20)))
                edits.append((off + 28, 2,
                              struct.pack("<H", count + 1)))
    assert application_end is not None, "no </application> found"

    insert = bytearray()
    for lib_index in lib_indexes:
        start = bytearray(36)
        struct.pack_into("<HHI", start, 0, 0x0102, 16, 76)
        struct.pack_into("<II", start, 8, 0, 0xFFFFFFFF)
        struct.pack_into("<II", start, 16, 0xFFFFFFFF, uses_library)
        struct.pack_into("<HHHHHH", start, 24, 0x14, 0x14, 2, 0, 0, 0)
        start += struct.pack("<IIIHBBI", android_ns, name_attr,
                             lib_index, 8, 0, 0x03, lib_index)
        start += struct.pack("<IIIHBBI", android_ns, required_attr,
                             0xFFFFFFFF, 8, 0, 0x12, 0)
        end = bytearray(24)
        struct.pack_into("<HHI", end, 0, 0x0103, 16, 24)
        struct.pack_into("<II", end, 8, 0, 0xFFFFFFFF)
        struct.pack_into("<II", end, 16, 0xFFFFFFFF, uses_library)
        insert += start + end
    edits.append((application_end, 0, bytes(insert)))

    for offset, delete_len, payload in sorted(
            edits, key=lambda e: e[0], reverse=True):
        body[offset:offset + delete_len] = payload

    pool = _rebuild_pool(strings, utf8)
    res_map = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(res_ids))
    res_map += b"".join(struct.pack("<I", r) for r in res_ids)
    total = 8 + len(pool) + len(res_map) + len(body)
    header = struct.pack("<HHI", 0x0003, 8, total)
    return header + pool + res_map + bytes(body), disabled, permissions


# --- main -----------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True, help="pinned SystemUI APK")
    ap.add_argument("--framework-dir", required=True,
                    help="donor system/framework directory")
    ap.add_argument("--shims-dex", required=True,
                    help="t110-samsung-shims-dex.jar from build-shims.sh")
    ap.add_argument("--platform-key", required=True,
                    help="platform private key PKCS#8 DER (outside the repo)")
    ap.add_argument("--platform-cert", required=True,
                    help="platform certificate PEM")
    ap.add_argument("--java", default="java")
    ap.add_argument("--baksmali", required=True)
    ap.add_argument("--smali", required=True)
    ap.add_argument("--build-tools", required=True,
                    help="directory holding zipalign and apksigner")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    work = os.path.join(args.out_dir, "work")
    os.makedirs(work, exist_ok=True)
    report = {}

    assert file_sha256(args.apk) == SYSTEMUI_SHA256, "SystemUI pin mismatch"
    for jar, pin in DONOR_JARS.items():
        path = os.path.join(args.framework_dir, jar)
        assert file_sha256(path) == pin, f"{jar} pin mismatch"
        report.setdefault("donor_jars", {})[jar] = {
            "size": os.path.getsize(path), "sha256": pin}

    refs = apk_samsung_refs(args.apk)
    report["samsung_external_refs"] = len(refs)
    subset_jar, seed_count, closure_count = extract_subset(
        args.framework_dir, refs, work, args.java,
        args.baksmali, args.smali)
    report["framework_subset"] = {
        "seed_classes": seed_count, "closure_classes": closure_count,
        "size": os.path.getsize(subset_jar),
        "sha256": file_sha256(subset_jar),
        "excluded": "Knox and Samsung account classes (debloat)"}
    shutil.copyfile(subset_jar, os.path.join(
        args.out_dir, LIBRARIES["t110.samsung.framework"]))
    for jar in ("sprengine.jar", "semextendedformat.jar"):
        shutil.copyfile(os.path.join(args.framework_dir, jar),
                        os.path.join(args.out_dir, jar))
    shutil.copyfile(args.shims_dex, os.path.join(
        args.out_dir, LIBRARIES["t110.samsung.shims"]))

    with zipfile.ZipFile(args.apk) as z:
        manifest = z.read("AndroidManifest.xml")
        entries = [(item, z.read(item.filename))
                   for item in z.infolist()
                   if not item.filename.startswith("META-INF/")
                   and item.filename != "AndroidManifest.xml"]
    patched, disabled, permissions = patch_manifest(
        manifest, list(LIBRARIES), DISABLE_PATTERNS)
    report["disabled_components"] = sorted(disabled)
    report["requested_permissions"] = len(set(permissions))

    unsigned = os.path.join(work, "systemui-unsigned.apk")
    with zipfile.ZipFile(unsigned, "w") as z:
        # Preserve per-entry compression: dex and resources.arsc are
        # stored uncompressed in the original so ART and the resource
        # loader can mmap them; recompressing everything breaks that.
        info = zipfile.ZipInfo("AndroidManifest.xml")
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, patched)
        for item, data in entries:
            info = zipfile.ZipInfo(item.filename)
            info.compress_type = item.compress_type
            z.writestr(info, data)
    aligned = os.path.join(work, "systemui-aligned.apk")
    subprocess.run([os.path.join(args.build_tools, "zipalign"),
                    "-f", "-p", "4", unsigned, aligned],
                   check=True, capture_output=True)
    signed = os.path.join(args.out_dir, "SystemUI.apk")
    subprocess.run(
        [os.path.join(args.build_tools, "apksigner"), "sign",
         "--key", args.platform_key, "--cert", args.platform_cert,
         "--v1-signing-enabled", "false",
         "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true",
         "--out", signed, aligned],
        check=True, capture_output=True,
        env={**os.environ, "JAVA_HOME": os.path.dirname(
            os.path.dirname(os.path.abspath(args.java)))})
    verify = subprocess.run(
        [os.path.join(args.build_tools, "apksigner"), "verify",
         "--verbose", "--print-certs", signed],
        check=True, capture_output=True, text=True,
        env={**os.environ, "JAVA_HOME": os.path.dirname(
            os.path.dirname(os.path.abspath(args.java)))})
    report["systemui_apk"] = {
        "size": os.path.getsize(signed),
        "sha256": file_sha256(signed),
        "verify": [line for line in verify.stdout.splitlines()
                   if "Verified" in line or "SHA-256 digest" in line]}

    kept = sorted({p for p in permissions
                   if not any(x in p.lower()
                              for x in PERMISSION_EXCLUDE)})
    allowlist = ['<?xml version="1.0" encoding="utf-8"?>',
                 "<permissions>",
                 '    <privapp-permissions package="com.android.systemui">']
    allowlist += [f'        <permission name="{p}"/>' for p in kept]
    allowlist += ["    </privapp-permissions>", "</permissions>", ""]
    with open(os.path.join(
            args.out_dir, "privapp-permissions-com.android.systemui.xml"),
            "w") as fh:
        fh.write("\n".join(allowlist))
    report["allowlisted_permissions"] = len(kept)
    report["libraries"] = LIBRARIES
    with open(os.path.join(args.out_dir, "systemui-report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
