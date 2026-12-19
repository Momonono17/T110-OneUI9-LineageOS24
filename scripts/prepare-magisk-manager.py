#!/usr/bin/env python3
"""Prepare the mandatory-root Magisk manager for the SM-T110 prototype.

Root is mandatory in this ROM: the manager shipped in the ZIP must not
offer to uninstall Magisk, restore stock images, or turn Zygisk off.
Magisk is open source, but this project does not carry a full Magisk
source build, so the pinned official APK is patched at smali level.
Every patch is anchored on exact smali text from the pinned APK and
the script fails loudly if an anchor is missing, so an upstream
update can never silently produce an unpatched manager.

Patches (classes.dex only; classes2.dex and native libraries are
kept byte-identical):

1. Zygisk forced on, three layers:
   - Config default for the "zygisk" database setting becomes true
     (upstream defaults it to the emulator flag).
   - The database-settings delegate returns 1 for key "zygisk" on
     read and rewrites any write of that key to 1, so the setting
     cannot be turned off through the manager at all.
   - The Settings event handler forces the incoming toggle value to
     true, so the UI state can never show Zygisk off.
   - The Zygisk switch row is removed from the Settings screen.
2. Uninstall / restore-images dead ends:
   - The installer task branch that runs "run_uninstaller" returns
     false immediately. The install branches of the same class are
     untouched, so direct install and environment setup still work.
   - The installer task branch that runs "restore_imgs" returns
     false immediately.
   - The uninstall confirmation dialog composable is a no-op, so
     tapping the home-screen uninstall affordance shows nothing.
   - assets/uninstaller.sh is replaced by a stub that refuses.
3. The APK is re-signed with the key passed in. The current base is
   a test-keys build, so that is the public AOSP testkey today.

Known limits, honestly:
- The home-screen uninstall icon button itself is inlined Compose
  code and is not removed; it is inert (no dialog, no action).
- A root shell can still remove Magisk by hand (flash stock boot,
  delete /data/adb). Mandatory root is a product policy for the
  manager UI, not a security boundary against root itself.
- "Cannot be removed" for the manager app comes from placement:
  pack-prototype.py ships it as a system priv-app through the
  module magic mount, so Android offers no normal uninstall for it
  (at most "disable", which a root shell can undo; see the
  mandatory-root post-fs-data script in pack-prototype.py).
- There is no "disable root" / su-access setting in Magisk 31.1 to
  remove: the Superuser settings only cover notification, mount
  namespace, multiuser, biometric auth, and su restrict. The
  hide-the-app (repackage) option also no longer exists upstream.

Nothing here is tested on hardware.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

MAGISK_SHA256 = \
    "89cefac0a318afa39fb3880c45c87b036c05bc1ebf02a7a715b7f8d7c26ac6e7"
MAGISK_VERSION = "31.1"

UNINSTALLER_STUB = """#!/system/bin/sh
# Mandatory-root ROM: Magisk removal is disabled in this build.
echo "! Magisk uninstall is disabled in this ROM"
exit 1
"""

# (relative smali path, anchor, replacement, description)
# Anchors are exact text from the pinned APK's baksmali output.
PATCHES = [
    (
        "t6/c.smali",
        "    sget-boolean v1, Lt6/i;->p:Z\n",
        "    const/4 v1, 0x1\n",
        "zygisk setting default forced to true in Config clinit",
    ),
    (
        "a0/o.smali",
        ".method public declared-synchronized k(Lt6/c;)"
        "Ljava/lang/Integer;\n    .registers 5\n",
        ".method public declared-synchronized k(Lt6/c;)"
        "Ljava/lang/Integer;\n    .registers 5\n"
        "    iget-byte v0, p0, La0/o;->a:B\n"
        "    const/4 v1, 0x1\n"
        "    if-ne v0, v1, :t110_orig\n"
        "    iget-object v0, p0, La0/o;->c:Ljava/lang/Object;\n"
        "    const-string v1, \"zygisk\"\n"
        "    invoke-virtual {v1, v0}, "
        "Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n"
        "    move-result v0\n"
        "    if-eqz v0, :t110_orig\n"
        "    const/4 v0, 0x1\n"
        "    invoke-static {v0}, "
        "Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;\n"
        "    move-result-object v0\n"
        "    return-object v0\n"
        "    :t110_orig\n",
        "database settings delegate reads zygisk as 1",
    ),
    (
        "a0/o.smali",
        ".method public q(Lt6/c;I)V\n    .registers 6\n",
        ".method public q(Lt6/c;I)V\n    .registers 6\n"
        "    iget-byte v0, p0, La0/o;->a:B\n"
        "    const/4 v1, 0x1\n"
        "    if-ne v0, v1, :t110_orig\n"
        "    iget-object v0, p0, La0/o;->c:Ljava/lang/Object;\n"
        "    const-string v1, \"zygisk\"\n"
        "    invoke-virtual {v1, v0}, "
        "Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n"
        "    move-result v0\n"
        "    if-eqz v0, :t110_orig\n"
        "    const/4 p2, 0x1\n"
        "    :t110_orig\n",
        "database settings delegate rewrites zygisk writes to 1",
    ),
    (
        "b5/g.smali",
        "    move-result v1\n"
        "\n"
        "    .line 1150\n"
        "    check-cast v0, Ls7/r;\n",
        "    move-result v1\n"
        "    const/4 v1, 0x1\n"
        "\n"
        "    .line 1150\n"
        "    check-cast v0, Ls7/r;\n",
        "settings handler forces the zygisk toggle value to true",
    ),
    (
        "l7/f.smali",
        "    iget-boolean v3, v12, Ls7/p;->w:Z\n",
        "    iget-boolean v3, v12, Ls7/p;->w:Z\n"
        "    const/4 v3, 0x1\n",
        "settings screen always renders zygisk as on",
    ),
    (
        "f7/u.smali",
        "    packed-switch v0, :pswitch_data_36\n",
        "    packed-switch v0, :pswitch_data_36\n"
        "    const/4 p1, 0x0\n"
        "    invoke-static {p1}, "
        "Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;\n"
        "    move-result-object p1\n"
        "    return-object p1\n",
        "run_uninstaller branch returns false (install branches "
        "untouched)",
    ),
    (
        "f7/v.smali",
        "    packed-switch v0, :pswitch_data_38\n",
        "    packed-switch v0, :pswitch_data_38\n"
        "    const/4 p1, 0x0\n"
        "    invoke-static {p1}, "
        "Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;\n"
        "    move-result-object p1\n"
        "    return-object p1\n",
        "restore_imgs branch returns false",
    ),
    (
        "n7/t.smali",
        ".method public static final m(Lx8/a;Lx8/a;Lx8/a;Lq1/p;"
        "La1/p0;I)V\n    .registers 24\n",
        ".method public static final m(Lx8/a;Lx8/a;Lx8/a;Lq1/p;"
        "La1/p0;I)V\n    .registers 24\n"
        "    return-void\n",
        "uninstall confirmation dialog composable is a no-op",
    ),
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True,
                    help="pinned official Magisk APK")
    ap.add_argument("--out", required=True, help="output APK path")
    ap.add_argument("--report", help="write a JSON report here")
    ap.add_argument("--java", default="java")
    ap.add_argument("--baksmali", required=True)
    ap.add_argument("--smali", required=True)
    ap.add_argument("--zipalign", required=True)
    ap.add_argument("--apksigner", required=True,
                    help="apksigner jar")
    ap.add_argument("--key", required=True, help="signing key .pk8")
    ap.add_argument("--cert", required=True, help="signing cert .pem")
    args = ap.parse_args()

    data = open(args.input, "rb").read()
    assert sha256(data) == MAGISK_SHA256, "Magisk pin mismatch"

    work = tempfile.mkdtemp(prefix="magisk-manager-")
    try:
        src = zipfile.ZipFile(args.input)
        dex = src.read("classes.dex")
        dex_path = os.path.join(work, "classes.dex")
        open(dex_path, "wb").write(dex)
        smali_dir = os.path.join(work, "smali")
        run([args.java, "-jar", args.baksmali, "disassemble",
             dex_path, "-o", smali_dir])

        applied = []
        for rel, anchor, replacement, desc in PATCHES:
            path = os.path.join(smali_dir, rel)
            text = open(path).read()
            count = text.count(anchor)
            assert count == 1, \
                f"anchor for {desc!r} found {count} times in {rel}"
            open(path, "w").write(text.replace(anchor, replacement))
            applied.append(desc)
            print("patched:", desc)

        # The Zygisk switch row: drop its composable call. The row
        # is the k7/l->k call fed by the zygisk state field; the
        # denylist row below it uses a different register window.
        settings = os.path.join(smali_dir, "l7/f.smali")
        text = open(settings).read()
        anchor = ("    invoke-static/range {v23 .. v31}, "
                  "Lk7/l;->k(Ljava/lang/String;ZLq1/p;"
                  "Ljava/lang/String;ZLx8/l;La1/p0;II)V\n")
        assert text.count(anchor) == 1, "zygisk switch row anchor"
        open(settings, "w").write(text.replace(anchor, ""))
        applied.append("zygisk switch row removed from settings")

        new_dex = os.path.join(work, "classes-new.dex")
        run([args.java, "-jar", args.smali, "assemble",
             "--api", "24", smali_dir, "-o", new_dex])
        new_dex_data = open(new_dex, "rb").read()

        unsigned = os.path.join(work, "unsigned.apk")
        with zipfile.ZipFile(unsigned, "w",
                             zipfile.ZIP_DEFLATED) as out:
            for item in src.infolist():
                name = item.filename
                if name.startswith("META-INF/") and (
                        name.endswith((".RSA", ".SF", ".MF"))):
                    continue
                if name == "classes.dex":
                    payload = new_dex_data
                elif name == "assets/uninstaller.sh":
                    payload = UNINSTALLER_STUB.encode()
                else:
                    payload = src.read(name)
                # Preserve the official compression per entry
                # (extractNativeLibs is true, libraries are
                # deflated, resources.arsc is stored).
                info = zipfile.ZipInfo(name,
                                       date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = item.compress_type
                info.external_attr = item.external_attr
                out.writestr(info, payload)
        applied.append("assets/uninstaller.sh replaced by a stub")

        aligned = os.path.join(work, "aligned.apk")
        run([args.zipalign, "-p", "-f", "4", unsigned, aligned])
        os.makedirs(os.path.dirname(os.path.abspath(args.out)),
                    exist_ok=True)
        run([args.java, "-jar", args.apksigner, "sign",
             "--key", args.key, "--cert", args.cert,
             "--v4-signing-enabled", "false",
             "--out", args.out, aligned])
        run([args.java, "-jar", args.apksigner, "verify",
             "--verbose", args.out])
    finally:
        shutil.rmtree(work, ignore_errors=True)

    out_data = open(args.out, "rb").read()
    report = {
        "input": {"version": MAGISK_VERSION, "size": len(data),
                  "sha256": sha256(data)},
        "output": {"size": len(out_data), "sha256": sha256(out_data)},
        "patches_applied": applied,
        "not_removed": [
            "home-screen uninstall icon button remains visible but "
            "inert (inlined Compose code; dialog and action dead)",
            "a root shell can still remove Magisk manually; "
            "mandatory root is manager policy, not a boundary "
            "against root",
            "install / direct-install flows kept on purpose",
        ],
        "signature": "re-signed with the key passed in "
                     "(AOSP testkey for the current test-keys "
                     "base), APK signature schemes v2+v3, "
                     "verified with apksigner",
        "placement": "system priv-app via the ROM image/module "
                     "magic mount; system apps have no normal "
                     "uninstall path in Android",
        "su_folder": "/data/adb kept writable on purpose (live "
                     "Magisk state: su policies, settings, "
                     "modules); hardened by "
                     "scripts/mandatory-root.sh (0700, "
                     "root-owned, binaries not group/world "
                     "writable). Read-only would break su "
                     "grants and module installs and root "
                     "could undo it anyway.",
        "tested_on_hardware": False,
    }
    print(json.dumps(report, indent=2))
    if args.report:
        with open(args.report, "w") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
