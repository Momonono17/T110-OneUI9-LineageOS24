#!/usr/bin/env python3
"""Prepare Samsung Settings (One UI 9.0) for the SM-T110 prototype.

Measured integration, same method as SystemUI
(scripts/prepare-systemui.py, whose dex/manifest machinery this
script reuses):

- Verifies the pinned donor SecSettings APK and donor framework
  jars by SHA-256. Nothing proprietary is committed; every input
  is a local file verified against its pin before use.
- Trims resources with aapt2 optimize: French and English locales
  only, every non-locale configuration kept (tablet sw600dp /
  w600dp / land / night included), target densities mdpi/hdpi.
  Measured: 118,071,352 -> about 60 MB. Other system languages
  fall back to English inside Settings. The -c config filter is
  mandatory; without it aapt2 optimize inflates the APK.
- Extends the Samsung framework subset: seed is the union of the
  SystemUI and Settings external Samsung references, closure
  extracted from the donor framework (baksmali/smali), Knox and
  Samsung account classes excluded per the debloat policy. The
  merged subset jar replaces the SystemUI-only one in the module.
- Patches the binary AndroidManifest: <uses-library> entries for
  the subset/shim shared libraries, android:enabled=false on the
  70 measured debloat components (Knox/enterprise services,
  telephony/SIM/satellite, Bixby, DeX, cover, SCPM, retail,
  payment, game, Samsung account receiver). Knox lock-screen
  bridge activities are deliberately kept enabled: disabling them
  in bulk can break PIN creation.
- Re-signs with the platform key passed in. The current base is a
  test-keys build, so joining android.uid.system requires the
  public AOSP testkey today, like SystemUI; the ROM release key
  once the base is signed with it. No authenticity guarantee.
- Emits the priv-app permission allowlist, excluding Knox,
  Samsung account, wallet/payment, game and telephony/SIM/
  satellite permissions.

Prototype only. Nothing here promises Settings starts: Samsung
hidden-API methods missing from the LineageOS framework, excluded
Knox classes and Bluetooth cast classes present in no donor jar
are documented runtime risks in docs/SETTINGS.md. If Settings
crash-loops, disabling the module from recovery restores the
LineageOS Settings, which is only overlaid, never modified.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

SETTINGS_SHA256 = \
    "f114fab8da63ca3a97f880e64ff464475e1c38e350b184abcad7445876083a09"
SETTINGS_SIZE = 118071352
KEEP_LOCALES = ("fr", "fr-rCA", "en", "en-rGB", "en-rUS")
LOCALE_CONFIG = re.compile(
    r"^[a-z]{2,3}(-r[A-Z]{2})?(-(neuter|feminine|masculine))?$")
# Debloat components, case-insensitive substrings, measured at 70
# components (50 activities, 7 services, 11 receivers, 2 providers).
# Knox lock bridges (ChooseLockGenericBridge, ConfirmUCMLockPassword,
# KnoxChooseLockTwoFactor, ConfirmDeviceCredentialActivityBridge)
# match none of these on purpose.
DISABLE_SUBSTRINGS = (
    "bixby", "scpm", "satellite", "samsungaccount", "retailmode",
    "gamecontroller", "dexmode", "dextalkback", "coverscreen",
    "xcover", "securefolder", "enterpriseprivacy",
    "actiondisabledbyadmin", "knoxrestrictions",
    "samsungknoxprivacy", "lockknoxprofile", "knoxworkchallenge",
    "workprofileconfirm", ".sim.", "simstatus", "simonboarding",
    "network.telephony.", "tetherprovisioningcarrier",
    "paymentsettings", "paymentdefault", "devicenamesa", "pcovalue",
)
PERMISSION_EXCLUDE = (
    "knox", "samsungaccount", "samsung.account", "wallet",
    "samsungpay", "spay", "bixby", "manage_game_mode",
    "call_phone", "read_phone_state", "read_privileged_phone_state",
    "modify_phone_state", "restart_telephony_process",
    "control_sim_auto_pin_management", "satellite_communication",
)


def load_systemui_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "prepare-systemui.py")
    spec = importlib.util.spec_from_file_location("prepare_systemui",
                                                  path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trim_apk(aapt2, apk, out, java_home):
    """aapt2 optimize keeping fr/en locales + all non-locale configs."""
    dump = subprocess.run([aapt2, "dump", "configurations", apk],
                          check=True, capture_output=True, text=True)
    configs = [line.strip() for line in dump.stdout.splitlines()
               if line.strip()]
    keep = [c for c in configs
            if not LOCALE_CONFIG.match(c)
            and not re.search(r"-[a-z]{2}$", c)]
    keep += [c for c in KEEP_LOCALES if c in configs]
    subprocess.run([aapt2, "optimize", "-c", ",".join(keep),
                    "--target-densities", "mdpi,hdpi",
                    "-o", out, apk],
                   check=True, capture_output=True)
    return len(configs), len(keep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True, help="pinned SecSettings APK")
    ap.add_argument("--systemui-apk",
                    help="pinned SystemUI APK; its references join the "
                         "subset seed so one merged jar serves both")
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
                    help="directory holding aapt2, zipalign, apksigner")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    work = os.path.join(args.out_dir, "work")
    os.makedirs(work, exist_ok=True)
    report = {}
    ps = load_systemui_module()
    java_home = os.path.dirname(os.path.dirname(
        os.path.abspath(args.java)))
    # apksigner is a shell wrapper that execs plain `java`, so the
    # JDK bin directory must be on PATH, not only in JAVA_HOME.
    env = {**os.environ, "JAVA_HOME": java_home,
           "PATH": os.path.join(java_home, "bin") + os.pathsep
           + os.environ.get("PATH", "")}

    assert ps.file_sha256(args.apk) == SETTINGS_SHA256, \
        "SecSettings pin mismatch"
    assert os.path.getsize(args.apk) == SETTINGS_SIZE
    for jar, pin in ps.DONOR_JARS.items():
        path = os.path.join(args.framework_dir, jar)
        assert ps.file_sha256(path) == pin, f"{jar} pin mismatch"
        report.setdefault("donor_jars", {})[jar] = {
            "size": os.path.getsize(path), "sha256": pin}
    report["donor_apk"] = {"size": SETTINGS_SIZE,
                           "sha256": SETTINGS_SHA256}

    # --- resource trimming (fr/en, tablet configs kept) ---
    aapt2 = os.path.join(args.build_tools, "aapt2")
    trimmed = os.path.join(work, "settings-trimmed.apk")
    total_configs, kept_configs = trim_apk(aapt2, args.apk, trimmed,
                                           java_home)
    badging = subprocess.run([aapt2, "dump", "badging", trimmed],
                             check=True, capture_output=True, text=True)
    assert "name='com.android.settings'" in badging.stdout
    assert "sdkVersion:'37'" in badging.stdout or \
        "minSdkVersion:'37'" in badging.stdout
    report["trimming"] = {
        "locales_kept": list(KEEP_LOCALES),
        "configs_before": total_configs,
        "configs_kept_in_filter": kept_configs,
        "size_before": SETTINGS_SIZE,
        "size_after": os.path.getsize(trimmed)}

    # --- merged framework subset (SystemUI + Settings seeds) ---
    refs = ps.apk_samsung_refs(args.apk)
    report["samsung_external_refs"] = len(refs)
    seed = set(refs)
    if args.systemui_apk:
        assert ps.file_sha256(args.systemui_apk) == ps.SYSTEMUI_SHA256, \
            "SystemUI pin mismatch"
        systemui_refs = ps.apk_samsung_refs(args.systemui_apk)
        report["systemui_external_refs"] = len(systemui_refs)
        seed |= systemui_refs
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

    # --- manifest patch on the trimmed APK ---
    with zipfile.ZipFile(trimmed) as z:
        manifest = z.read("AndroidManifest.xml")
        entries = [(item, z.read(item.filename))
                   for item in z.infolist()
                   if not item.filename.startswith("META-INF/")
                   and item.filename != "AndroidManifest.xml"]
    patched, disabled, permissions = ps.patch_manifest(
        manifest, list(ps.LIBRARIES), DISABLE_SUBSTRINGS,
        match_substrings=True)
    report["disabled_components"] = sorted(disabled)
    report["disabled_count"] = len(disabled)
    report["requested_permissions"] = len(set(permissions))

    unsigned = os.path.join(work, "settings-unsigned.apk")
    with zipfile.ZipFile(unsigned, "w") as z:
        info = zipfile.ZipInfo("AndroidManifest.xml")
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, patched)
        for item, data in entries:
            info = zipfile.ZipInfo(item.filename)
            info.compress_type = item.compress_type
            z.writestr(info, data)
    aligned = os.path.join(work, "settings-aligned.apk")
    subprocess.run([os.path.join(args.build_tools, "zipalign"),
                    "-f", "-p", "4", unsigned, aligned],
                   check=True, capture_output=True)
    signed = os.path.join(args.out_dir, "Settings.apk")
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
    report["settings_apk"] = {
        "size": os.path.getsize(signed),
        "sha256": ps.file_sha256(signed),
        "verify": [line for line in verify.stdout.splitlines()
                   if "Verified" in line or "SHA-256 digest" in line]}
    # aapt2 must still parse the patched, re-signed APK
    subprocess.run([aapt2, "dump", "badging", signed],
                   check=True, capture_output=True)

    kept = sorted({p for p in permissions
                   if not any(x in p.lower()
                              for x in PERMISSION_EXCLUDE)})
    allowlist = ['<?xml version="1.0" encoding="utf-8"?>',
                 "<permissions>",
                 '    <privapp-permissions '
                 'package="com.android.settings">']
    allowlist += [f'        <permission name="{p}"/>' for p in kept]
    allowlist += ["    </privapp-permissions>", "</permissions>", ""]
    with open(os.path.join(
            args.out_dir, "privapp-permissions-com.android.settings.xml"),
            "w") as fh:
        fh.write("\n".join(allowlist))
    report["allowlisted_permissions"] = len(kept)
    report["excluded_permissions"] = sorted(
        set(permissions) - set(kept))
    report["libraries"] = ps.LIBRARIES
    with open(os.path.join(args.out_dir, "settings-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
