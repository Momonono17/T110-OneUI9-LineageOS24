#!/usr/bin/env python3
"""Strip non-armeabi-v7a native libraries from a multi-arch APK.

The SM-T110 (Marvell PXA986, Cortex-A9) is 32-bit ARMv7 only. A
multi-arch APK may carry lib/arm64-v8a, lib/x86 and lib/x86_64
entries that the package manager would never load on this device,
but they are dead weight and they make architecture audits noisy:
a grep for ELF64 in the system image should come back empty for
everything this project adds. This script removes every
lib/<abi>/ entry except lib/armeabi-v7a/, preserves the original
per-entry compression, zipaligns, re-signs with the key passed in
(the public AOSP testkey for the current test-keys base) and
verifies the result with apksigner.

Honest consequence: re-signing changes the APK certificate. For
the Magisk manager that is already the case (patched, testkey).
For One UI Home it replaces the Samsung certificate with the
testkey; Samsung signature-level permissions are not defined by
the LineageOS base anyway, and the HOME role does not depend on
the certificate. Untested on hardware until flashed.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile

KEEP_ABI = "armeabi-v7a"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", help="write a JSON report here")
    ap.add_argument("--java", required=True)
    ap.add_argument("--zipalign", required=True)
    ap.add_argument("--apksigner-jar", required=True)
    ap.add_argument("--key", required=True, help="signing key .pk8")
    ap.add_argument("--cert", required=True, help="signing cert .pem")
    args = ap.parse_args()

    src = zipfile.ZipFile(args.input)
    removed, kept_native = [], []
    unsigned = args.out + ".unsigned"
    aligned = args.out + ".aligned"
    with zipfile.ZipFile(unsigned, "w") as dst:
        for info in src.infolist():
            name = info.filename
            if name.startswith("lib/") and name.endswith(".so"):
                abi = name.split("/")[1]
                if abi != KEEP_ABI:
                    removed.append({"entry": name,
                                    "size": info.file_size})
                    continue
                kept_native.append(name)
            # Drop stale signature files; apksigner re-signs.
            if name.startswith("META-INF/") and (
                    name.endswith((".SF", ".RSA", ".DSA", ".EC"))
                    or name == "META-INF/MANIFEST.MF"):
                continue
            data = src.read(name)
            new = zipfile.ZipInfo(name, date_time=info.date_time)
            new.compress_type = info.compress_type
            new.external_attr = info.external_attr
            dst.writestr(new, data)
    if not kept_native:
        print("warning: no armeabi-v7a native libraries kept",
              file=sys.stderr)

    subprocess.run([args.zipalign, "-f", "-p", "4", unsigned,
                    aligned], check=True)
    env = {**os.environ,
           "JAVA_HOME": os.path.dirname(
               os.path.dirname(os.path.abspath(args.java)))}
    subprocess.run([args.java, "-jar", args.apksigner_jar, "sign",
                    "--key", args.key, "--cert", args.cert,
                    "--out", args.out, aligned],
                   check=True, env=env)
    subprocess.run([args.java, "-jar", args.apksigner_jar,
                    "verify", args.out], check=True, env=env)
    os.unlink(unsigned)
    os.unlink(aligned)

    report = {
        "input": {"path": os.path.basename(args.input),
                  "size": os.path.getsize(args.input),
                  "sha256": sha256_file(args.input)},
        "output": {"path": os.path.basename(args.out),
                   "size": os.path.getsize(args.out),
                   "sha256": sha256_file(args.out)},
        "kept_native": kept_native,
        "removed": removed,
        "removed_bytes": sum(r["size"] for r in removed),
        "signature": "re-signed with the key passed in "
                     "(AOSP testkey for the current test-keys "
                     "base), verified with apksigner",
        "tested_on_hardware": False,
    }
    print(json.dumps(report, indent=2))
    if args.report:
        with open(args.report, "w") as fh:
            json.dump(report, fh, indent=2)


if __name__ == "__main__":
    main()
