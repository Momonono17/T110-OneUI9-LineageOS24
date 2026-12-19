#!/usr/bin/env python3
"""Prepare Samsung SecSetupWizard for the SM-T110 system image.

Same measured method as SystemUI/Settings
(scripts/prepare-systemui.py machinery):

- Verifies the pinned donor SecSetupWizard APK and donor framework
  jars by SHA-256. Nothing proprietary is committed.
- Strips the only native library (lib/arm64-v8a/libDiagMonKey.so,
  diagnostics, arm64-only on a 32-bit target).
- Extends the Samsung framework subset: seed is the union of the
  SystemUI, Settings and SetupWizard external Samsung references,
  Knox/Samsung-account classes excluded (debloat policy).
- Patches the binary AndroidManifest: <uses-library> entries for
  the subset/shim shared libraries; android:enabled=false on
  KME/FOTA/carrier/Bixby/Pay components before first boot.
- Re-signs with the platform key passed in (public AOSP testkey
  while the base is test-keys; no authenticity guarantee).
- Emits the priv-app permission allowlist, excluding Knox,
  Samsung account, wallet/payment, Bixby and telephony carrier
  permissions.

First-boot critical and untested: the step sequence is CSC-driven
and this ROM ships no Samsung CSC configuration, so which steps
run is unknown until a real first boot. The pack script replaces
LineageSetupWizard in the system image so exactly one wizard
competes for HOME; the rescue path is reflashing the base ROM.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import zipfile

SETUPWIZARD_SHA256 = \
    "59ba94e255596332a584e1c2c65b79a428f5ffb99810f80a9ff828a0d8d397ff"
SETUPWIZARD_SIZE = 13557762
DISABLE_SUBSTRINGS = (
    ".fota.", "softwareupdate", "swupdate", "prekme", "kme",
    "knox", "bixby", "secpay", "samsungpay", "vzw", "carrier",
    "operator", "esim", "euicc",
)
PERMISSION_EXCLUDE = (
    "knox", "samsungaccount", "samsung.account", "wallet",
    "samsungpay", "spay", "bixby", "scloud", "carrier",
    "invoke_carrier_setup", "modify_phone_state",
)


def load_systemui_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "prepare-systemui.py")
    spec = importlib.util.spec_from_file_location("prepare_systemui",
                                                  path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True,
                    help="pinned SecSetupWizard APK")
    ap.add_argument("--systemui-apk", help="pinned SystemUI APK")
    ap.add_argument("--settings-apk", help="pinned SecSettings APK")
    ap.add_argument("--framework-dir", required=True)
    ap.add_argument("--shims-dex", required=True)
    ap.add_argument("--platform-key", required=True)
    ap.add_argument("--platform-cert", required=True)
    ap.add_argument("--java", default="java")
    ap.add_argument("--baksmali", required=True)
    ap.add_argument("--smali", required=True)
    ap.add_argument("--build-tools", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    work = os.path.join(args.out_dir, "work")
    os.makedirs(work, exist_ok=True)
    report = {}
    ps = load_systemui_module()
    java_home = os.path.dirname(os.path.dirname(
        os.path.abspath(args.java)))
    env = {**os.environ, "JAVA_HOME": java_home,
           "PATH": os.path.join(java_home, "bin") + os.pathsep
           + os.environ.get("PATH", "")}

    assert ps.file_sha256(args.apk) == SETUPWIZARD_SHA256, \
        "SecSetupWizard pin mismatch"
    assert os.path.getsize(args.apk) == SETUPWIZARD_SIZE
    for jar, pin in ps.DONOR_JARS.items():
        path = os.path.join(args.framework_dir, jar)
        assert ps.file_sha256(path) == pin, f"{jar} pin mismatch"
    report["donor_apk"] = {"size": SETUPWIZARD_SIZE,
                           "sha256": SETUPWIZARD_SHA256}

    refs = ps.apk_samsung_refs(args.apk)
    report["samsung_external_refs"] = len(refs)
    seed = set(refs)
    if args.systemui_apk:
        seed |= ps.apk_samsung_refs(args.systemui_apk)
    if args.settings_apk:
        seed |= ps.apk_samsung_refs(args.settings_apk)
    subset_jar, seed_count, closure_count = ps.extract_subset(
        args.framework_dir, seed, work, args.java,
        args.baksmali, args.smali)
    report["framework_subset_merged"] = {
        "seed_classes": seed_count, "closure_classes": closure_count,
        "size": os.path.getsize(subset_jar),
        "sha256": ps.file_sha256(subset_jar),
        "excluded": "Knox and Samsung account classes (debloat)"}
    shutil.copyfile(subset_jar, os.path.join(
        args.out_dir, ps.LIBRARIES["t110.samsung.framework"]))
    shutil.copyfile(args.shims_dex, os.path.join(
        args.out_dir, ps.LIBRARIES["t110.samsung.shims"]))
    for jar in ("sprengine.jar", "semextendedformat.jar"):
        shutil.copyfile(os.path.join(args.framework_dir, jar),
                        os.path.join(args.out_dir, jar))

    with zipfile.ZipFile(args.apk) as z:
        manifest = z.read("AndroidManifest.xml")
        stripped = [n for n in z.namelist() if n.startswith("lib/")]
        entries = [(item, z.read(item.filename))
                   for item in z.infolist()
                   if not item.filename.startswith("META-INF/")
                   and not item.filename.startswith("lib/")
                   and item.filename != "AndroidManifest.xml"]
    report["stripped_native_libs"] = stripped
    patched, disabled, permissions = ps.patch_manifest(
        manifest, list(ps.LIBRARIES), DISABLE_SUBSTRINGS,
        match_substrings=True)
    report["disabled_components"] = sorted(disabled)
    report["disabled_count"] = len(disabled)
    report["requested_permissions"] = len(set(permissions))

    unsigned = os.path.join(work, "setupwizard-unsigned.apk")
    with zipfile.ZipFile(unsigned, "w") as z:
        info = zipfile.ZipInfo("AndroidManifest.xml")
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, patched)
        for item, data in entries:
            info = zipfile.ZipInfo(item.filename)
            info.compress_type = item.compress_type
            z.writestr(info, data)
    aligned = os.path.join(work, "setupwizard-aligned.apk")
    subprocess.run([os.path.join(args.build_tools, "zipalign"),
                    "-f", "-p", "4", unsigned, aligned],
                   check=True, capture_output=True)
    signed = os.path.join(args.out_dir, "SecSetupWizard.apk")
    subprocess.run(
        [os.path.join(args.build_tools, "apksigner"), "sign",
         "--key", args.platform_key, "--cert", args.platform_cert,
         "--v1-signing-enabled", "false",
         "--v2-signing-enabled", "true",
         "--v3-signing-enabled", "true",
         "--out", signed, aligned],
        check=True, capture_output=True, env=env)
    verify = subprocess.run(
        [os.path.join(args.build_tools, "apksigner"), "verify",
         "--verbose", "--print-certs", signed],
        check=True, capture_output=True, text=True, env=env)
    report["setupwizard_apk"] = {
        "size": os.path.getsize(signed),
        "sha256": ps.file_sha256(signed),
        "verify": [line for line in verify.stdout.splitlines()
                   if "Verified" in line or "SHA-256 digest" in line]}
    aapt2 = os.path.join(args.build_tools, "aapt2")
    badging = subprocess.run([aapt2, "dump", "badging", signed],
                             check=True, capture_output=True, text=True)
    assert "com.sec.android.app.SecSetupWizard" in badging.stdout

    kept = sorted({p for p in permissions
                   if not any(x in p.lower()
                              for x in PERMISSION_EXCLUDE)})
    allowlist = ['<?xml version="1.0" encoding="utf-8"?>',
                 "<permissions>",
                 '    <privapp-permissions '
                 'package="com.sec.android.app.SecSetupWizard">']
    allowlist += [f'        <permission name="{p}"/>' for p in kept]
    allowlist += ["    </privapp-permissions>", "</permissions>", ""]
    with open(os.path.join(
            args.out_dir,
            "privapp-permissions-com.sec.android.app.SecSetupWizard.xml"),
            "w") as fh:
        fh.write("\n".join(allowlist))
    report["allowlisted_permissions"] = len(kept)
    report["excluded_permissions"] = sorted(
        set(permissions) - set(kept))
    report["libraries"] = ps.LIBRARIES
    with open(os.path.join(args.out_dir, "setupwizard-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
